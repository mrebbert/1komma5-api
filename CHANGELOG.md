# Changelog

All notable changes to **onekommafive** are recorded here. Format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Full per-commit history: <https://github.com/mrebbert/1komma5-api/commits/main>.

## [Unreleased]

## [1.10.0] - 2027-01-01

### Added
- `Subscription.plan_id`, `Subscription.plan_key`, `Subscription.product_id`
  and `Subscription.product_key` expose the four contract-identity
  fields introduced with the v3 subscription shape. Populated on
  DYNAMIC_PULSE contracts; ``None`` elsewhere.

### Changed
- `System.get_subscriptions()` now calls
  ``GET /api/v4/customers/{cid}/subscriptions`` (was ``v1``). Live-verified
  on 2027-01-01. The SDK model contract is unchanged; existing callers
  keep reading the same attributes.
- `Subscription.electricity_contract_number` and
  `Subscription.market_location_id` are **deprecated**: the v4
  response no longer carries these fields and both attributes always
  return ``None``. They stay on the dataclass for source-level
  compatibility and will be removed in the next major release.

## [1.9.0] - 2026-12-19

### Added
- `System.get_ev_charger_by_id(ev_id)` fetches the single-vehicle
  response for one EV (``GET /api/v2/sites/{sid}/assets/evs/{ev_id}``)
  and returns a fully-populated :class:`EVCharger`. Use it when the
  list endpoint's reduced shape is not enough; the list drops
  ``latestSoc``, ``latestSocTimestamp`` and
  ``evChargingSessionsSupported`` even on SMARTCAR-backed vehicles
  (verified 2026-12-19). Typical usage: call once per vehicle at
  setup time, keep the list endpoint for hot-path polling.
- `Wallbox.plugged_in_state` reads the ``pluggedInState`` field from
  the wallbox list response (observed value ``"PLUGGED_IN"``; open set).

### Changed
- `EVCharger.gateway_id()` docstring now lists ``MANUAL:`` as a third
  observed gateway-kind prefix next to ``SMARTCAR:`` and ``GRIDX:``.
  The reader itself is unchanged; the SDK keeps returning the raw
  composite string.
- API.md EV-list section replaces the previous "shape not independently
  verified" caveat with the confirmed field-by-field diff between list
  and single-vehicle responses.
- `EVCharger.ev_charging_sessions_supported()` docstring now points
  callers at :meth:`System.get_ev_charger_by_id` as the authoritative
  source when the list returns ``None``.

## [1.8.2] - 2026-12-19

### Fixed
- `EVCharger.get_charging_sessions_for_month(month)` now normalises
  short string inputs instead of passing them through. `"YYYY-MM"`
  becomes `"YYYY-MM-01T00:00:00Z"` and `"YYYY-MM-DD"` becomes
  `"YYYY-MM-DDT00:00:00Z"`, matching the full ISO-8601 datetime the
  backend requires. The v1.8.0 CHANGELOG had claimed this normalisation
  but the code only covered `datetime.date` / `datetime.datetime`;
  callers passing `"2026-12"` hit `HTTP 400 "Invalid ISO datetime"`.

### Changed
- `EVCharger.ev_charging_sessions_supported()` now returns
  `bool | None`. `None` means the field is absent from the response
  (capability unknown), `True` / `False` are explicit backend values.
  Verified present on the single-vehicle endpoint
  (`GET /api/v2/sites/{sid}/assets/evs/{ev_id}`); whether the list
  endpoint carries it is not independently confirmed. Callers that
  gate on this value should accept `None` and fall back to
  `ev.gateway_id().startswith("SMARTCAR:")` or fetch the single-vehicle
  endpoint for the vehicle in question. `bool(ev.ev_charging_sessions_supported())`
  still evaluates as before (`None` and `False` are both falsy).

### Added
- `1k5 ev-diagnose` dumps the EV-charger fields HA needs to decide
  why session sensors stay empty on a given account: per vehicle the
  gateway id, data source, supported flag, latest SoC and assigned
  charger id; per wallbox the id, name and assigned ev id. IDs are
  masked (gateway-kind prefix kept, last four characters shown) so
  the output can be pasted verbatim into an issue tracker.

## [1.8.1] - 2026-12-18

### Changed
- EV charging-session models expose cost and price fields under
  currency-neutral names, matching the SDK's actual contract (it
  passes through the backend's currency unchanged, it does not
  convert). The old `_eur`-suffixed names were misleading for
  accounts outside DE/AT/IT/NL.

| Old name | New name |
| --- | --- |
| `CompletedChargingSession.total_cost_eur` | `total_cost` |
| `CompletedChargingSession.average_grid_price_eur_per_kwh` | `average_grid_price_per_kwh` |
| `CompletedChargingSession.average_price_eur_per_kwh` | `average_price_per_kwh` |
| `ChargingSessionsForMonth.total_cost_eur` | `total_cost` |
| `MonthlyChargingSummary.total_cost_eur` | `total_cost` |

`cost_currency` continues to carry the ISO currency code; consumers
should read the currency from there rather than hard-coding EUR.

### Yanked
- **v1.8.0** on PyPI — superseded by v1.8.1 before any consumer had
  pinned it. The misleading `_eur` field names were the only reason
  to yank; the underlying wrappers are unchanged.

## [1.8.0] - 2026-12-18

### Added
- Three new SDK methods wrap the EV charging-session endpoints that
  the app has exposed for a while but the SDK did not yet cover:
  - `System.get_active_ev_charging_sessions()` returns currently
    running sessions on the site, with live power, SoC, plug/charging
    state, estimated reach-time and power-source split. Site-scoped,
    one call covers every registered vehicle.
  - `EVCharger.get_charging_sessions_for_month(month)` returns every
    completed session in one calendar month for the targeted vehicle.
    Accepts `datetime.date`, `datetime.datetime` or `"YYYY-MM"` /
    ISO-8601 strings; the SDK normalises to the full timestamp the
    backend expects.
  - `EVCharger.get_monthly_summaries()` returns per-month energy and
    cost totals across every year the backend keeps, including zero
    months, for the targeted vehicle.
- New dataclasses in `onekommafive.models.ev`:
  `ActiveChargingSession`, `CompletedChargingSession`,
  `ChargingSessionsForMonth`, `MonthlyChargingSummary`,
  `EvChargingHistory`. Energy is normalised to Wh, power to W, money
  to a float EUR. SoC fields are `float` on a `0-100` scale, matching
  `EVCharger.target_soc()` and `current_soc()`.
- New EV-charger readers surface the SMARTCAR-gateway-only fields that
  the site-scoped vehicle list now carries: `latest_soc()`,
  `latest_soc_timestamp()`, `ev_charging_sessions_supported()`,
  `gateway_id()`, `data_source()`, `emp_type()`, `phases_supported()`,
  `max_charging_current_a()`, `model_year()`, `firmware()`.
  `min_charging_current_a()` reads both the GridX-nested and the flat
  SMARTCAR shape.
- Three new CLI commands: `1k5 ev-sessions`, `1k5 ev-sessions-month
  YYYY-MM` and `1k5 ev-summaries`, each reusing the existing `--ev`
  selector where a vehicle scope is needed.

### Changed
- Open-ended string fields on the new session models (`plug_state`,
  `charging_state`, `power_source`, `status`,
  `assigned_ev_onboarding_type`, `*_source`, …) are typed as
  `str | None` with the backend's currently observed values documented
  per attribute. The SDK does not close the enum; new backend values
  flow through unchanged. The same convention extends to
  `EVCharger.data_source()`, `emp_type()` and `gateway_id()`.

## [1.7.0] - 2026-12-17

### Added
- `Client.heartbeat_url(version, *parts)` and `Client.identity_url(...)`
  build host-scoped URLs for the two legacy hosts; `_gateway_url`
  rewrites them to the BFF at request time, as before.
- `Client.bff_url(version, *parts)` builds BFF-native URLs that bypass
  the legacy rewrite. Use it when the endpoint has no legacy
  equivalent.
- `Client.BFF_API` class attribute exposes the BFF host for callers
  that need the raw value.

### Changed
- `System.get_active_features(customer_id)` now calls the BFF-native
  path `/v1/active-features/sites/{site_id}` when the BFF gateway is
  active (the Flutter app's own route). The direct-gateway fallback
  keeps the legacy identity path. The reader accepts both response
  shapes (`{"features": [...]}` on BFF, bare list on direct).
- `System.get_price_guarantee(customer_id)` now calls the BFF-native
  path `/v1/energy-markets/sites/{site_id}/price-guarantee` on BFF.
  The reader (`PriceGuarantee.from_dict`) accepts the short BFF keys
  (`value`/`unit`/`version`) alongside the legacy
  `priceGuaranteeValue`/`Unit`/`Version`.
- URL construction in `System`, `Systems` and `EVCharger` now goes
  through the new `Client` URL helpers (plus the existing
  `_systems_url`/`_sites_url` which delegate to `heartbeat_url`). No
  inline host-prefix f-strings remain in the library.

### Fixed
- `System.get_active_features` under `gateway="direct"` previously
  called `.get("features", [])` on the direct route's bare-list
  response and raised `AttributeError`. The reader now accepts both
  shapes, so the direct-gateway fallback works end-to-end.

### Internal
- `scripts/probe_versions.py` now recognises all five URL helpers
  (`_systems_url`, `_sites_url`, `heartbeat_url`, `identity_url`,
  `bff_url`) and inline non-string arguments like `self.id()`. The
  parser sees 41 endpoint templates, up from 38; the previous
  blind-spot on `ev_charger.py`'s multi-line PATCH URL is gone.

## [1.6.2] - 2026-12-09

### Added
- `Client.from_refresh_token(username, refresh_token, *, session=None,
  token_cache=None, …)` builds a refresh-only client for headless
  setups. An explicit token always wins over any value the cache file
  carries, so a reauth cycle after a server-side revocation replaces
  the stale token cleanly.
- `Client.refresh_token` property exposes the current refresh token so
  callers can persist a rotated value to their own storage.
- `Client.revoke()` calls `POST /oauth/revoke`, clears the in-memory
  token set and the cache file. Transport errors are logged, not
  raised.
- `onekommafive.browser_login(channel="chrome", timeout=300)` drives
  an interactive browser sign-in and returns the resulting refresh
  token. Needs the new optional `[login]` extra (Playwright).
- `onekommafive-login` console script runs the same flow from the
  shell. Prints only the refresh token to stdout; status messages go
  to stderr. Recommended invocation:
  `pipx run --spec "onekommafive[login]" onekommafive-login`.

### Changed
- `Client` constructor no longer touches the filesystem. Cache reads
  move to the first `await client.get_token()` and run via
  `asyncio.to_thread`, so building a client inside the Home Assistant
  event loop is safe.
- Cache writes are atomic: a fresh temp file gets `chmod 600` on the
  open file descriptor before any data lands on disk, then
  `os.replace()` moves it onto the final path. The file is 0600 from
  creation, never world-readable.
- `_is_token_expiring` now treats every unusable token state (missing,
  empty, non-JWT shape, bad signature, expired) as "expiring", so the
  refresh path handles them uniformly. Previously a corrupted
  `access_token` would crash `get_token` with `DecodeError: Not enough
  segments`.
- When the refresh call is rejected on a refresh-only client (no
  password), `get_token` now raises `AuthenticationError("Refresh
  token was rejected…")` instead of silently falling into a password
  login that would hit the captcha. Password-based clients keep the
  existing refresh-then-login fallback.
- `repr(client)` no longer carries credential-shaped data. The output
  stays `Client(username=…, gateway=…, has_tokens=…)`.

## [1.6.1] - 2026-12-09

### Changed
- `Client._login()` detects Auth0's Cloudflare Turnstile captcha
  (`data-captcha-provider="auth0_v2"`, rolled out on `auth.1komma5grad.com`
  in 2026-12) and raises `AuthenticationError` with a pointer to the
  refresh-token import workflow instead of letting the credentials POST
  fail with a cryptic 400 body. Headless password login is no longer
  possible against the vendor's Auth0 tenant; see the README section
  "Captcha on the login page" for the recommended approach.

## [1.6.0] - 2026-12-08

### Added
- `SystemDetails.impacted_by_enwg` (`impactedByEnwg`) and
  `SiteSystemInfo.feed_in_payment` (`feedInPayment`), new in the 2026-12
  backend rollout.
- `SiteDetails` reads a nested `physicalAttributes` block alongside the
  legacy top-level fields; gains `has_third_party_smart_meter`,
  `third_party_smart_meter_*`, `regional_identifier`, `source`,
  `address_name`.
- `LiveOverview` gains `acs_power_direct`, `heat_pumps_power_external`,
  `pv_production_external`, and per-device summary cards
  `ev_chargers: list[LiveEvCharger]` and `heat_pumps: list[LiveHeatPump]`.
- `MarketPrices.day_supply_cost_total` and `day_feed_in_earnings_total`
  (new `DayCostBreakdown` dataclass) with six price variants each.
- `HeartbeatAiSummary.comparison_price_eur_per_kwh` (new `comparisonPrice`
  block).
- `HeartbeatPrices` fixture covers §14a Modul 1 savings across every
  window where the live payload now populates them.
- `NotificationSettings` fixture covers the four new categories
  (`ENERGY_MARKET_LOWER_TARGET_REACHED`, `ENERGY_MARKET_UPPER_TARGET_REACHED`,
  `EV_DYNAMIC_PULSE`, `SYSTEM_DATA_COLLECTION_ENDED`).
- `SubscriptionEligibility.plan`: the v2 response lists several plans per
  `type` (first observed with `HEARTBEAT_AI`).

### Changed
- `System.get_subscription_eligibility()` calls
  `/api/v2/sites/{id}/subscription-eligibility` (was v1).

## [1.5.0] - 2026-11-26

### Added
- `ChargingMode.PROGRAM_CHARGE`: sites in an early registration stage report
  it instead of `SMART_CHARGE` (1komma5-ha discussion 83).

### Changed
- `ChargingMode` is a `StrEnum` and converts values it does not list:
  `ChargingMode("NEW_MODE")` returns a member with that value instead of
  raising `ValueError`. Only the empty string raises. The vendor decides which
  modes a site offers, so `EVCharger.charging_mode()` and
  `System.get_displayed_ev_charging_modes()` no longer fail on a new mode.
  Existing code that compares members or reads `.value` keeps working.
- CLI: `set-ev-mode` takes any mode and checks it against
  `get_displayed_ev_charging_modes()` (the argparse `choices` list is gone).
  A site that reports no modes leaves the check to the server.

## [1.4.0] - 2026-11-13

### Changed
- The default API route is now the gateway `heartbeat-bff.1komma5grad.com`,
  the route the vendor's web app has used since 2026-11-10 (both routes
  answer identically; HAR evidence 10.-13.11.). Callers that need the
  per-service hosts set `Client(gateway="direct")` or
  `ONEKOMMAFIVE_GATEWAY=direct`. The library API is otherwise unchanged.
- `Client.HEARTBEAT_API` / `IDENTITY_API` keep naming the direct hosts;
  the rewrite to the gateway happens in `Client._request`.

## [1.3.0] - 2026-11-10

The vendor's web app reaches both API hosts through one gateway,
`heartbeat-bff.1komma5grad.com`, since 2026-11-10. Both routes answer
identically (verified for 9 endpoints). This release adds an opt-in
switch; the default route does not change.

### Added
- `Client(gateway="direct" | "bff")` (also on the sync `Client`).
  `"bff"` rewrites `<host>/api/vN/...` to
  `heartbeat-bff.1komma5grad.com/<service>/vN/...` in one place
  (`Client._request`). `None` (default) reads the environment variable
  `ONEKOMMAFIVE_GATEWAY` and falls back to `"direct"`; any other value
  raises `ValueError`.
- `Client.gateway` property.

## [1.2.4] - 2026-11-05

Observatory follow-up: `GET /customers/{cid}/subscriptions` began
returning an `agreedTerms` list per contract on 2026-11-05.

### Added
- `Subscription.agreed_terms: list[AgreedTerm]` and the new
  `AgreedTerm` dataclass (price in minor units, billing frequency,
  renewal, notice period, validity window, terms documents). Empty
  list when the API omits the field.
- `API.md` documents `agreedTerms` in the Subscriptions section.
- `1k5 subscriptions` prints the current revision of the agreed terms
  (revision, price, start date) per contract.

## [1.2.3] - 2026-10-26

### Changed
- Docs: correct enwg14a_grid_fee docstring to §14a Modul 3 (per-slot
  HT/NT), not Modul 1 (annual flat rebate). Applies to
  `MarketPrices.enwg14a_grid_fee`, `MarketPrices.enwg14a_grid_fee_with_vat`,
  `System.get_prices`, `docs/enwg14a.md`, `docs/cli.md` and `API.md`.
  No code change.

## [1.2.2] - 2026-10-24

Resilience bump. The vendor's ``/charts/market-prices`` endpoint
sits in front of BigQuery; its ``JobService.query`` quota is a
rolling 100-second window shared across every client of the same
1KOMMA5° account. A full-hour cadence that lines up with the
Flutter app opening can briefly saturate the quota and return
403 with "Exceeded rate limits". The SDK now transparently
retries those.

### Added
- `Client(retry_on_rate_limit: bool = True)` option. When
  enabled (default), `_request` retries up to three times with
  2 / 4 / 8 s exponential backoff on 429 or on 403 whose body
  carries ``Exceeded rate limits``. A ``Retry-After`` header, if
  present, overrides the computed delay. Opt out with
  ``Client(..., retry_on_rate_limit=False)`` if your caller has
  its own retry policy.

### Changed
- Vendor rate-limit responses are now logged at warning level
  with attempt counter and delay, so Home Assistant and other
  structured-log hosts see the transient throttle.

## [1.2.1] - 2026-10-24

Follow-up to v1.2.0 that surfaces the new §14a fields in the CLI
and the shipped reference docs. No library-API change.

### Added
- `1k5 prices` output grows an optional `§14a` column: the
  VAT-inclusive Modul-1 Netzentgelt per slot (EUR/kWh). Hidden
  when the account carries no Modul-1 data, so most tenants see
  the same compact table as in v1.2.0.
- `docs/enwg14a.md` gains a "Per-slot Netzentgelt on
  MarketPrices" section documenting the two new mapping
  attributes and when to use them vs. the window-aggregated
  Modul-1 fields on `HeartbeatPriceWindow`.

### Changed
- Postman collection `Get market prices` request path updated to
  v5 with a description note on the two new per-slot fields.
- `API.md` cross-link for `enwg14aModule` now points at the
  correct `#site-system-info` anchor so `mkdocs --strict` is
  warning-free.

## [1.2.0] - 2026-10-24

Public-API change: :meth:`System.get_prices` moves to the v5
endpoint and :class:`MarketPrices` exposes the two new §14a EnWG
Modul-1 Netzentgelt fields per timeseries slot. Backwards
compatible for callers that did not reach into the raw payload;
callers that iterated the raw timeseries will see the two
additional keys ``enwg14aGridFee`` / ``enwg14aGridFeeWithVat``.

### Added
- `MarketPrices.enwg14a_grid_fee` and
  `MarketPrices.enwg14a_grid_fee_with_vat`: per-slot §14a EnWG
  Modul-1 Netzentgelt mappings, in EUR/kWh. Empty when the
  operator has not provisioned Modul 1 for the site; populated
  per slot once ``enwg14aModule`` is active in
  ``/api/v1/sites/{id}/system-info``.

### Changed
- `System.get_prices` now calls `/api/v5/systems/{id}/charts/market-prices`
  (previously v4). v5 reuses the v4 request contract — same
  ``from`` / ``to`` / ``resolution`` parameters, same enum
  ``"1h"`` / ``"15m"`` — and adds the two timeseries fields.
- Fixture `make_price_data()` and all v4 URL mocks in
  `tests/test_system.py` updated to the v5 path.
- The timeseries unpack helper now skips slots whose value is
  JSON `null`, so a nullable field like `enwg14aGridFee`
  (populated per slot, absent for others) no longer raises on
  parse.

## [1.1.11] - 2026-10-18

Maintenance release. Pure dependency and CI-toolchain upgrades,
no changes to the installed `onekommafive` package behavior. Safe
to upgrade.

### Changed
- Runtime: `aiohttp` 3.14.4 → 3.14.5 (patch).
- Dev tooling: `ruff` 0.16.10 → 0.17.0, `pre-commit` 4.6.2 → 4.7.0.
- CI actions: `astral-sh/setup-uv` v6 → v7 (all workflows), `actions/github-script` v8 → v9, `softprops/action-gh-release` v2 → v3, `actions/upload-artifact` v4 → v7, `actions/download-artifact` v4 → v8. Release workflow now runs on a consistent Node 24 action set with digest-mismatch fail-fast on artifact downloads.

## [1.1.10] - 2026-10-16

Maintenance release. No changes to the installed `onekommafive`
package; CI, tests and developer tooling only. Safe to upgrade.

### Added
- `tests/test_cli_snapshots.py`: syrupy snapshot tests for seven CLI
  subcommands (`info`, `live`, `weather`, `system-info` enrolled +
  blank, `heartbeat-prices`, `ems`).
- `tests/test_failure_paths.py`: named failure-path suite collecting
  the SDK's resilience contract (error hierarchy, token-refresh
  fallback, `_request` status/body contract, resource-method labels).
- `.github/workflows/nightly.yml`: 05:17 UTC compatibility matrix
  across Python 3.13/3.14 against aiohttp latest and the locked
  version, opens an issue with the `nightly-failure` label on fail.
- `.github/workflows/mutation.yml`: opt-in mutmut on `analytics.py` /
  `prices.py`, triggered on direct pushes to those files or via
  `workflow_dispatch`.
- `[tool.mutmut]` + `[tool.interrogate]` config in `pyproject.toml`,
  `test-mutation` opt-in extra (`mutmut>=3.0,<4`), interrogate 85 %
  docstring-coverage gate wired into `lint.yml`.
- `[dependency-groups] dev` (PEP 735): `uv sync` without flags now
  installs the full test toolbelt (aioresponses, hypothesis, pytest,
  syrupy, mypy, ruff ...). Pip's `.[dev]` extra kept for CI parity.

### Changed
- pytest `addopts = "--cov --cov-report=term-missing -ra
  --strict-markers"`: typos in `@pytest.mark.*` decorators now fail
  the run instead of being silently ignored.
- syrupy pin lifted to `>=6.0` to match the serializer format CI has
  been running since PR #55.
- `README.md` and `docs/development.md` drop `--all-extras` from the
  setup snippet; the dev group is picked up by default.

### Fixed
- CodeQL `py/unnecessary-lambda` on `test_models_properties.py`:
  dropped the zero-arg lambda wrapper around `make_system_info_data`.

## [1.1.9] - 2026-10-16

Maintenance release. No changes to the installed `onekommafive`
package; CI, docs and tests only. Safe to upgrade.

### Added
- `CHANGELOG.md` seeded from `v1.0.0..v1.1.8` git history.
- `docs/development.md` as the single-source-of-truth developer guide
  (setup, tests, lint, mypy, probe-versions, release), linked from
  `README.md`, `CONTRIBUTING.md` and the mkdocs nav.
- Landing page (`docs/index.md`) now carries the feature overview
  instead of punting to the GitHub README.
- FAQ entry explaining why `/ev-charging-sessions/active` returns an
  empty list on accounts whose EV asset has `dataSource = USER_INPUT`.
- `API.md` section `Endpoints observed but not wrapped` documenting
  the two deliberately-skipped endpoints
  (`ev-charging-sessions/active`, `whats-new/updates/improvements`).
- `.github/workflows/release.yml`: tag-driven release via PyPI
  Trusted Publishing (OIDC). No secrets in the repo.
- `tests/test_models_properties.py`: hypothesis-based robustness
  suite exercising every representative `from_dict` against random
  subsets of its reference payload.
- Test coverage for `client.py` JWT/JWKS pathways (`_get_jwks`,
  `_decode_token`) and `cli.py` formatters (`_kwh`, `_w`, `_pct`,
  `main`'s finally branch).

### Changed
- Project coverage 95.11 % → 96.14 %. `client.py` 90 % → 100 %,
  `cli.py` 90 % → 91 %.

## [1.1.8] - 2026-10-12

### Added
- `GET /api/v1/sites/{id}/system-info` wrapped as `System.get_system_info()`
  returning `SiteSystemInfo` with the §14a enrolment slug via
  `Enwg14aModule(value, valid_from_date)`.
- `HeartbeatPriceWindow.variable_grid_fee_eur_per_kwh` (counterpart to
  `comparison_grid_fee_eur_per_kwh`).

### Fixed
- `enwg14aModule` is an object, not a string. Earlier mapping treated it
  as `str | None`; now modelled as `Enwg14aModule | None`.

### Docs
- `docs/enwg14a.md` names both enrolment sources (`SiteSystemInfo` and
  `HeartbeatPriceWindow`) and the new `variable_grid_fee_eur_per_kwh`
  field. `README.md` lists `SiteSystemInfo` + `Enwg14aModule` in the
  models table.

## [1.1.7] - 2026-10-10

### Added
- `Notification.updated_at` (ISO-8601 timestamp of the last
  read/dismissed state change).

### Docs
- CLI reference, §14a EnWG primer and FAQ published on the mkdocs site.

## [1.1.6] - 2026-10-09

### Added
- `1k5 heartbeat-prices` surfaces a §14a section with Modul-1, Modul-3,
  combined savings and comparison grid fee for enrolled accounts.

## [1.1.5] - 2026-10-08

### Added
- §14a EnWG Modul-3 fields on `HeartbeatPriceWindow`
  (`comparison_grid_fee_eur_per_kwh`, `comparison_grid_fees_total_eur`,
  `variable_grid_fees_total_eur`, `module3_total_savings_eur`,
  `enwg14a_total_savings_eur`).

## [1.1.4] - 2026-10-04

### Added
- `externalPartnerId` on `SystemDetails` and `SiteDetails`.

## [1.1.3] - 2026-09-30

### Added
- `GET /api/v1/customers/{id}/subscriptions/eligibility` wrapped.

## [1.1.2] - 2026-09-30

### Added
- `GET /api/v1/customers/{id}/subscriptions` wrapped.

## [1.1.1] - 2026-09-28

### Added
- Modul-1 fields on `HeartbeatPriceWindow` (`module1_provisioning_date`,
  `module1_active_days`, `module1_savings_per_year_eur`,
  `module1_total_savings_eur`).
- `view` query parameter on `get_optimizations`.

## [1.1.0] - 2026-09-26

### Added
- `python-quality-baseline` compliance: ruff ruleset extended to
  `E,W,F,I,B,UP,C4,SIM`, structured logging in `client.py` and `sync.py`,
  pre-commit `ruff-format` + `check-json` hooks, coverage gate at 95%
  (`pytest-cov`, `--cov-fail-under=95`), `cli.py` type-checked under
  `mypy --strict`.
- `.git-blame-ignore-revs` for the line-length-88 reformat.

## [1.0.3] - 2026-09-26

### Changed
- Dropped the `aiohttp<3.13` upper bound; `aioresponses` compatibility
  gap bridged via a test-time `stream_writer` shim.

## [1.0.2] - 2026-09-26

### Changed
- Loosened the `aiohttp` constraint to let Home Assistant resolve
  dependencies cleanly.

## [1.0.1] - 2026-09-26

### Fixed
- `sync.Client` registers an `atexit` safety net so sync callers do not
  leak the background event loop on interpreter shutdown.

## [1.0.0] - 2026-09-26

### Changed
- Full async rewrite on `aiohttp`. Public API is now async by default;
  the legacy sync surface stays available via `onekommafive.sync`.
- Python 3.13+ required. For Python 3.11/3.12 compatibility, pin
  `onekommafive<1.0`.

[Unreleased]: https://github.com/mrebbert/1komma5-api/compare/v1.9.0...HEAD
[1.9.0]: https://github.com/mrebbert/1komma5-api/compare/v1.8.2...v1.9.0
[1.8.2]: https://github.com/mrebbert/1komma5-api/compare/v1.8.1...v1.8.2
[1.8.1]: https://github.com/mrebbert/1komma5-api/compare/v1.8.0...v1.8.1
[1.8.0]: https://github.com/mrebbert/1komma5-api/compare/v1.7.0...v1.8.0
[1.7.0]: https://github.com/mrebbert/1komma5-api/compare/v1.6.2...v1.7.0
[1.6.2]: https://github.com/mrebbert/1komma5-api/compare/v1.6.1...v1.6.2
[1.6.1]: https://github.com/mrebbert/1komma5-api/compare/v1.6.0...v1.6.1
[1.6.0]: https://github.com/mrebbert/1komma5-api/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/mrebbert/1komma5-api/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/mrebbert/1komma5-api/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/mrebbert/1komma5-api/compare/v1.2.4...v1.3.0
[1.2.4]: https://github.com/mrebbert/1komma5-api/compare/v1.2.3...v1.2.4
[1.2.3]: https://github.com/mrebbert/1komma5-api/compare/v1.2.2...v1.2.3
[1.2.2]: https://github.com/mrebbert/1komma5-api/compare/v1.2.1...v1.2.2
[1.2.1]: https://github.com/mrebbert/1komma5-api/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/mrebbert/1komma5-api/compare/v1.1.11...v1.2.0
[1.1.11]: https://github.com/mrebbert/1komma5-api/compare/v1.1.10...v1.1.11
[1.1.10]: https://github.com/mrebbert/1komma5-api/compare/v1.1.9...v1.1.10
[1.1.9]: https://github.com/mrebbert/1komma5-api/compare/v1.1.8...v1.1.9
[1.1.8]: https://github.com/mrebbert/1komma5-api/compare/v1.1.7...v1.1.8
[1.1.7]: https://github.com/mrebbert/1komma5-api/compare/v1.1.6...v1.1.7
[1.1.6]: https://github.com/mrebbert/1komma5-api/compare/v1.1.5...v1.1.6
[1.1.5]: https://github.com/mrebbert/1komma5-api/compare/v1.1.4...v1.1.5
[1.1.4]: https://github.com/mrebbert/1komma5-api/compare/v1.1.3...v1.1.4
[1.1.3]: https://github.com/mrebbert/1komma5-api/compare/v1.1.2...v1.1.3
[1.1.2]: https://github.com/mrebbert/1komma5-api/compare/v1.1.1...v1.1.2
[1.1.1]: https://github.com/mrebbert/1komma5-api/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/mrebbert/1komma5-api/compare/v1.0.3...v1.1.0
[1.0.3]: https://github.com/mrebbert/1komma5-api/compare/v1.0.2...v1.0.3
[1.0.2]: https://github.com/mrebbert/1komma5-api/compare/v1.0.1...v1.0.2
[1.0.1]: https://github.com/mrebbert/1komma5-api/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/mrebbert/1komma5-api/releases/tag/v1.0.0
