# Postman collection

This folder ships a Postman v2.1 collection
(`onekommafive.postman_collection.json`) that mirrors every endpoint the
Python SDK wraps plus a handful of observed-but-unwrapped routes. Import
it to explore the API with curl-level control: send requests by hand,
inspect responses, prototype new wrappers.

## Install Postman

- Desktop app: <https://www.postman.com/downloads/>
- Web client:  <https://web.postman.co/> (free Postman account needed)

Both import the same collection file.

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
one of the two bearer-token sources instead:

**Option A — the `onekommafive-login` console script** (recommended,
same path the Python SDK uses). Runs an interactive browser sign-in and
prints the refresh token:

```bash
pipx run --spec "onekommafive[login]" onekommafive-login > rt.txt
```

Paste the token from `rt.txt` into the collection variable
`refreshToken` (see next step), then run the request **Auth → Refresh
token** once. Its test script writes the fresh `access_token` into
`accessToken` automatically.

**Option B — grab an access token from the mobile app** (quick,
ephemeral). On a logged-in phone, intercept a request from the
1KOMMA5° app (mitmproxy / Charles / HTTP Toolkit) and copy the
`Authorization: Bearer …` header. Paste that token value directly into
`accessToken`. It expires after a few hours; use Option A for lasting
setups.

## Paste the token into Postman

Open the collection, switch to **Variables**, then edit **Current
value** (not *Initial value*) for the variable you have:

| Variable       | What goes here                                                   |
|----------------|------------------------------------------------------------------|
| `accessToken`  | Full JWT string. Required for every request outside *Auth*.      |
| `refreshToken` | Long-lived token from `onekommafive-login`. Lets *Auth → Refresh token* mint a fresh access token when the current one expires. |

Postman keeps `Current value` on your device only — a plain
`Export → Only original data` does not leak the secret.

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
| `baseUrl`      | Collection    | Pre-filled with `https://heartbeat.1komma5grad.com` (direct heartbeat host). The BFF at `https://heartbeat-bff.1komma5grad.com/heartbeat` answers identically if you prefer the gateway. |
| `identityUrl`  | Collection    | Pre-filled with `https://customer-identity.1komma5grad.com` (direct identity host). BFF equivalent: `https://heartbeat-bff.1komma5grad.com/customer-identity`. |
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
