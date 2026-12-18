# Postman collection

The repository ships a Postman v2.1 collection
(`postman/onekommafive.postman_collection.json`) that mirrors every
endpoint the Python SDK wraps plus a few observed-but-unwrapped routes.
Import it to explore the API with curl-level control: send requests by
hand, inspect responses, prototype new wrappers before any Python code
touches them.

## Getting started

Full install and setup documentation lives next to the collection on
GitHub: **[postman/README.md](https://github.com/mrebbert/1komma5-api/blob/main/postman/README.md)**.
It covers:

- Installing Postman (`brew install --cask postman` on macOS or the
  generic downloader).
- Importing the collection file from a clone or raw URL.
- Getting an access token through one of two paths:
  - Option A (recommended) — refresh token plus the **Auth → Refresh
    token** bootstrap request, which keeps `accessToken` fresh on every
    `401`. Two sources for the refresh token: the `onekommafive-login`
    pipx one-liner, or standalone binaries from the latest
    [`mrebbert/1komma5-ha`](https://github.com/mrebbert/1komma5-ha/releases/latest)
    release (macOS Intel/Apple Silicon, Windows).
  - Option B — a short-lived access token grabbed from a mobile-app
    HAR capture.
- Auto-populating the path variables `systemId`, `siteId`, `customerId`,
  `userId`, `evId` via four bootstrap requests (one `Run collection`
  does it in the right order).
- Variable reference and a short troubleshooting block.

## When to reach for the collection

- **Shape discovery** on a new endpoint before building its Python
  wrapper. The post-response scripts on the bootstrap requests show
  the pattern you need in an SDK method.
- **Reproducing a bug** against the live API without writing code.
- **Handing someone else a working probe** when a full HAR capture
  would be overkill. The collection carries authentication plus
  parameter wiring, so a reviewer only needs to run four requests.

## When to use something else

- For automated regression tests: write a `pytest` case against
  `aioresponses`, not a Postman monitor. The collection is for ad-hoc
  exploration.
- For bulk endpoint discovery: run `scripts/probe_versions.py`. It
  grinds through every wrapped endpoint and reports version drift.
- For long-running HAR captures: use the observatory tooling in the
  separate [`1k5-observatory`](https://github.com/mrebbert/1k5-observatory)
  repo instead.
