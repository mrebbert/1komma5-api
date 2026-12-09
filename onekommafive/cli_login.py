"""``onekommafive-login`` command: print a refresh token to stdout.

Run ``pipx run --spec "onekommafive[login]" onekommafive-login`` to
drive a browser sign-in once and copy the resulting refresh token
into Home Assistant or any other consumer that calls
:meth:`onekommafive.Client.from_refresh_token`.

The command writes the token (and nothing else) to stdout. Status
messages, prompts and errors go to stderr. A zero exit code means the
token was printed; any other code means no usable token is on stdout.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from typing import cast

from .browser_login import BrowserLoginUnavailable, Channel, browser_login
from .errors import AuthenticationError


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="onekommafive-login",
        description=(
            "Drive an interactive browser sign-in against the 1KOMMA5 "
            "Auth0 tenant and print the resulting refresh token to "
            "stdout. The token is a credential; treat it like a "
            "password and never paste it into logs or chat."
        ),
    )
    parser.add_argument(
        "--browser",
        choices=("chrome", "msedge", "chromium"),
        default="chrome",
        help=(
            "Browser channel to drive. 'chrome' and 'msedge' use the "
            "installed browser; 'chromium' uses Playwright's bundled "
            "build (run `playwright install chromium` once)."
        ),
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=300.0,
        help="Maximum seconds to wait for the user to complete sign-in.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Verbose logging on stderr for troubleshooting.",
    )
    return parser


async def _run(args: argparse.Namespace) -> int:
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    try:
        token = await browser_login(
            channel=cast(Channel, args.browser),
            timeout=args.timeout,
        )
    except BrowserLoginUnavailable as err:
        print(f"browser-login unavailable: {err}", file=sys.stderr)
        return 2
    except AuthenticationError as err:
        print(f"login failed: {err}", file=sys.stderr)
        return 3
    except KeyboardInterrupt:
        print("cancelled.", file=sys.stderr)
        return 130
    print(token)
    print("refresh token printed above", file=sys.stderr)
    return 0


def main() -> None:
    args = _build_parser().parse_args()
    sys.exit(asyncio.run(_run(args)))


if __name__ == "__main__":
    main()
