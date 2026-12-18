# Postman collection

This folder ships a Postman v2.1 collection
(`onekommafive.postman_collection.json`) that mirrors every endpoint the
Python SDK wraps plus a handful of observed-but-unwrapped routes. Import
it to explore the API with curl-level control: send requests by hand,
inspect responses, prototype new wrappers.

## Install Postman

On macOS:

```bash
brew install --cask postman
```

On other platforms: download the desktop app from
<https://www.postman.com/downloads/>.

## Import the collection

1. Clone this repo (or just download the raw collection file):

   ```bash
   curl -O https://raw.githubusercontent.com/mrebbert/1komma5-api/main/postman/onekommafive.postman_collection.json
   ```

2. In Postman: **File → Import → Choose files → pick
   `onekommafive.postman_collection.json`**. The collection "1KOMMA5°
   Heartbeat API" appears in your workspace with the folders *Auth*,
   *User*, *Systems*, *EV Chargers* and so on.

## Get an access token

The vendor's Auth0 tenant guards the login page with a Cloudflare
Turnstile captcha, so a headless `username+password` POST fails. Use
one of the two bearer-token sources below instead.

Both options end the same way: open the collection in Postman, switch
to **Variables**, and paste the token into **Current value** (not
*Initial value*). Postman keeps `Current value` on your device only, so
a plain `Export → Only original data` does not leak the secret.

### Option A — refresh token + bootstrap request (recommended)

An interactive browser sign-in produces a long-lived refresh token.
Paste it into `refreshToken` once; the **Auth → Refresh token** request
exchanges it for a fresh `accessToken` whenever needed and keeps both
variables up to date via post-response scripts.

Pick whichever source fits:

- **`onekommafive-login` via pipx** (one-liner, needs a working `pipx`
  on `PATH`):

  ```bash
  pipx run --spec "onekommafive[login]" onekommafive-login > rt.txt
  ```

- **Standalone binary from the Home Assistant integration releases**
  (no Python needed). Pick the asset for your platform from the latest
  `mrebbert/1komma5-ha` release:
  - macOS, Apple Silicon:
    <https://github.com/mrebbert/1komma5-ha/releases/latest/download/1komma5-login-macos-apple-silicon.zip>
  - macOS, Intel:
    <https://github.com/mrebbert/1komma5-ha/releases/latest/download/1komma5-login-macos-intel.zip>
  - Windows:
    <https://github.com/mrebbert/1komma5-ha/releases/latest/download/1komma5-login-windows.exe>

  Unzip the macOS archive (`1komma5-login` binary inside), then run
  `./1komma5-login` from a terminal. The binary drives the same
  interactive browser flow and prints the refresh token to stdout.

Then in Postman:

1. Paste the refresh token into the collection variable `refreshToken`
   (**Variables → Current value**).
2. Fire the **Auth → Refresh token** request. Its post-response script
   captures `access_token` and the rotated `refresh_token` into the
   matching variables. From here on every protected request has a live
   `accessToken` to use.
3. Whenever a request later fails with `401`, hit **Auth → Refresh
   token** again; no manual copy-paste.

### Option B — grab an access token straight from the mobile app

Quick, ephemeral. On a logged-in phone, intercept a request from the
1KOMMA5° app (mitmproxy / Charles / HTTP Toolkit) and copy the
`Authorization: Bearer …` header. Paste that value directly into the
collection variable `accessToken` (**Variables → Current value**). The
token expires after a few hours; for lasting setups use Option A.

## Populate path-variable IDs automatically

The collection needs `systemId`, `siteId`, `customerId`, `userId` and
`evId` for most requests. Four bootstrap requests capture them from
their own responses and write them via `pm.collectionVariables.set` —
same pattern as the token script. Fire them once in this order (or let
**Run collection** do it; the folders already sit in that order):

1. **User → Get current user** — sets `userId`.
2. **Systems → List systems** — sets `systemId` and `siteId` (equal on
   this API). The script skips the demo-system placeholder UUID.
3. **Systems → Get system details** — sets `customerId`.
4. **EV Chargers → List EV chargers** — sets `evId`.

After the run, check **Variables → Current value**; all five fields
should carry UUIDs. Every subsequent request reuses them through
`{{...}}`, no manual copy-paste.

## Fire a request

Pick any folder, double-click a request, hit **Send**. The response
tab shows status, body and headers; the **Tests** tab holds any
post-response scripts (relevant on the four bootstrap requests above).

Examples to try first:

- **Live → Live overview** — power flow snapshot.
- **Energy → Energy today** — intraday timeseries.
- **Prices → Market prices** — Dynamic-Pulse market prices with §14a
  grid-fee breakdown.
- **EV Chargers → Get EV (by id)** — vehicle metadata including
  `evChargingSessionsSupported`.

## Variable reference

| Variable       | Scope         | How to populate                                  |
|----------------|---------------|--------------------------------------------------|
| `baseUrl`      | Collection    | Pre-filled with `https://heartbeat-bff.1komma5grad.com/heartbeat` (BFF gateway, the route the SDK and vendor's web app use). The legacy direct host `https://heartbeat.1komma5grad.com` still answers identically if you need it. |
| `identityUrl`  | Collection    | Pre-filled with `https://heartbeat-bff.1komma5grad.com/customer-identity`. Legacy direct equivalent: `https://customer-identity.1komma5grad.com`. |
| `bffUrl`       | Collection    | Pre-filled with `https://heartbeat-bff.1komma5grad.com` (host only; the BFF exposes `active-features` and `price-guarantee` directly at `/v1/...`, without the `/heartbeat` or `/customer-identity` prefix). |
| `authUrl`      | Collection    | `https://auth.1komma5grad.com`. Fixed.           |
| `clientId`     | Collection    | Pre-filled with the public Auth0 `client_id` of the 1KOMMA5° mobile app. |
| `accessToken`  | Current value | Paste manually or let *Auth → Refresh token* set it. |
| `refreshToken` | Current value | Paste manually from `onekommafive-login`.        |
| `systemId`     | Current value | Auto via *Systems → List systems*.               |
| `siteId`       | Current value | Auto via *Systems → List systems* (same as `systemId`). |
| `customerId`   | Current value | Auto via *Systems → Get system details*.         |
| `userId`       | Current value | Auto via *User → Get current user*.              |
| `evId`         | Current value | Auto via *EV Chargers → List EV chargers*.       |

## Troubleshooting

- **401 Unauthorized** on every request → `accessToken` empty or
  expired. Run *Auth → Refresh token* (needs `refreshToken`), or paste
  a fresh token.
- **`{{systemId}}` stays literal in the URL** → bootstrap chain not
  finished. Fire *Systems → List systems* once and re-check the
  variable in **Current value**.
- **400 `SyntacticRequestValidationException`** → query parameter has
  the wrong shape. Most date-/time-typed params need full ISO-8601
  datetime (`2026-12-01T00:00:00.000Z`), not `YYYY-MM-DD`. The
  endpoint descriptions name the expected shape.
- **403 on `price-guarantee`** → account without a Dynamic-Pulse
  contract. See `docs/faq.md`.
