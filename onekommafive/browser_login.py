"""Interactive browser login for the vendor's Auth0 tenant.

Since 2026-12 the login page on ``auth.1komma5grad.com`` serves a
Cloudflare Turnstile captcha that cannot be answered from a headless
HTTP client. :func:`browser_login` opens a visible browser window on
the Authorize URL so the user solves the captcha and signs in manually.
The callback uses the vendor's iOS custom-scheme redirect URI, which
never navigates — the ``Location`` header carries the authorisation
code, which is exchanged for a token set in the same process. The
function returns only the refresh token so callers can hand it to
:meth:`onekommafive.Client.from_refresh_token`.

Playwright is an optional dependency, installed via the ``[login]``
extra. Import errors surface as :class:`BrowserLoginUnavailable` with a
pointer to the install hint.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import sys
import urllib.parse
from typing import Literal

import aiohttp

from .client import (
    _AUDIENCE,
    _AUTH0_CLIENT_HEADER,
    _AUTH_BASE,
    _CLIENT_ID,
    _DEFAULT_TIMEOUT,
    _REDIRECT_URI,
    _TOKEN_URL,
    _generate_code_challenge,
    _generate_code_verifier,
)
from .errors import AuthenticationError

_LOGGER = logging.getLogger(__name__)

Channel = Literal["chrome", "msedge", "chromium"]

# The iOS redirect URI uses this custom scheme; the browser never opens
# it, so we grab the code out of the response headers instead.
_REDIRECT_SCHEME = "io.onecommafive.my.production.app://"


class BrowserLoginUnavailable(RuntimeError):
    """Raised when Playwright is not installed or no browser is available."""


async def browser_login(
    *,
    channel: Channel = "chrome",
    timeout: float = 300.0,
) -> str:
    """Drive an interactive browser login and return a fresh refresh token.

    Opens the Authorize URL in the chosen browser (installed Chrome by
    default), lets the user sign in manually (captcha solved in that
    browser), captures the authorisation code out of the redirect
    response, and exchanges it for a token set. The function returns
    only the refresh token; access and id tokens are discarded here and
    rebuilt later by :meth:`onekommafive.Client.get_token`.

    Args:
        channel: Playwright browser channel. ``"chrome"`` and
            ``"msedge"`` drive the user's installed Chrome or Edge;
            ``"chromium"`` uses the Playwright-bundled Chromium.
        timeout: Maximum seconds to wait for the user to complete the
            login before raising :class:`AuthenticationError`.

    Raises:
        BrowserLoginUnavailable: Playwright is not installed or the
            chosen browser cannot be launched.
        AuthenticationError: The user did not finish within ``timeout``,
            Auth0 returned an error, or the token exchange failed.
    """
    try:
        from playwright.async_api import async_playwright  # type: ignore[import-not-found]
    except ImportError as err:
        raise BrowserLoginUnavailable(
            "playwright is not installed. Install the optional extra: "
            "`pip install 'onekommafive[login]'`"
        ) from err

    verifier = _generate_code_verifier()
    challenge = _generate_code_challenge(verifier)
    authorize_url = f"{_AUTH_BASE}/authorize?" + urllib.parse.urlencode(
        {
            "scope": "openid profile email offline_access",
            "client_id": _CLIENT_ID,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "response_type": "code",
            "audience": _AUDIENCE,
            "redirect_uri": _REDIRECT_URI,
            "auth0Client": _AUTH0_CLIENT_HEADER,
        }
    )

    code = await _capture_code(
        async_playwright, authorize_url, channel=channel, timeout=timeout
    )
    return await _exchange_code(code, verifier)


async def _capture_code(
    playwright_factory: object,
    authorize_url: str,
    *,
    channel: Channel,
    timeout: float,
) -> str:
    """Launch the browser, wait for the redirect, return the ``code`` parameter.

    Hooks both ``response`` and ``requestfailed`` events so the code is
    captured whether the browser intercepts the custom-scheme redirect
    as a response header or as a failed navigation URL.
    """
    captured: asyncio.Future[str] = asyncio.get_running_loop().create_future()

    def _settle(loc: str) -> None:
        if not loc.startswith(_REDIRECT_SCHEME) or captured.done():
            return
        parsed = urllib.parse.urlparse(loc)
        params = urllib.parse.parse_qs(parsed.query)
        if "error" in params:
            captured.set_exception(
                AuthenticationError(
                    f"Authorize returned error: {params.get('error', [''])[0]}"
                )
            )
            return
        code_list = params.get("code")
        if not code_list:
            captured.set_exception(
                AuthenticationError("Redirect had no authorisation code")
            )
            return
        captured.set_result(code_list[0])

    # ``playwright_factory`` is the ``async_playwright`` context manager
    # from the lazy import above; the parameter-typed-as-object avoids
    # importing playwright at module load.
    async with playwright_factory() as pw:  # type: ignore[operator]
        launch_kwargs: dict[str, object] = {
            "headless": False,
            "args": ["--disable-blink-features=AutomationControlled"],
            "ignore_default_args": ["--enable-automation"],
        }
        if channel in ("chrome", "msedge"):
            launch_kwargs["channel"] = channel
        try:
            browser = await pw.chromium.launch(**launch_kwargs)
        except Exception as err:  # noqa: BLE001
            raise BrowserLoginUnavailable(
                f"Could not launch browser channel {channel!r}: {err}. "
                "Install the browser or pick channel='chromium' to use "
                "Playwright's bundled build (`playwright install chromium`)."
            ) from err
        try:
            page = await browser.new_page()

            async def on_response(resp: object) -> None:
                try:
                    headers = await resp.all_headers()  # type: ignore[attr-defined]
                except Exception:  # noqa: BLE001
                    return
                _settle(headers.get("location", ""))

            def on_requestfailed(req: object) -> None:
                _settle(getattr(req, "url", ""))

            page.on(
                "response",
                lambda r: asyncio.ensure_future(on_response(r)),
            )
            page.on("requestfailed", on_requestfailed)

            # Navigation to the custom-scheme redirect aborts; that's the
            # signal the login finished, not a real failure.
            with contextlib.suppress(Exception):
                await page.goto(authorize_url)
            print(
                "Browser window open, waiting for sign-in (max "
                f"{int(timeout)}s)",
                file=sys.stderr,
                flush=True,
            )
            try:
                return await asyncio.wait_for(captured, timeout=timeout)
            except TimeoutError as err:
                raise AuthenticationError(
                    f"Browser login did not complete within {timeout:.0f}s"
                ) from err
        finally:
            with contextlib.suppress(Exception):
                await browser.close()


async def _exchange_code(code: str, verifier: str) -> str:
    """Exchange ``code`` for a token set and return the refresh token."""
    async with (
        aiohttp.ClientSession() as session,
        session.post(
            _TOKEN_URL,
            json={
                "client_id": _CLIENT_ID,
                "code": code,
                "code_verifier": verifier,
                "grant_type": "authorization_code",
                "redirect_uri": _REDIRECT_URI,
            },
            timeout=_DEFAULT_TIMEOUT,
        ) as response,
    ):
        if response.status != 200:
            body = await response.text()
            raise AuthenticationError(f"Token exchange failed: {body}")
        payload = await response.json()
    refresh = payload.get("refresh_token")
    if not isinstance(refresh, str) or not refresh:
        raise AuthenticationError(
            "Token response did not contain a refresh_token. Make sure "
            "the Authorize URL requested the offline_access scope."
        )
    return refresh
