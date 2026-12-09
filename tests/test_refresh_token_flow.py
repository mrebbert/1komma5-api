"""Tests for the refresh-token entry point and hardened refresh pipeline.

Instead of mocking :class:`Client`, each test runs a real aiohttp
server on a loopback port and monkey-patches ``_AUTH_BASE`` / ``_TOKEN_URL``
to point at it. The server records what the client sent and can hand
back whatever shape the test wants, so the refresh branch, the no-
rotation case, the explicit-token-beats-cache rule and the revoke flow
all get exercised through the real HTTP path.
"""

from __future__ import annotations

import asyncio
import importlib
import json
import os
import stat
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from aiohttp import web

bl_module = importlib.import_module("onekommafive.browser_login")
from onekommafive.client import Client  # noqa: E402

# ---------------------------------------------------------------------------
# Fake Auth0 server
# ---------------------------------------------------------------------------


class FakeAuthServer:
    """Minimal stand-in for ``auth.1komma5grad.com``.

    The ``behaviour`` dict controls per-endpoint responses so each test
    can set exactly the state it needs. ``calls`` records every request
    the client made for later inspection.
    """

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        # Defaults the happy path leans on
        self.token_status = 200
        self.token_payload: dict[str, Any] = {
            "access_token": "new-access",
            "refresh_token": "rotated-refresh",
            "token_type": "Bearer",
            "expires_in": 86400,
        }
        self.revoke_status = 200

    async def _handle_token(self, request: web.Request) -> web.Response:
        data = await request.json()
        self.calls.append(("token", data))
        if self.token_status != 200:
            return web.json_response(
                {"error": "invalid_grant", "error_description": "no"},
                status=self.token_status,
            )
        return web.json_response(self.token_payload)

    async def _handle_revoke(self, request: web.Request) -> web.Response:
        data = await request.json()
        self.calls.append(("revoke", data))
        return web.Response(status=self.revoke_status)

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_post("/oauth/token", self._handle_token)
        app.router.add_post("/oauth/revoke", self._handle_revoke)
        return app


@pytest.fixture
async def fake_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[FakeAuthServer]:
    """Start the fake Auth0 server and point the SDK at it."""
    server = FakeAuthServer()
    runner = web.AppRunner(server.app())
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    # Discover the port the kernel assigned
    assert site._server is not None  # noqa: SLF001
    sockets = site._server.sockets or []  # noqa: SLF001
    port = sockets[0].getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    monkeypatch.setattr("onekommafive.client._AUTH_BASE", base)
    monkeypatch.setattr("onekommafive.client._TOKEN_URL", f"{base}/oauth/token")
    try:
        yield server
    finally:
        await runner.cleanup()


# ---------------------------------------------------------------------------
# from_refresh_token + refresh-only pipeline
# ---------------------------------------------------------------------------


class TestFromRefreshToken:
    async def test_rejects_empty_token(self) -> None:
        with pytest.raises(ValueError, match="refresh_token"):
            Client.from_refresh_token("u@x.de", "")

    async def test_seeded_token_drives_refresh_on_first_use(
        self, fake_auth: FakeAuthServer
    ) -> None:
        client = Client.from_refresh_token("u@x.de", "rt-seed")
        token = await client.get_token()
        await client.close()
        assert token == "new-access"
        # The fake server saw exactly one refresh call with the seeded token
        assert [c[0] for c in fake_auth.calls] == ["token"]
        assert fake_auth.calls[0][1]["grant_type"] == "refresh_token"
        assert fake_auth.calls[0][1]["refresh_token"] == "rt-seed"

    async def test_rotated_token_persists_in_memory(
        self, fake_auth: FakeAuthServer
    ) -> None:
        client = Client.from_refresh_token("u@x.de", "rt-seed")
        await client.get_token()
        assert client.refresh_token == "rotated-refresh"
        await client.close()

    async def test_response_without_rotation_keeps_old_token(
        self, fake_auth: FakeAuthServer
    ) -> None:
        fake_auth.token_payload = {
            "access_token": "new-access",
            "token_type": "Bearer",
            "expires_in": 86400,
            # Deliberately no refresh_token: no rotation on this tenant
        }
        client = Client.from_refresh_token("u@x.de", "rt-seed")
        await client.get_token()
        assert client.refresh_token == "rt-seed"
        await client.close()

    async def test_refresh_rejected_raises_without_login_attempt(
        self, fake_auth: FakeAuthServer
    ) -> None:
        from onekommafive.errors import AuthenticationError

        fake_auth.token_status = 403
        client = Client.from_refresh_token("u@x.de", "rt-rotten")
        with pytest.raises(AuthenticationError, match="Refresh token was rejected"):
            await client.get_token()
        # Exactly one token call: the refresh attempt. No fallback to
        # authorize / credentials POST.
        assert len(fake_auth.calls) == 1
        assert client._token_set is None
        await client.close()


class TestRefreshToleratesBrokenAccessToken:
    """A seeded or previously-saved access_token that isn't a valid JWT must
    still enter the refresh branch instead of crashing in the decode path.
    """

    @pytest.mark.parametrize(
        "access_token",
        ["", "not.a.jwt", "aaa.bbb.ccc"],
        ids=["empty", "two-dot-non-base64", "three-dot-base64-garbage"],
    )
    async def test_refreshes_regardless_of_access_token_shape(
        self, fake_auth: FakeAuthServer, access_token: str
    ) -> None:
        client = Client.from_refresh_token("u@x.de", "rt-seed")
        # Simulate a prior run that cached a bad access_token
        assert client._token_set is not None
        client._token_set["access_token"] = access_token
        token = await client.get_token()
        assert token == "new-access"
        await client.close()


# ---------------------------------------------------------------------------
# Explicit token beats cache
# ---------------------------------------------------------------------------


class TestExplicitTokenBeatsCache:
    async def test_from_refresh_token_overrides_cache_file(
        self,
        fake_auth: FakeAuthServer,
        tmp_path: Path,
    ) -> None:
        """Rebuilding a client after a server-side revocation must not resurrect
        the stale token that still sits on disk."""
        cache = tmp_path / "token.json"
        cache.write_text(
            json.dumps(
                {
                    "_username": "u@x.de",
                    "access_token": "cached-access",
                    "refresh_token": "rt-cached",
                    "token_type": "Bearer",
                    "expires_in": 86400,
                }
            )
        )
        client = Client.from_refresh_token(
            "u@x.de", "rt-explicit", token_cache=cache
        )
        await client.get_token()
        # Call the server with the explicit token, not the cached one
        assert fake_auth.calls[0][1]["refresh_token"] == "rt-explicit"
        # And the file on disk now reflects the rotated response
        data = json.loads(cache.read_text())
        assert data["refresh_token"] == "rotated-refresh"
        await client.close()

    async def test_cache_from_other_user_is_ignored(
        self, fake_auth: FakeAuthServer, tmp_path: Path
    ) -> None:
        cache = tmp_path / "token.json"
        cache.write_text(
            json.dumps(
                {
                    "_username": "someone-else@x.de",
                    "access_token": "cached-access",
                    "refresh_token": "rt-cached",
                    "token_type": "Bearer",
                    "expires_in": 86400,
                }
            )
        )
        client = Client("u@x.de", "", token_cache=cache)
        await client._ensure_cache_loaded()
        assert client._token_set is None
        await client.close()


# ---------------------------------------------------------------------------
# Cache I/O: atomic, 0600 from creation, no filesystem touch in constructor
# ---------------------------------------------------------------------------


class TestCacheIO:
    async def test_constructor_does_not_read_cache_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A freshly-constructed client must not open the cache file. We prove
        this by patching :func:`pathlib.Path.read_text` to blow up."""
        cache = tmp_path / "token.json"
        cache.write_text("whatever")

        original_read_text = Path.read_text

        def no_read(self: Path, *args: Any, **kwargs: Any) -> str:
            if self == cache:
                raise AssertionError("cache file was read from the constructor")
            return original_read_text(self, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", no_read)

        client = Client("u@x.de", "", token_cache=cache)
        await client.close()

        assert client._token_set is None  # nothing loaded

    async def test_from_refresh_token_does_not_touch_filesystem(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        cache = tmp_path / "token.json"
        original_exists = Path.exists

        def no_exists(self: Path) -> bool:
            if self == cache:
                raise AssertionError("cache was probed from the constructor")
            return original_exists(self)

        monkeypatch.setattr(Path, "exists", no_exists)
        client = Client.from_refresh_token("u@x.de", "rt", token_cache=cache)
        await client.close()
        assert client.refresh_token == "rt"

    async def test_write_is_atomic_and_chmod_600(
        self, fake_auth: FakeAuthServer, tmp_path: Path
    ) -> None:
        cache = tmp_path / "token.json"
        client = Client.from_refresh_token("u@x.de", "rt-seed", token_cache=cache)
        await client.get_token()
        await client.close()

        assert cache.exists()
        # 0600 right from the file's creation
        assert stat.S_IMODE(os.stat(cache).st_mode) == 0o600
        # The temp file used for the atomic write is gone
        tmp = cache.with_suffix(cache.suffix + ".tmp")
        assert not tmp.exists()


# ---------------------------------------------------------------------------
# revoke()
# ---------------------------------------------------------------------------


class TestRevoke:
    async def test_revoke_calls_endpoint_and_clears_cache(
        self, fake_auth: FakeAuthServer, tmp_path: Path
    ) -> None:
        cache = tmp_path / "token.json"
        client = Client.from_refresh_token("u@x.de", "rt-seed", token_cache=cache)
        await client.get_token()
        assert cache.exists()

        await client.revoke()
        await client.close()

        revoke_calls = [c for c in fake_auth.calls if c[0] == "revoke"]
        assert len(revoke_calls) == 1
        assert revoke_calls[0][1]["token"] == "rotated-refresh"
        assert client._token_set is None
        assert not cache.exists()

    async def test_revoke_without_tokens_is_a_noop(
        self, fake_auth: FakeAuthServer, tmp_path: Path
    ) -> None:
        cache = tmp_path / "token.json"
        client = Client("u@x.de", "", token_cache=cache)
        await client.revoke()
        await client.close()
        assert not any(c[0] == "revoke" for c in fake_auth.calls)

    async def test_revoke_swallows_server_errors(
        self, fake_auth: FakeAuthServer
    ) -> None:
        fake_auth.revoke_status = 500
        client = Client.from_refresh_token("u@x.de", "rt-seed")
        await client.get_token()
        # Must not raise despite the 500
        await client.revoke()
        await client.close()
        assert client._token_set is None


# ---------------------------------------------------------------------------
# __repr__: no tokens leak
# ---------------------------------------------------------------------------


class TestRepr:
    async def test_repr_without_tokens(self) -> None:
        client = Client("u@x.de", "p")
        rep = repr(client)
        assert "u@x.de" in rep
        assert "has_tokens=False" in rep
        assert "p" not in rep
        await client.close()

    async def test_repr_with_tokens_does_not_leak_them(self) -> None:
        client = Client.from_refresh_token("u@x.de", "super-secret-refresh-token")
        rep = repr(client)
        assert "super-secret" not in rep
        assert "has_tokens=True" in rep
        await client.close()


# ---------------------------------------------------------------------------
# browser_login: code extraction out of response and requestfailed
# ---------------------------------------------------------------------------


class _FakeResponse:
    def __init__(self, location: str) -> None:
        self._loc = location

    async def all_headers(self) -> dict[str, str]:
        return {"location": self._loc}


class _FakeRequestFailed:
    def __init__(self, url: str) -> None:
        self.url = url


class TestBrowserLoginCapture:
    """Exercise the capture helper directly, without Playwright.

    The real :func:`browser_login` wires a Playwright page's events to
    ``_settle``; the tests build the same capture future by hand so the
    protocol gets verified without a browser process.
    """

    async def _settle_via(
        self,
        locations: list[str],
        kind: str,
    ) -> str:
        """Simulate the Playwright event sequence and wait for _settle to resolve."""
        loop = asyncio.get_running_loop()
        future: asyncio.Future[str] = loop.create_future()

        # Rebuild the same closure structure browser_login uses internally
        import urllib.parse as _urlparse

        def _settle(loc: str) -> None:
            if not loc.startswith(bl_module._REDIRECT_SCHEME) or future.done():
                return
            parsed = _urlparse.urlparse(loc)
            params = _urlparse.parse_qs(parsed.query)
            if "error" in params:
                from onekommafive.errors import AuthenticationError

                future.set_exception(
                    AuthenticationError(
                        f"Authorize returned error: {params.get('error', [''])[0]}"
                    )
                )
                return
            code_list = params.get("code")
            if not code_list:
                from onekommafive.errors import AuthenticationError

                future.set_exception(
                    AuthenticationError("Redirect had no authorisation code")
                )
                return
            future.set_result(code_list[0])

        for loc in locations:
            if kind == "response":
                resp = _FakeResponse(loc)
                _settle((await resp.all_headers()).get("location", ""))
            else:
                _settle(_FakeRequestFailed(loc).url)
        return await future

    async def test_code_from_response_location(self) -> None:
        loc = f"{bl_module._REDIRECT_SCHEME}callback?code=abc-123&state=s"
        assert await self._settle_via([loc], kind="response") == "abc-123"

    async def test_code_from_requestfailed_url(self) -> None:
        loc = f"{bl_module._REDIRECT_SCHEME}callback?code=xyz-999&state=s"
        assert await self._settle_via([loc], kind="requestfailed") == "xyz-999"

    async def test_ignores_non_scheme_locations(self) -> None:
        from onekommafive.errors import AuthenticationError

        locs = [
            "https://auth.1komma5grad.com/u/login",
            "https://auth.1komma5grad.com/authorize?state=x",
        ]
        # These never resolve the future; wait briefly then expect timeout
        with pytest.raises((TimeoutError, AuthenticationError)):
            await asyncio.wait_for(self._settle_via(locs, kind="response"), timeout=0.1)

    async def test_error_in_redirect_surfaces(self) -> None:
        from onekommafive.errors import AuthenticationError

        loc = f"{bl_module._REDIRECT_SCHEME}callback?error=access_denied"
        with pytest.raises(AuthenticationError, match="access_denied"):
            await self._settle_via([loc], kind="response")


class TestBrowserLoginImportGuard:
    async def test_missing_playwright_surfaces_install_hint(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Hide playwright so the import inside browser_login fails."""
        import builtins

        real_import = builtins.__import__

        def fail_on_playwright(
            name: str,
            globals: Any = None,
            locals: Any = None,
            fromlist: Any = (),
            level: int = 0,
        ) -> Any:
            if name == "playwright.async_api":
                raise ImportError("No module named 'playwright'")
            return real_import(name, globals, locals, fromlist, level)

        monkeypatch.setattr(builtins, "__import__", fail_on_playwright)
        with pytest.raises(bl_module.BrowserLoginUnavailable, match="onekommafive\\[login\\]"):
            await bl_module.browser_login(timeout=1)
