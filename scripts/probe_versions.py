#!/usr/bin/env python3
"""
Probe for newer API versions than currently used in the client.

Requests go to the BFF gateway (heartbeat-bff.1komma5grad.com), the route the
web app and the SDK use.

Usage:
    # First run after onekommafive-login seeded the SDK cache:
    ONEKOMMAFIVE_USERNAME=... python scripts/probe_versions.py

    # Explicit refresh token (bypasses the SDK cache, writes the probe cache):
    ONEKOMMAFIVE_USERNAME=... ONEKOMMAFIVE_REFRESH_TOKEN=... python scripts/probe_versions.py

    # Subsequent runs within the JWT lifetime (~1h): no credentials needed.
    python scripts/probe_versions.py

    # CI / explicit override (skips both caches):
    BEARER_TOKEN=... ONEKOMMAFIVE_SYSTEM=... python scripts/probe_versions.py

    # Legacy password flow — only for accounts that still have one:
    ONEKOMMAFIVE_USERNAME=... ONEKOMMAFIVE_PASSWORD=... python scripts/probe_versions.py

The vendor's Auth0 tenant guards the login page with a Cloudflare
Turnstile captcha, so the password flow fails on most accounts since
2026-12. See the README section "Captcha on the login page" for the
one-off `onekommafive-login` step.

Cache file: ~/.cache/onekommafive/probe_token.json (chmod 600).
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import jwt

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# The web app (and the SDK default since 1.4.0) reaches the API through the BFF
# gateway: ``<BFF_BASE>/<service>/vN/...`` replaces ``<service host>/api/vN/...``.
BFF_BASE = "https://heartbeat-bff.1komma5grad.com"
MAX_VERSION = 7  # probe up to this version number
SOURCE_DIR = Path(__file__).parent.parent / "onekommafive"
CACHE_FILE = Path.home() / ".cache" / "onekommafive" / "probe_token.json"
CACHE_EXPIRY_MARGIN = 60  # seconds before JWT exp at which we treat token as stale

# ---------------------------------------------------------------------------
# Step 1: Parse current versions from source files
# ---------------------------------------------------------------------------

# Regex: capture version number and the full path after /api/vN/
# The path may contain f-string placeholders like {self.id()} — we capture them too.
VERSION_RE = re.compile(r"/api/(v\d+)/((?:[^\s\"'])+)")

# Regex: capture `_systems_url("vN", "part1", "part2", ...)` and `_sites_url(...)`
# invocations that the System class uses since the v0.1.21 refactor — the literal
# URL no longer appears at the call site, only the helper invocation. Matches
# five helpers: the System-scoped ``_systems_url``/``_sites_url`` on ``System``
# and the three host-scoped helpers on ``Client`` (``heartbeat_url``,
# ``identity_url``, ``bff_url``). Arguments beyond the version may be either
# string literals (``"foo"``) or inline expressions (``self.id()``,
# ``customer_id``) which collapse to ``{id}`` in the normalised path.
HELPER_RE = re.compile(
    r"\.(heartbeat_url|identity_url|bff_url|_systems_url|_sites_url)"
    r"\(\s*\"(v\d+)\"((?:\s*,\s*(?:\"[^\"]+\"|[A-Za-z_][A-Za-z0-9_.()\[\]]*))*)\s*\)"
)

_HELPER_SCOPE = {
    "_systems_url": "systems/{id}",
    "_sites_url": "sites/{id}",
    "heartbeat_url": "",
    "identity_url": "",
    "bff_url": "bff",
}


def _normalise(path: str) -> str:
    """Reduce a captured raw URL fragment to its stable path template.

    1. Collapse f-string placeholders (``{self.id()}``, ``{system_id}``, …) to
       the literal ``{id}`` so call sites with different variable names map to
       the same template.
    2. Cut at the first character outside the URL-safe alphabet so docstring
       leakage (trailing backticks, parens, periods, commas) is dropped.
    """
    path = re.sub(r"\{[^}]+\}", "{id}", path)
    m = re.match(r"[A-Za-z0-9_/\-{}]+", path)
    return (m.group(0) if m else "").rstrip("/")


def _record(found: dict, normalised: str, ver: str, raw: str, src_name: str) -> None:
    """Register a discovered endpoint, keeping the highest version when duplicated."""
    if not normalised:
        return
    if normalised not in found or int(ver[1:]) > int(found[normalised][0][1:]):
        found[normalised] = (ver, raw, src_name)


def parse_client_versions() -> dict[str, tuple[str, str, str]]:
    """
    Returns a dict keyed by normalised path template:
        path_template -> (version_str, raw_path, source_file)

    Discovers endpoints from two patterns:
      - inline ``/api/vN/...`` URLs (used by client.py, systems.py, ev_charger.py
        and the three System endpoints that don't fit the systems/sites layout)
      - ``_systems_url("vN", "p1", "p2")`` / ``_sites_url(...)`` helper calls
        (used by System for the standard ``/api/vN/systems/{id}/...`` and
        ``/api/vN/sites/{id}/...`` endpoints since v0.1.21)
    """
    found: dict[str, tuple[str, str, str]] = {}
    for src in SOURCE_DIR.rglob("*.py"):
        for line in src.read_text().splitlines():
            # Skip comments and docstrings (lines that are pure documentation)
            stripped = line.lstrip()
            if stripped.startswith("#") or stripped.startswith("``"):
                continue
            for m in VERSION_RE.finditer(line):
                ver, rest = m.group(1), m.group(2)
                # Strip trailing backticks, quotes, or punctuation from docstring leakage
                rest = re.sub(r"[`\"']+$", "", rest)
                _record(found, _normalise(rest), ver, rest, src.name)
            for m in HELPER_RE.finditer(line):
                kind, ver, parts_str = m.group(1), m.group(2), m.group(3)
                parts = [
                    pm.group(1) if pm.group(1) is not None else "{id}"
                    for pm in re.finditer(
                        r'"([^"]+)"|([A-Za-z_][A-Za-z0-9_.()\[\]]*)', parts_str
                    )
                ]
                scope = _HELPER_SCOPE[kind]
                segments = [s for s in (scope, *parts) if s]
                path = "/".join(segments)
                _record(found, path, ver, path, src.name)
    return found


# ---------------------------------------------------------------------------
# Step 2: Obtain Bearer token + system ID
# ---------------------------------------------------------------------------


def _load_cached_token() -> tuple[str, str] | None:
    """Return (token, system_id) from the cache when present and not expired."""
    if not CACHE_FILE.exists():
        return None
    try:
        data = json.loads(CACHE_FILE.read_text())
        if data["expires_at"] - CACHE_EXPIRY_MARGIN < time.time():
            return None
        return data["token"], data["system_id"]
    except (OSError, json.JSONDecodeError, KeyError):
        return None


def _save_cached_token(token: str, system_id: str) -> None:
    """Persist token + system_id with the JWT expiry timestamp.

    Falls back to ~50 minutes if the JWT cannot be decoded — the script
    will then re-login earlier than strictly necessary, which is harmless.
    """
    try:
        payload = jwt.decode(token, options={"verify_signature": False})
        exp = int(payload["exp"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        exp = int(time.time()) + 3000
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(
        json.dumps({"token": token, "expires_at": exp, "system_id": system_id})
    )
    CACHE_FILE.chmod(0o600)


def get_credentials() -> tuple[str, str]:
    # 1) Explicit BEARER_TOKEN override (CI-friendly; bypasses the cache).
    if env_token := os.environ.get("BEARER_TOKEN"):
        env_system = os.environ.get("ONEKOMMAFIVE_SYSTEM")
        if not env_system:
            print("Error: BEARER_TOKEN requires ONEKOMMAFIVE_SYSTEM", file=sys.stderr)
            sys.exit(1)
        return env_token, env_system

    # 2) Cached token from a previous interactive login.
    if cached := _load_cached_token():
        return cached

    # 3) Fresh login — prefer a refresh token (captcha-safe); fall back
    #    to the legacy password flow for accounts that still support it.
    username = os.environ.get("ONEKOMMAFIVE_USERNAME")
    if not username:
        print(
            "Error: set BEARER_TOKEN or ONEKOMMAFIVE_USERNAME "
            "(with ONEKOMMAFIVE_REFRESH_TOKEN, a seeded SDK cache, or "
            "ONEKOMMAFIVE_PASSWORD for legacy accounts)",
            file=sys.stderr,
        )
        sys.exit(1)

    sys.path.insert(0, str(Path(__file__).parent.parent))
    from onekommafive.sync import Client, Systems  # noqa: PLC0415

    sdk_cache = Path.home() / ".cache" / "onekommafive" / "cli_token.json"
    env_refresh = os.environ.get("ONEKOMMAFIVE_REFRESH_TOKEN")
    password = os.environ.get("ONEKOMMAFIVE_PASSWORD")

    client: Client
    if env_refresh:
        client = Client.from_refresh_token(username, env_refresh, token_cache=sdk_cache)
    elif sdk_cache.exists():
        try:
            cached = json.loads(sdk_cache.read_text()).get("refresh_token")
        except (OSError, json.JSONDecodeError):
            cached = None
        if isinstance(cached, str) and cached:
            client = Client.from_refresh_token(username, cached, token_cache=sdk_cache)
        elif password:
            client = Client(username, password, token_cache=sdk_cache)
        else:
            print(
                "Error: SDK cache exists but carries no refresh token; "
                "run `onekommafive-login` to reseed it",
                file=sys.stderr,
            )
            sys.exit(1)
    elif password:
        client = Client(username, password, token_cache=sdk_cache)
    else:
        print(
            "Error: no refresh token or password available. Run "
            "`onekommafive-login` once, or set ONEKOMMAFIVE_REFRESH_TOKEN. "
            "See the README section 'Captcha on the login page'.",
            file=sys.stderr,
        )
        sys.exit(1)

    with client:
        token = client.get_token()
        system = os.environ.get("ONEKOMMAFIVE_SYSTEM")
        if not system:
            systems = Systems(client).get_systems()
            if not systems:
                print("Error: no systems available for this account", file=sys.stderr)
                sys.exit(1)
            system = systems[0].id()

    _save_cached_token(token, system)
    return token, system


# ---------------------------------------------------------------------------
# Step 3: Probe higher versions
# ---------------------------------------------------------------------------


def _make_url(v: int, path_template: str, system_id: str) -> str:
    path = path_template.replace("{id}", system_id)
    service = "customer-identity" if "users/me" in path else "heartbeat"
    return f"{BFF_BASE}/{service}/v{v}/{path}"


def _http_get(url: str, token: str) -> tuple[int, bytes]:
    """Return (status, body) for an authenticated GET. Raises on network errors."""
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:  # noqa: S310
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def probe(
    token: str, system_id: str, path_template: str, current_ver: str
) -> list[tuple[int, int]]:
    """
    Try versions current+1 .. MAX_VERSION for the given path template.
    Returns list of (version, http_status) for responses that look valid
    (i.e. not 404 / 405 / 401 / 403).
    """
    current_n = int(current_ver[1:])
    hits = []
    for v in range(current_n + 1, MAX_VERSION + 1):
        try:
            status, _ = _http_get(_make_url(v, path_template, system_id), token)
        except (urllib.error.URLError, TimeoutError, OSError):
            # Network errors (timeout, refused, DNS) during probing are expected
            # when a version doesn't exist on a different host/route — skip silently.
            continue
        if status not in (404, 405, 401, 403):
            hits.append((v, status))
    return hits


# ---------------------------------------------------------------------------
# Step 4: Compare two versions and summarise differences
# ---------------------------------------------------------------------------


def _flatten_keys(obj: object, prefix: str = "") -> set[str]:
    """Recursively collect all dot-separated key paths from a JSON object."""
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            full = f"{prefix}.{k}" if prefix else k
            keys.add(full)
            keys |= _flatten_keys(v, full)
    elif isinstance(obj, list) and obj:
        keys |= _flatten_keys(obj[0], f"{prefix}[]")
    return keys


def diff_summary(
    token: str, system_id: str, path_template: str, old_ver: str, new_ver: int
) -> str:
    """Fetch both versions and return a human-readable diff summary."""
    old_n = int(old_ver[1:])

    try:
        _, body_old = _http_get(_make_url(old_n, path_template, system_id), token)
        _, body_new = _http_get(_make_url(new_ver, path_template, system_id), token)
        old_json: Any = json.loads(body_old)
        new_json: Any = json.loads(body_new)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        return f"(could not compare: {e})"

    old_keys = _flatten_keys(old_json)
    new_keys = _flatten_keys(new_json)

    added = sorted(new_keys - old_keys)
    removed = sorted(old_keys - new_keys)

    parts = []
    if added:
        parts.append("new fields: " + ", ".join(f"`{k}`" for k in added))
    if removed:
        parts.append("removed fields: " + ", ".join(f"`{k}`" for k in removed))
    if not parts:
        # Same structure — check for top-level value changes
        if old_json == new_json:
            parts.append("identical response")
        else:
            parts.append("same fields, different values")

    return "; ".join(parts)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    print("Parsing current API versions from source …")
    client_versions = parse_client_versions()

    if not client_versions:
        print("No versioned API paths found in source.", file=sys.stderr)
        sys.exit(1)

    print(f"Found {len(client_versions)} distinct endpoint paths in client.\n")
    print("Obtaining credentials …")
    token, system_id = get_credentials()
    print(f"System ID: {system_id}\n")

    upgrades: list[tuple[str, str, list[tuple[int, int]], str]] = []

    print(f"{'Path':<55} {'Current':>8}  Probing …")
    print("-" * 75)
    for normalised, (ver, _raw, src) in sorted(client_versions.items()):
        label = f"/{normalised}"
        print(f"{label:<55} {ver:>8}  ", end="", flush=True)
        hits = probe(token, system_id, normalised, ver)
        if hits:
            summary = ", ".join(f"v{v}={s}" for v, s in hits)
            print(f"*** {summary}")
            upgrades.append((normalised, ver, hits, src))
        else:
            print("ok")

    print()
    if upgrades:
        print("=" * 75)
        print("POSSIBLE NEW VERSIONS FOUND:")
        print("=" * 75)
        for normalised, current, hits, src in upgrades:
            best_v, best_s = hits[-1]
            print(
                f"  /{normalised}\n"
                f"    current: {current}  (defined in {src})\n"
                f"    newer:   " + ", ".join(f"v{v} → HTTP {s}" for v, s in hits)
            )
            summary = diff_summary(token, system_id, normalised, current, best_v)
            print(f"    diff:    {summary}")
            print()
    else:
        print("No newer versions found. Client is up to date.")


if __name__ == "__main__":
    main()
