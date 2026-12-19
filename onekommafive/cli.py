#!/usr/bin/env python3
"""Simple CLI for the 1KOMMA5° Heartbeat API.

Usage:
    python cli.py info             # basic system metadata (v4)
    python cli.py details          # extended system metadata incl. gateways + customer (v1)
    python cli.py assets           # site connection status + installed hardware assets
    python cli.py features [--customer-id UUID]  # active feature flags
    python cli.py live             # net grid power + separate import/export
    python cli.py weather          # weather forecast (today/tomorrow + optional 3h slots)
    python cli.py weather --forecasts
    python cli.py prices [--resolution 1h|15m]
    python cli.py ev
    python cli.py ev-modes
    python cli.py set-ev-mode <mode> [--ev <ev_id>]
    python cli.py set-ev-target-soc <soc> [--ev <ev_id>]
    python cli.py set-ev-departure <HH:MM> [--ev <ev_id>]
    python cli.py ev-sessions
    python cli.py ev-sessions-month <YYYY-MM> [--ev <ev_id>]
    python cli.py ev-summaries [--ev <ev_id>]
    python cli.py ev-diagnose
    python cli.py optimizations [--from YYYY-MM-DD[THH:MM]] [--to YYYY-MM-DD[THH:MM]]
    python cli.py savings [--from YYYY-MM-DD] [--to YYYY-MM-DD]
    python cli.py impact
    python cli.py trader
    python cli.py ai-summary [--resolution 1W|1M|1Y]
    python cli.py heartbeat-prices
    python cli.py price-config
    python cli.py comparison-price
    python cli.py price-guarantee [--customer-id UUID]
    python cli.py wallboxes
    python cli.py smart-meter
    python cli.py monthly-trading
    python cli.py ai-decisions [--from YYYY-MM-DD[THH:MM]] [--to YYYY-MM-DD[THH:MM]]
    python cli.py site-details
    python cli.py customer [--customer-id UUID]
    python cli.py subscriptions [--customer-id UUID]
    python cli.py notifications
    python cli.py notification-settings
    python cli.py versions
    python cli.py me
    python cli.py ems
    python cli.py set-ems auto|manual

Credentials are read from the environment, in this order:
    1. ONEKOMMAFIVE_REFRESH_TOKEN + ONEKOMMAFIVE_USERNAME  (preferred)
    2. Refresh token read from the on-disk token cache (seeded by an
       earlier ``onekommafive-login`` run)
    3. ONEKOMMAFIVE_USERNAME + ONEKOMMAFIVE_PASSWORD        (legacy)

The vendor added a Cloudflare Turnstile captcha to the login page in
2026-12, so a plain password login hits ``AuthenticationError``. The
first two options reach the API; the third stays available for
accounts that still have a working legacy flow.

An optional ONEKOMMAFIVE_SYSTEM env var selects a system by ID;
otherwise the first system is used.

The OAuth2 token set is cached in
~/.cache/onekommafive/cli_token.json (chmod 600) so subsequent CLI
invocations skip the login round-trip until the JWT expires (~1h).
Set ONEKOMMAFIVE_NO_CACHE=1 to disable, or delete the file to force a
fresh login.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import os
import sys
from pathlib import Path
from typing import Any

from onekommafive.errors import RequestError
from onekommafive.models import ChargingMode, MarketPrices
from onekommafive.sync import Client, EVCharger, System, Systems

# Token cache for the CLI: skips the OAuth2 login round-trip on subsequent
# invocations while the JWT is still valid (~1h). Delete the file or set
# ONEKOMMAFIVE_NO_CACHE=1 to force a fresh login.
_CLI_TOKEN_CACHE = Path.home() / ".cache" / "onekommafive" / "cli_token.json"


def _refresh_token_from_cache(cache: Path | None) -> str | None:
    """Return the refresh_token stored in the on-disk cache, or None."""
    if cache is None or not cache.exists():
        return None
    try:
        data = json.loads(cache.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    rt = data.get("refresh_token")
    return rt if isinstance(rt, str) and rt else None


def _client() -> Client:
    username = os.environ.get("ONEKOMMAFIVE_USERNAME")
    if not username:
        sys.exit("Error: set ONEKOMMAFIVE_USERNAME")
    cache = None if os.environ.get("ONEKOMMAFIVE_NO_CACHE") else _CLI_TOKEN_CACHE

    # 1) Env-passed refresh token wins.
    env_refresh = os.environ.get("ONEKOMMAFIVE_REFRESH_TOKEN")
    if env_refresh:
        return Client.from_refresh_token(username, env_refresh, token_cache=cache)

    # 2) Cache carries a refresh token from an earlier onekommafive-login.
    cached_refresh = _refresh_token_from_cache(cache)
    if cached_refresh:
        return Client.from_refresh_token(username, cached_refresh, token_cache=cache)

    # 3) Legacy password flow — kept for accounts that still have one.
    password = os.environ.get("ONEKOMMAFIVE_PASSWORD")
    if password:
        return Client(username, password, token_cache=cache)

    sys.exit(
        "Error: no refresh token available. Run `onekommafive-login` once "
        "or set ONEKOMMAFIVE_REFRESH_TOKEN. See the README section "
        "'Captcha on the login page' for the full flow."
    )


def _get_system() -> System:
    """Resolve the target System — first from ``ONEKOMMAFIVE_SYSTEM`` (id
    match), else the first available."""
    systems = Systems(_client()).get_systems()
    if not systems:
        sys.exit("Error: no systems found on this account")
    target_id = os.environ.get("ONEKOMMAFIVE_SYSTEM")
    if target_id:
        for s in systems:
            if s.id() == target_id:
                return s
        sys.exit(f"Error: system {target_id!r} not found")
    return systems[0]


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------


def _resolve_customer_id(args: argparse.Namespace, system: System) -> str:
    """Return ``args.customer_id`` if set, else look it up via system details.

    Exits with a descriptive error if neither source yields an ID.
    """
    if args.customer_id:
        return str(args.customer_id)
    customer_id = system.get_details().customer_id
    if not customer_id:
        sys.exit(
            "Error: system details do not expose a customer_id; pass --customer-id explicitly"
        )
    return str(customer_id)


def _format_address(o: Any) -> str:
    parts = filter(
        None,
        [
            o.address_line1,
            o.address_line2,
            f"{o.address_zip_code} {o.address_city}".strip() or None,
            o.address_country,
        ],
    )
    return ", ".join(parts) or "—"


def cmd_info(args: argparse.Namespace) -> None:
    system = _get_system()
    si = system.info()
    print(f"System:       {si.id}")
    print(f"Name:         {si.name or '—'}")
    print(f"Status:       {si.status or '—'}")
    print(f"Address:      {_format_address(si)}")
    if si.address_latitude is not None and si.address_longitude is not None:
        print(f"Coordinates:  {si.address_latitude:.4f}, {si.address_longitude:.4f}")
    print(f"Customer ID:  {si.customer_id or '—'}")
    print(f"Dynamic Pulse:        {'yes' if si.dynamic_pulse_compatible else 'no'}")
    if si.energy_trader_active is not None:
        print(f"Energy trading:       {'yes' if si.energy_trader_active else 'no'}")
    if si.electricity_contract_active is not None:
        print(
            f"Electricity contract: {'yes' if si.electricity_contract_active else 'no'}"
        )
    print(f"Created:      {si.created_at or '—'}")
    print(f"Updated:      {si.updated_at or '—'}")


def cmd_details(args: argparse.Namespace) -> None:
    system = _get_system()
    d = system.get_details()
    print(f"System:       {d.id}")
    print(f"Name:         {d.name or '—'}")
    print(f"Status:       {d.status or '—'}")
    print(f"EMP type:     {d.emp_type or '—'}")
    print(f"Address:      {_format_address(d)}")
    if d.address_latitude is not None and d.address_longitude is not None:
        print(f"Coordinates:  {d.address_latitude:.4f}, {d.address_longitude:.4f}")
    if d.customer is not None:
        name = (
            " ".join(filter(None, [d.customer.first_name, d.customer.last_name])) or "—"
        )
        print(f"Customer:     {name}  <{d.customer.email or '—'}>  ({d.customer.id})")
    elif d.customer_id:
        print(f"Customer ID:  {d.customer_id}")
    if d.technical_contact_name or d.technical_contact_id:
        contact = d.technical_contact_name or d.technical_contact_id
        print(f"Installer:    {contact}")
    print(f"Dynamic Pulse:        {'yes' if d.dynamic_pulse_compatible else 'no'}")
    if d.energy_trader_active is not None:
        print(f"Energy trading:       {'yes' if d.energy_trader_active else 'no'}")
    if d.electricity_contract_active is not None:
        print(
            f"Electricity contract: {'yes' if d.electricity_contract_active else 'no'}"
        )
    if d.has_third_party_smart_meter is not None:
        sm = "yes" if d.has_third_party_smart_meter else "no"
        extra = (
            f"  (meter {d.third_party_smart_meter_meter_id})"
            if d.third_party_smart_meter_meter_id
            else ""
        )
        print(f"3rd-party smart meter: {sm}{extra}")
    if d.earliest_measurement:
        print(f"Earliest measurement: {d.earliest_measurement}")
    print(f"Created:      {d.created_at or '—'}")
    print(f"Updated:      {d.updated_at or '—'}")
    if d.device_gateways:
        print()
        print("Device gateways:")
        for gw in d.device_gateways:
            print(f"  {gw.id}")
            if gw.serial_number:
                print(f"    Serial:        {gw.serial_number}")
            if gw.gridx_start_code:
                print(f"    GridX code:    {gw.gridx_start_code}")
            if gw.installation_date:
                print(f"    Installed:     {gw.installation_date}")


def cmd_assets(args: argparse.Namespace) -> None:
    system = _get_system()
    s = system.get_status_and_assets()
    print(f"System:       {system.id()}")
    print(f"Site status:  {s.status or '—'}")
    if not s.assets:
        print("No assets registered.")
        return
    print()
    for a in s.assets:
        label = a.name or a.type
        print(f"  {a.type:<11}  {label}")
        if a.manufacturer or a.model:
            print(f"    Hardware:    {a.manufacturer or '—'}  {a.model or ''}".rstrip())
        if a.serial_number:
            print(f"    Serial:      {a.serial_number}")
        if a.firmware:
            print(f"    Firmware:    {a.firmware}")
        if a.network_address:
            print(f"    Network:     {a.network_address}")
        if a.heat_pump_meter_type:
            print(f"    Meter type:  {a.heat_pump_meter_type}")
        print(f"    Status:      {a.connection_status or '—'}  (id {a.id})")


def cmd_system_info(args: argparse.Namespace) -> None:
    system = _get_system()
    info = system.get_system_info()
    print(f"System:          {system.id()}")
    print(f"Availability:    {info.availability or '—'}")
    if info.enwg14a_module is None:
        print("§14a module:     —")
    else:
        slug = info.enwg14a_module.value or "—"
        valid_from = info.enwg14a_module.valid_from_date or "—"
        print(f"§14a module:     {slug}  (valid from {valid_from})")


def cmd_features(args: argparse.Namespace) -> None:
    system = _get_system()
    customer_id = _resolve_customer_id(args, system)
    features = system.get_active_features(customer_id)
    print(f"System:       {system.id()}")
    print(f"Customer:     {customer_id}")
    if not features:
        print("No active features.")
        return
    print(f"Active features ({len(features)}):")
    for f in features:
        print(f"  {f}")


def cmd_live(args: argparse.Namespace) -> None:
    system = _get_system()
    ov = system.get_live_overview()
    print(f"System:       {system.id()}")
    print(f"Status:       {ov.status or '—'}")
    print(f"PV power:     {_w(ov.pv_power)}")
    print(f"Battery:      {_w(ov.battery_power)}  SoC {_pct(ov.battery_soc)}")
    print(
        f"Grid:         {_w(ov.grid_power)}  (import {_w(ov.grid_consumption_power)}  export {_w(ov.grid_feed_in_power)})"
    )
    print(f"Consumption:  {_w(ov.consumption_power)}")
    print(f"Household:    {_w(ov.household_power)}")
    if ov.ev_chargers_power is not None:
        print(f"EV chargers:  {_w(ov.ev_chargers_power)}")
    if ov.heat_pumps_power is not None:
        print(f"Heat pumps:   {_w(ov.heat_pumps_power)}")
    if ov.acs_power is not None:
        print(f"ACs:          {_w(ov.acs_power)}")
    if ov.self_sufficiency is not None:
        print(f"Self-suff.:   {_pct(ov.self_sufficiency * 100)}")


def cmd_prices(args: argparse.Namespace) -> None:
    system = _get_system()
    today = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    start = today
    end = today + datetime.timedelta(days=1)
    mp: MarketPrices = system.get_prices(
        start=start,
        end=end,
        resolution=args.resolution,
    )
    vat_pct = f"{mp.vat * 100:.0f}%"
    print(f"System:        {system.id()}")
    print(f"Period:        {start.date()}")
    print()
    print(f"{'':25}  {'avg':>9}  {'high':>9}  {'low':>9}  EUR/kWh")
    print(
        f"{'Spot':25}  {mp.average_price:>9.4f}  {mp.highest_price:>9.4f}  {mp.lowest_price:>9.4f}"
    )
    print(
        f"{'+ Grid':25}  {mp.average_price_with_grid_costs:>9.4f}  {mp.highest_price_with_grid_costs:>9.4f}  {mp.lowest_price_with_grid_costs:>9.4f}"
    )
    print(
        f"{'All-in (incl. VAT)':25}  {mp.average_price_all_in:>9.4f}  {mp.highest_price_all_in:>9.4f}  {mp.lowest_price_all_in:>9.4f}"
    )
    print()
    gc_parts = []
    if mp.grid_cost_energy_tax is not None:
        gc_parts.append(f"energy tax {mp.grid_cost_energy_tax:.4f}")
    if mp.grid_cost_purchasing is not None and mp.grid_cost_purchasing != 0:
        gc_parts.append(f"purchasing {mp.grid_cost_purchasing:.4f}")
    if mp.grid_cost_fixed_tariff is not None and mp.grid_cost_fixed_tariff != 0:
        gc_parts.append(f"fixed {mp.grid_cost_fixed_tariff:.4f}")
    if mp.grid_cost_dynamic_markup is not None and mp.grid_cost_dynamic_markup != 0:
        gc_parts.append(f"dynamic {mp.grid_cost_dynamic_markup:.4f}")
    gc_detail = f"  ({', '.join(gc_parts)})" if gc_parts else ""
    print(
        f"Grid costs:    {mp.grid_costs_total:.4f} EUR/kWh  (VAT {vat_pct}){gc_detail}"
    )
    print()
    enwg_active = bool(mp.enwg14a_grid_fee)
    header = f"{'Timestamp':<25}  {'Spot':>9}  {'+ Grid':>9}  {'All-in':>9}"
    if enwg_active:
        header += f"  {'§14a':>9}"
    print(header)
    print("-" * (len(header)))
    for ts in sorted(mp.prices):
        spot = mp.prices[ts]
        grid = mp.prices_with_grid_costs.get(ts, float("nan"))
        all_in = mp.prices_with_grid_costs_and_vat.get(ts, float("nan"))
        row = f"{ts:<25}  {spot:>9.4f}  {grid:>9.4f}  {all_in:>9.4f}"
        if enwg_active:
            enwg = mp.enwg14a_grid_fee_with_vat.get(ts)
            row += f"  {enwg:>9.4f}" if enwg is not None else f"  {'—':>9}"
        print(row)


def cmd_price_config(args: argparse.Namespace) -> None:
    system = _get_system()
    p = system.get_price_customizations()
    print(f"System:            {system.id()}")
    if p.grid_energy_price_eur_per_kwh is not None:
        print(f"Grid price:        {p.grid_energy_price_eur_per_kwh:.4f} €/kWh")
    if p.comparison_energy_price_eur_per_kwh is not None:
        print(f"Comparison price:  {p.comparison_energy_price_eur_per_kwh:.4f} €/kWh")
    if p.monthly_base_price_eur is not None:
        print(f"Monthly base:      {p.monthly_base_price_eur:.2f} €")


def cmd_comparison_price(args: argparse.Namespace) -> None:
    system = _get_system()
    c = system.get_comparison_price()
    print(f"System:            {system.id()}")
    if c.price_eur_per_kwh is not None:
        print(f"Comparison price:  {c.price_eur_per_kwh:.4f} €/kWh")
    else:
        print("Comparison price:  —")


def cmd_price_guarantee(args: argparse.Namespace) -> None:
    system = _get_system()
    customer_id = _resolve_customer_id(args, system)
    pg = system.get_price_guarantee(customer_id)
    print(f"System:    {system.id()}")
    print(f"Customer:  {customer_id}")
    if pg.value is None:
        print("Guarantee: —")
    else:
        unit = pg.unit or ""
        version = f"  ({pg.version})" if pg.version else ""
        print(f"Guarantee: {pg.value:g} {unit}{version}")


def cmd_wallboxes(args: argparse.Namespace) -> None:
    system = _get_system()
    boxes = system.get_wallboxes()
    print(f"System: {system.id()}")
    if not boxes:
        print("No wallboxes registered.")
        return

    # Enrich each wallbox with manufacturer/model/firmware/connection status
    # from the assets endpoint. Match heuristic (name-based, HA-parity): the
    # two endpoints use independent UUIDs, so name is the only join key.
    # RequestError from the secondary call is best-effort — swallow only that
    # via contextlib.suppress; programming errors still surface loudly.
    assets_by_name: dict[str, Any] = {}
    with contextlib.suppress(RequestError):
        for asset in system.get_status_and_assets().assets:
            if asset.type == "EV_CHARGER" and asset.name:
                assets_by_name[asset.name] = asset

    for w in boxes:
        print(f"  {w.name or '—'}")
        print(f"    ID:           {w.id or '—'}")
        print(f"    Assigned EV:  {w.assigned_ev_id or '—'}")
        matched = assets_by_name.get(w.name) if w.name else None
        if matched:
            print(f"    Manufacturer: {matched.manufacturer or '—'}")
            print(f"    Model:        {matched.model or '—'}")
            print(f"    Firmware:     {matched.firmware or '—'}")
            print(f"    Connection:   {matched.connection_status or '—'}")


def cmd_smart_meter(args: argparse.Namespace) -> None:
    system = _get_system()
    m = system.get_smart_meter()
    print(f"Site:              {m.site_id or system.id()}")
    print(f"Control area EIC: {m.control_area_eic or '—'}")
    print(f"DSO BDEW code:    {m.dso_bdew_code or '—'}")
    if m.concession_fee_eur_per_kwh is not None:
        print(f"Concession fee:   {m.concession_fee_eur_per_kwh:.4f} €/kWh")


def cmd_monthly_trading(args: argparse.Namespace) -> None:
    system = _get_system()
    s = system.get_monthly_trading_savings()
    print(f"System:                    {system.id()}")
    if s.average_past_variable_savings_eur is None:
        print("Avg. monthly savings:      —")
    else:
        print(f"Avg. monthly savings:      {s.average_past_variable_savings_eur:.2f} €")


def _print_ai_events(args: argparse.Namespace, fetch_fn_name: str) -> None:
    """Shared body for `ai-decisions` and `optimizations`: same shape,
    same table, different underlying System method."""
    today = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        start = _parse_dt(args.from_date, end_of_day=False) if args.from_date else today
        end = (
            _parse_dt(args.to_date, end_of_day=True)
            if args.to_date
            else today.replace(hour=23, minute=59, second=59)
        )
    except ValueError as e:
        sys.exit(f"Error: invalid date — {e}")
    system = _get_system()
    result = getattr(system, fetch_fn_name)(start=start, end=end)
    print(f"System:  {system.id()}")
    print(f"Period:  {start.date()} – {end.date()}")
    print(f"Events:  {len(result.events)}")
    if not result.events:
        return
    print()
    print(
        f"{'Timestamp':<22}  {'Asset':<8}  {'Decision':<26}  {'Price':>9}  {'SoC':>4}"
    )
    print("-" * 80)
    for ev in sorted(result.events, key=lambda e: e.timestamp):
        soc = f"{ev.state_of_charge}%" if ev.state_of_charge is not None else "—"
        price = f"{ev.market_price:.2f}" if ev.market_price is not None else "—"
        ts = ev.from_time[:19].replace("T", " ")
        print(f"{ts:<22}  {ev.asset:<8}  {ev.decision:<26}  {price:>9}  {soc:>4}")


def cmd_ai_decisions(args: argparse.Namespace) -> None:
    _print_ai_events(args, "get_self_sufficiency_events")


def cmd_site_details(args: argparse.Namespace) -> None:
    system = _get_system()
    d = system.get_site_details()
    print(f"Site:              {d.id}")
    print(f"Name:              {d.name or '—'}")
    print(f"Status:            {d.status or '—'}")
    print(f"EMP type:          {d.emp_type or '—'}")
    print(f"Bidding zone:      {d.bidding_zone or '—'}  ({d.bidding_zone_eic or '—'})")
    print(f"EMS mode:          {d.ems_mode or '—'}")
    print(f"EMS state:         {d.ems_state or '—'}")
    if d.ems_state_reasons:
        print(f"EMS state reasons: {', '.join(d.ems_state_reasons)}")
    print(f"Address:           {_format_address(d)}")
    if d.address_latitude is not None and d.address_longitude is not None:
        print(f"Coordinates:       {d.address_latitude:.4f}, {d.address_longitude:.4f}")
    print(f"Customer ID:       {d.customer_id or '—'}")
    if d.customer is not None:
        name = (
            " ".join(filter(None, [d.customer.first_name, d.customer.last_name])) or "—"
        )
        print(f"Customer:          {name}  <{d.customer.email or '—'}>")
    if d.technical_contact_name:
        print(f"Installer:         {d.technical_contact_name}")
    print(f"Dynamic Pulse:     {'yes' if d.dynamic_pulse_compatible else 'no'}")
    if d.energy_trader_active is not None:
        print(f"Energy trading:    {'yes' if d.energy_trader_active else 'no'}")
    if d.electricity_contract_active is not None:
        print(f"Electricity ctr.:  {'yes' if d.electricity_contract_active else 'no'}")
    if d.impacted_by_enwg is not None:
        print(f"§14a EnWG:         {'yes' if d.impacted_by_enwg else 'no'}")
    if d.grid_connection_point_phases is not None:
        print(f"Grid phases:       {d.grid_connection_point_phases}")
    if d.max_current_per_phase_ampere is not None:
        print(f"Max A/phase:       {d.max_current_per_phase_ampere:g} A")
    if d.earliest_measurement:
        print(f"Earliest measurement: {d.earliest_measurement}")
    if d.emp_reference_id:
        print(f"EMP reference:     {d.emp_reference_id}")
    print(f"Updated:           {d.updated_at or '—'}")


def cmd_customer(args: argparse.Namespace) -> None:
    system = _get_system()
    customer_id = _resolve_customer_id(args, system)
    c = system.get_customer(customer_id)
    name = " ".join(filter(None, [c.first_name, c.last_name])) or "—"
    print(f"Customer:   {c.id}")
    print(f"Name:       {name}")
    print(f"Email:      {c.contact_email or '—'}")
    if c.contact_phone:
        print(f"Phone:      {c.contact_phone}")
    if c.company_name:
        print(f"Company:    {c.company_name}")
    print(f"Address:    {_format_address(c)}")
    print(f"Type:       {c.customer_type or '—'}")
    if c.crm_branch_location:
        print(f"Branch:     {c.crm_branch_location}")


def cmd_subscriptions(args: argparse.Namespace) -> None:
    system = _get_system()
    customer_id = _resolve_customer_id(args, system)
    result = system.get_subscriptions(customer_id)

    print(f"Customer:  {customer_id}")
    print(f"Subscriptions ({result.total_items}):")
    if not result.subscriptions:
        return
    print()
    header = f"  {'Type':<18} {'Status':<8} {'Price/month':>12}  {'Notice':>8}   {'Renewal':<10} Since"
    print(header)
    print("  " + "-" * (len(header) - 2))

    monthly_total = 0.0
    for s in result.subscriptions:
        price_str = f"{s.price_eur:.2f} €" if s.price_eur is not None else "—"
        if s.price_eur:
            monthly_total += s.price_eur
        notice = (
            f"{s.notice_period_number} mo"
            if s.notice_period_number is not None
            and (s.notice_period_interval or "").upper() == "MONTHS"
            else (
                str(s.notice_period_number)
                if s.notice_period_number is not None
                else "—"
            )
        )
        since = (
            s.signed_date[:10]
            if s.signed_date
            else (s.start_date[:10] if s.start_date else "—")
        )
        print(
            f"  {s.type:<18} {s.status:<8} {price_str:>12}  {notice:>8}   {s.renewal or '—':<10} {since}"
        )

    # DYNAMIC_PULSE price guarantee detail line
    for s in result.subscriptions:
        if s.type == "DYNAMIC_PULSE" and s.price_guarantee_value is not None:
            version = (
                f" ({s.price_guarantee_version})" if s.price_guarantee_version else ""
            )
            print()
            print(
                f"  DYNAMIC_PULSE price guarantee: {s.price_guarantee_value:g} {s.price_guarantee_unit or ''}{version}"
            )
            break

    # Current revision of the agreed terms (open-ended validity window)
    current_terms = [
        (s, t)
        for s in result.subscriptions
        for t in s.agreed_terms
        if t.effective_until is None
    ]
    if current_terms:
        print()
        print("Agreed terms (current revision):")
        for s, t in current_terms:
            price = (
                f"{t.price_amount_minor / 100:.2f} {t.price_currency or ''}".strip()
                if t.price_amount_minor is not None
                else "-"
            )
            since = t.effective_from[:10] if t.effective_from else "-"
            print(
                f"  {s.type:<18} rev {t.revision if t.revision is not None else '-'}  {price:>10}  since {since}"
            )

    print()
    print(f"Total monthly: {monthly_total:.2f} €")


def cmd_notifications(args: argparse.Namespace) -> None:
    system = _get_system()
    result = system.get_notifications()
    print(f"System:  {system.id()}")
    print(f"Count:   {len(result.notifications)}")
    if not result.notifications:
        return
    print()
    for n in result.notifications:
        marker = " " if n.read else "*"
        ts = (n.created_at or "")[:19].replace("T", " ")
        print(f"  {marker} [{ts}] {n.type}")
        if n.title:
            print(f"       {n.title}")
        if n.body:
            print(f"       {n.body}")


def cmd_notification_settings(args: argparse.Namespace) -> None:
    system = _get_system()
    s = system.get_notification_settings()
    print(f"System:  {system.id()}")
    print(f"Locale:  {s.lang_code or '—'}")
    print()
    for category, entries in s.settings.items():
        if not entries:
            print(f"  {category:<40}  (not subscribed)")
            continue
        for e in entries:
            active = [
                name
                for name, on in [("app", e.app), ("push", e.push), ("email", e.email)]
                if on
            ]
            ch = ", ".join(active) if active else "(no channels)"
            print(f"  {category:<40}  {ch}")


def cmd_versions(args: argparse.Namespace) -> None:
    v = _client().get_supported_versions()
    print(f"{'':<10}  {'target':<10}  minimum")
    print("-" * 34)
    print(
        f"{'b2b':<10}  {v.b2b.target_version or '—':<10}  {v.b2b.minimum_supported_version or '—'}"
    )
    print(
        f"{'b2c':<10}  {v.b2c.target_version or '—':<10}  {v.b2c.minimum_supported_version or '—'}"
    )


def cmd_me(args: argparse.Namespace) -> None:
    u = _client().get_user()
    name = " ".join(filter(None, [u.first_name, u.last_name])) or "—"
    print(f"User:      {u.id}")
    print(f"Name:      {name}")
    print(f"Email:     {u.email or '—'}")
    if u.phone:
        print(f"Phone:     {u.phone}")
    print(f"Status:    {u.status or '—'}")
    if u.external_id:
        print(f"External:  {u.external_id}")
    if u.created_at:
        print(f"Created:   {u.created_at}")
    if u.connected_systems:
        print()
        print(f"Connected systems ({len(u.connected_systems)}):")
        for s in u.connected_systems:
            print(f"  {s.system_id}  {s.name or '—'}")
            print(f"    {_format_address(s)}")


def cmd_impact(args: argparse.Namespace) -> None:
    system = _get_system()
    i = system.get_impact_overview()
    print(f"System:            {system.id()}")
    print(
        f"CO2 saved (site):  {i.co2_savings_kg:,.1f} kg"
        if i.co2_savings_kg is not None
        else "CO2 saved (site):  —"
    )
    if i.co2_collective_savings_kg is not None:
        print(f"CO2 (community):   {i.co2_collective_savings_kg / 1000:,.0f} t")
    if i.co2_global_savings_estimate_tons is not None:
        print(f"CO2 (global est.): {i.co2_global_savings_estimate_tons:,.0f} t")


def cmd_trader(args: argparse.Namespace) -> None:
    system = _get_system()
    t = system.get_energy_trader()
    print(f"System:                {system.id()}")
    print(f"Status:                {t.status or '—'}")
    if t.green_energy_savings_eur is not None:
        print(f"Green energy savings:  {t.green_energy_savings_eur:,.2f} €")
    if t.energy_trader_savings_eur is not None:
        print(f"Energy trader savings: {t.energy_trader_savings_eur:,.2f} €")


def cmd_ai_summary(args: argparse.Namespace) -> None:
    system = _get_system()
    s = system.get_heartbeat_ai_summary(resolution=args.resolution)
    print(f"System:      {system.id()}")
    print(f"Resolution:  {s.resolution}")
    if s.self_sufficiency_percent is not None:
        print(
            f"Self-suff.:  {s.self_sufficiency_percent * 100:.1f}%   "
            f"(solar {s.self_sufficiency_by_solar_kwh:.1f} kWh, "
            f"battery {s.self_sufficiency_by_battery_kwh:.1f} kWh)"
        )
    if s.earned_amount_eur is not None:
        feed_in = (
            f" @ {s.feed_in_price_eur_per_kwh:.4f} €/kWh"
            if s.feed_in_price_eur_per_kwh is not None
            else ""
        )
        print(
            f"Earned:      {s.earned_amount_eur:.2f} €   "
            f"({s.sold_energy_kwh:.1f} kWh sold{feed_in})"
        )
    if s.co2_saved_kg is not None:
        car = (
            f", ≈ {s.car_travel_emission_km:.0f} car km"
            if s.car_travel_emission_km is not None
            else ""
        )
        prod = (
            f" (PV {s.production_kwh:.1f} kWh)" if s.production_kwh is not None else ""
        )
        print(f"CO2 saved:   {s.co2_saved_kg:.1f} kg{car}{prod}")
    if s.heartbeat_price_eur_per_kwh is not None:
        print(f"HB price:    {s.heartbeat_price_eur_per_kwh:.4f} €/kWh")
    if s.peak_price_avoided_eur is not None:
        detail = ""
        if (
            s.peak_grid_charging_cost_eur is not None
            and s.peak_battery_charging_cost_eur is not None
        ):
            detail = f"  (grid {s.peak_grid_charging_cost_eur:.2f} € − battery {s.peak_battery_charging_cost_eur:.2f} €)"
        print(f"Peak avoided:{s.peak_price_avoided_eur:>7.2f} €{detail}")


def cmd_heartbeat_prices(args: argparse.Namespace) -> None:
    system = _get_system()
    hb = system.get_heartbeat_prices()
    windows = [
        ("day", hb.day),
        ("week", hb.week),
        ("month", hb.month),
        ("half-y", hb.half_year),
        ("year", hb.year),
    ]

    def _fmt(val: Any, spec: str) -> str:
        return format(val, spec) if val is not None else "—"

    rows = [
        ("PV produced (kWh)", "pv_produced_kwh", ",.1f"),
        ("Grid feed-in (kWh)", "grid_feed_in_kwh", ",.1f"),
        ("Grid feed-in comp. (€)", "grid_feed_in_compensation_eur", ",.2f"),
        ("Grid consumed (kWh)", "grid_consumed_kwh", ",.1f"),
        ("Grid consumption cost (€)", "grid_consumption_cost_eur", ",.2f"),
        ("Total consumption (kWh)", "total_consumption_kwh", ",.1f"),
        ("Total energy cost (€)", "total_energy_cost_eur", ",.2f"),
        ("Heartbeat price (€/kWh)", "heartbeat_price_eur_per_kwh", ".4f"),
        ("Comparison tariff (€/kWh)", "comparison_tariff_eur_per_kwh", ".4f"),
        ("Feed-in tariff (€/kWh)", "grid_feed_in_tariff_eur_per_kwh", ".4f"),
        ("Grid buy price (€/kWh)", "grid_consumption_price_eur_per_kwh", ".4f"),
    ]

    print(f"System:  {system.id()}")
    print()
    # Header
    print(f"{'Metric':<28}" + "".join(f"{lbl:>11}" for lbl, _ in windows))
    print("-" * (28 + 11 * len(windows)))
    for label, attr, spec in rows:
        cells = "".join(f"{_fmt(getattr(w, attr), spec):>11}" for _, w in windows)
        print(f"{label:<28}{cells}")

    # Optional §14a EnWG section (Modul 1 flat-rate + Modul 3 variable
    # Netzentgelte). Shown only when any window carries a figure, so
    # accounts outside §14a keep the plain table.
    enwg_rows = [
        ("Modul 1 total savings (€)", "module1_total_savings_eur", ",.2f"),
        ("Modul 3 total savings (€)", "module3_total_savings_eur", ",.2f"),
        ("§14a combined savings (€)", "enwg14a_total_savings_eur", ",.2f"),
        ("Comparison grid fee (€/kWh)", "comparison_grid_fee_eur_per_kwh", ".4f"),
        ("Variable grid fee (€/kWh)", "variable_grid_fee_eur_per_kwh", ".4f"),
    ]
    if any(
        getattr(w, attr) is not None for _, w in windows for _, attr, _ in enwg_rows
    ):
        print()
        print("§14a EnWG")
        print("-" * (28 + 11 * len(windows)))
        for label, attr, spec in enwg_rows:
            cells = "".join(f"{_fmt(getattr(w, attr), spec):>11}" for _, w in windows)
            print(f"{label:<28}{cells}")

    # Implausibility flags
    flagged = [
        name for name, w in windows if w.should_report_implausible_pv_and_feed_in
    ]
    if flagged:
        print()
        print(f"⚠ Implausible PV/feed-in values reported for: {', '.join(flagged)}")


def cmd_savings(args: argparse.Namespace) -> None:
    try:
        from_d = datetime.date.fromisoformat(args.from_date) if args.from_date else None
        to_d = datetime.date.fromisoformat(args.to_date) if args.to_date else None
    except ValueError as e:
        sys.exit(f"Error: invalid date — {e}")
    system = _get_system()
    savings = system.get_energy_savings(from_date=from_d, to_date=to_d)
    range_lbl = f"{from_d} – {to_d}" if from_d or to_d else "(API default window)"
    print(f"System:   {system.id()}")
    print(f"Range:    {range_lbl}")
    if savings.savings_eur is None:
        print("Savings:  —")
    else:
        print(f"Savings:  {savings.savings_eur:.2f} €")


def cmd_energy_today(args: argparse.Namespace) -> None:
    system = _get_system()
    ed = system.get_energy_today(resolution=args.resolution)
    _print_energy(system.id(), ed, args.resolution)


def cmd_energy_historical(args: argparse.Namespace) -> None:
    try:
        from_date = datetime.date.fromisoformat(args.from_date)
        to_date = datetime.date.fromisoformat(args.to_date)
    except ValueError as e:
        sys.exit(f"Error: invalid date — {e}")
    system = _get_system()
    ed = system.get_energy_historical(
        from_date=from_date, to_date=to_date, resolution=args.resolution
    )
    _print_energy(system.id(), ed, args.resolution)


def _print_energy(system_id: str, ed: Any, resolution: str) -> None:
    suf = (
        f"  (self-suff. {ed.self_sufficiency * 100:.0f}%)"
        if ed.self_sufficiency is not None
        else ""
    )
    print(f"System:        {system_id}")
    if ed.updated_at:
        print(f"Updated:       {ed.updated_at}")
    print(f"Resolution:    {resolution}")
    print()
    print(f"{'PV produced:':28} {_kwh(ed.energy_produced_kwh)}{suf}")
    print(f"{'Grid supply:':28} {_kwh(ed.grid_supply_kwh)}")
    print(f"{'Grid feed-in:':28} {_kwh(ed.grid_feed_in_kwh)}")
    print(f"{'Battery charge:':28} {_kwh(ed.battery_charge_kwh)}")
    print(f"{'Battery discharge:':28} {_kwh(ed.battery_discharge_kwh)}")
    print(f"{'Total consumption:':28} {_kwh(ed.consumption_total_kwh)}")
    if ed.consumption_household_total_kwh is not None:
        print(f"{'  Household:':28} {_kwh(ed.consumption_household_total_kwh)}")
    if ed.consumption_ev_total_kwh is not None:
        print(f"{'  EV:':28} {_kwh(ed.consumption_ev_total_kwh)}")
    if ed.consumption_heat_pump_total_kwh is not None:
        print(f"{'  Heat pump:':28} {_kwh(ed.consumption_heat_pump_total_kwh)}")
    if ed.consumption_ac_total_kwh is not None:
        print(f"{'  AC:':28} {_kwh(ed.consumption_ac_total_kwh)}")
    if ed.savings_eur is not None:
        print(f"{'Savings:':28} {ed.savings_eur:.2f} €")
    if ed.timeseries:
        print()
        print(
            f"{'Timestamp':<25}  {'PV':>6}  {'Grid+':>6}  {'Grid-':>6}  {'Bat%':>5}  {'Bat kW':>7}  kW"
        )
        print("-" * 68)
        for ts in sorted(ed.timeseries):
            slot = ed.timeseries[ts]
            pv = f"{slot.production:.3f}" if slot.production is not None else "—"
            gs = f"{slot.grid_supply:.3f}" if slot.grid_supply is not None else "—"
            gf = f"{slot.grid_feed_in:.3f}" if slot.grid_feed_in is not None else "—"
            soc = (
                f"{slot.battery_soc * 100:.1f}%"
                if slot.battery_soc is not None
                else "—"
            )
            bat_kw: float | None = None
            if slot.battery_charge is not None and slot.battery_charge > 0:
                bat_kw = slot.battery_charge
            elif slot.battery_discharge is not None and slot.battery_discharge > 0:
                bat_kw = -slot.battery_discharge
            bat = f"{bat_kw:+.3f}" if bat_kw is not None else "—"
            print(f"{ts:<25}  {pv:>6}  {gs:>6}  {gf:>6}  {soc:>5}  {bat:>7}")


def cmd_ev(args: argparse.Namespace) -> None:
    system = _get_system()
    chargers = system.get_ev_chargers()
    if not chargers:
        print("No EV chargers registered.")
        return
    print(f"System: {system.id()}")
    print()

    # Look up wallbox names so the "Charger:" line reads "Wallbox (uuid)"
    # instead of a bare UUID — helpful in multi-wallbox setups. Best-effort;
    # only the SDK's RequestError is swallowed so real code bugs still surface.
    wallbox_names: dict[str, str] = {}
    with contextlib.suppress(RequestError):
        for wb in system.get_wallboxes():
            if wb.id and wb.name:
                wallbox_names[wb.id] = wb.name

    for ev in chargers:
        soc = f"{ev.current_soc():.0f}%" if ev.current_soc() is not None else "—"
        vehicle_parts = filter(None, [ev.manufacturer(), ev.model()])
        vehicle = " ".join(vehicle_parts) or "—"
        capacity_wh = ev.capacity_wh()
        capacity = f"{capacity_wh / 1000:.0f} kWh" if capacity_wh is not None else "—"
        target = _pct(ev.target_soc())
        default = _pct(ev.default_soc())
        charger_id = ev.assigned_charger_id()
        charger_label = (
            f"{wallbox_names[charger_id]} ({charger_id})"
            if charger_id and charger_id in wallbox_names
            else (charger_id or "—")
        )
        print(f"  {ev.id()}")
        print(f"    Name:      {ev.name() or '—'}")
        print(f"    Vehicle:   {vehicle}  ({capacity})")
        print(f"    Charger:   {charger_label}")
        print(f"    Mode:      {ev.charging_mode().value}")
        print(f"    SoC:       {soc}  (target {target}  default {default})")
        if ev.primary_schedule_departure_time():
            print(f"    Departure: {ev.primary_schedule_departure_time()}")
        if ev.updated_at():
            print(f"    Updated:   {ev.updated_at()}")


def cmd_ev_modes(args: argparse.Namespace) -> None:
    system = _get_system()
    modes = system.get_displayed_ev_charging_modes()
    print(f"System: {system.id()}")
    if not modes:
        print("No EV charging modes available.")
        return
    print("Available EV charging modes:")
    for mode in modes:
        print(f"  {mode.value}")


def cmd_set_ev_mode(args: argparse.Namespace) -> None:
    try:
        mode = ChargingMode(args.mode.upper())
    except ValueError:
        sys.exit(f"Error: invalid mode {args.mode!r}.")

    # The site decides which modes exist; an empty answer defers to the server.
    available = _get_system().get_displayed_ev_charging_modes()
    if available and mode not in available:
        valid = ", ".join(m.value for m in available)
        sys.exit(
            f"Error: mode {mode.value} is not available at this site. Available: {valid}"
        )

    for ev in _resolve_evs(args):
        ev.set_charging_mode(mode)
        print(f"EV {ev.id()}: charging mode set to {mode.value}")


def _resolve_ev(args: argparse.Namespace) -> EVCharger:
    """Return the targeted EVCharger from args.

    ``--ev <id>`` picks a specific one. Without it, the CLI defaults to
    the single registered charger. When several are registered without
    ``--ev``, the command aborts with a listing so the caller cannot
    accidentally steer the wrong vehicle.
    """
    system = _get_system()
    chargers = system.get_ev_chargers()
    if not chargers:
        sys.exit("Error: no EV chargers registered on this system")
    if args.ev:
        ev = next((e for e in chargers if e.id() == args.ev), None)
        if ev is None:
            sys.exit(f"Error: EV charger {args.ev!r} not found")
        return ev
    if len(chargers) > 1:
        lines = [
            "Error: multiple EV chargers registered, --ev is required. Registered:"
        ]
        for c in chargers:
            label = (
                " ".join(filter(None, [c.manufacturer(), c.model()])) or c.name() or "—"
            )
            lines.append(f"  {c.id()}  {label}")
        sys.exit("\n".join(lines))
    return chargers[0]


def _resolve_evs(args: argparse.Namespace) -> list[EVCharger]:
    """Return the list of EVCharger objects a setter should act on.

    ``--all-evs`` targets every registered charger. ``--ev <id>`` picks
    one. Without either flag, the single-charger default applies via
    :func:`_resolve_ev`.
    """
    if getattr(args, "all_evs", False):
        system = _get_system()
        chargers = system.get_ev_chargers()
        if not chargers:
            sys.exit("Error: no EV chargers registered on this system")
        return chargers
    return [_resolve_ev(args)]


def cmd_set_ev_target_soc(args: argparse.Namespace) -> None:
    try:
        soc = float(args.soc)
    except ValueError:
        sys.exit(
            f"Error: invalid SoC value {args.soc!r} — must be a number between 0 and 100"
        )
    if not 0.0 <= soc <= 100.0:
        sys.exit(f"Error: SoC must be between 0 and 100, got {soc}")
    for ev in _resolve_evs(args):
        ev.set_target_soc(soc)
        print(f"EV {ev.id()}: target SoC set to {soc:.0f}%")


def cmd_set_ev_departure(args: argparse.Namespace) -> None:
    for ev in _resolve_evs(args):
        ev.set_primary_departure_time(args.time)
        print(f"EV {ev.id()}: departure time set to {args.time}")


def _parse_month_arg(raw: str) -> datetime.date:
    """Parse a ``YYYY-MM`` CLI argument into the first-of-month date."""
    try:
        year_s, month_s = raw.split("-", 1)
        year = int(year_s)
        month = int(month_s)
        return datetime.date(year, month, 1)
    except (ValueError, TypeError):
        sys.exit(
            f"Error: invalid month {raw!r} — expected YYYY-MM, e.g. 2026-06"
        )


def _fmt_kwh(wh: float | None) -> str:
    return f"{wh / 1000:.2f} kWh" if wh is not None else "—"


def _fmt_kw(w: float | None) -> str:
    return f"{w / 1000:.3f} kW" if w is not None else "—"


def _fmt_money(amount: float | None, currency: str | None) -> str:
    if amount is None:
        return "—"
    return f"{amount:.2f} {currency or ''}".rstrip()


def _fmt_price_per_kwh(amount: float | None, currency: str | None) -> str:
    if amount is None:
        return "—"
    return f"{amount:.4f} {currency or ''}/kWh".strip()


def _fmt_soc(soc: float | None) -> str:
    return f"{soc:.0f}%" if soc is not None else "—"


def cmd_ev_sessions(args: argparse.Namespace) -> None:
    system = _get_system()
    sessions = system.get_active_ev_charging_sessions()
    print(f"System: {system.id()}")
    if not sessions:
        print("No active charging sessions.")
        print(
            "(Empty on accounts without an automated vehicle gateway; "
            "check EVCharger.ev_charging_sessions_supported().)"
        )
        return
    print()
    for s in sessions:
        ev_label = f"{s.ev_display_name or '—'} ({s.ev_id or '—'})"
        charger_label = (
            f"{s.charger_display_name or '—'} ({s.charger_id or '—'})"
        )
        print(f"  Session {s.session_id}")
        print(f"    EV:        {ev_label}")
        print(f"    Charger:   {charger_label}")
        print(f"    Mode:      {s.charging_mode.value}")
        print(
            f"    Phase:     plug={s.plug_state or '—'}  "
            f"state={s.charging_state or '—'}  "
            f"source={s.power_source or '—'}"
        )
        print(
            f"    SoC:       {_fmt_soc(s.current_soc)}  "
            f"(source {s.current_soc_source or '—'})"
        )
        print(
            f"    Power:     {_fmt_kw(s.power_w)}  "
            f"delivered {_fmt_kwh(s.energy_delivered_wh)}  "
            f"duration {s.duration_minutes if s.duration_minutes is not None else '—'} min"
        )
        if s.estimated_reach_at:
            print(
                f"    Estimate:  {_fmt_soc(s.estimated_target_soc)} by "
                f"{s.estimated_reach_at}"
            )
        print(f"    Updated:   {s.updated_at}")


def cmd_ev_sessions_month(args: argparse.Namespace) -> None:
    month = _parse_month_arg(args.month)
    ev = _resolve_ev(args)
    result = ev.get_charging_sessions_for_month(month)
    print(f"EV: {ev.id()}  ({result.ev_display_name or '—'})")
    print(f"Month: {result.month or '—'}")
    print(
        f"Total: {_fmt_kwh(result.total_energy_delivered_wh)}  "
        f"cost {_fmt_money(result.total_cost, result.cost_currency)}"
    )
    if not result.sessions:
        print()
        print("No completed sessions in this month.")
        return
    print()
    print(f"Sessions ({len(result.sessions)}):")
    for s in result.sessions:
        print(f"  {s.session_id}  ({s.status or '—'})")
        print(f"    Started:   {s.started_at or '—'}")
        print(f"    Ended:     {s.ended_at or '—'}")
        print(
            f"    Energy:    {_fmt_kwh(s.energy_delivered_wh)}  "
            f"cost {_fmt_money(s.total_cost, s.cost_currency)}"
        )
        print(
            f"    Sources:   pv {_fmt_kwh(s.energy_from_pv_wh)}  "
            f"grid {_fmt_kwh(s.energy_from_grid_wh)}  "
            f"battery {_fmt_kwh(s.energy_from_battery_wh)}"
        )
        print(
            f"    Prices:    grid {_fmt_price_per_kwh(s.average_grid_price_per_kwh, s.cost_currency)}"
        )
        if s.average_price_per_kwh is not None:
            print(
                f"               effective {_fmt_price_per_kwh(s.average_price_per_kwh, s.cost_currency)}"
            )
        print(
            f"    SoC:       {_fmt_soc(s.start_soc)} → {_fmt_soc(s.end_soc)}  "
            f"(Δ {_fmt_soc(s.delta_soc)})"
        )
        if s.data_quality_issues:
            print("    Data quality:")
            for issue in s.data_quality_issues:
                print(f"      - {issue}")


def cmd_ev_summaries(args: argparse.Namespace) -> None:
    ev = _resolve_ev(args)
    history = ev.get_monthly_summaries()
    print(f"EV: {ev.id()}  ({history.ev_display_name or '—'})")
    if not history.monthly_summaries:
        print("No monthly summaries available.")
        return
    print()
    print(f"{'Month':<28}  {'Energy':>11}  {'Cost':>12}")
    for m in history.monthly_summaries:
        print(
            f"  {m.month or '—':<26}  {_fmt_kwh(m.energy_delivered_wh):>11}  "
            f"{_fmt_money(m.total_cost, m.cost_currency):>12}"
        )


def _mask_id(value: str | None) -> str:
    """Return ``value`` with its middle redacted, last four characters kept.

    Short values collapse to ``"***"``. Composite ``PREFIX:uuid`` strings keep
    the prefix (useful for ``gatewayId`` like ``SMARTCAR:…``).
    """
    if value is None:
        return "—"
    if ":" in value:
        prefix, rest = value.split(":", 1)
        return f"{prefix}:{_mask_id(rest)}"
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}…{value[-4:]}"


def _fmt_supported(flag: bool | None) -> str:
    if flag is None:
        return "None (field absent)"
    return "True" if flag else "False"


def cmd_ev_diagnose(args: argparse.Namespace) -> None:
    """Dump the fields HA needs to decide why session sensors stay empty.

    Prints masked IDs so the output can be shared verbatim in an issue tracker.
    """
    system = _get_system()
    print(f"System: {_mask_id(system.id())}")
    print()
    evs = system.get_ev_chargers()
    wallboxes = system.get_wallboxes()
    if not evs:
        print("No EV chargers registered on this system.")
    for ev in evs:
        label = " ".join(filter(None, [ev.manufacturer(), ev.model()])) or ev.name() or "—"
        print(f"EV: {_mask_id(ev.id())}  {label}")
        print(f"  name:                           {ev.name() or '—'}")
        print(f"  gateway_id:                     {_mask_id(ev.gateway_id())}")
        print(f"  data_source:                    {ev.data_source() or '—'}")
        print(
            f"  ev_charging_sessions_supported: "
            f"{_fmt_supported(ev.ev_charging_sessions_supported())}"
        )
        print(f"  latest_soc:                     {_fmt_soc(ev.latest_soc())}")
        print(f"  latest_soc_timestamp:           {ev.latest_soc_timestamp() or '—'}")
        print(f"  assigned_charger_id:            {_mask_id(ev.assigned_charger_id())}")
        print()
    if not wallboxes:
        print("No wallboxes registered on this system.")
        return
    for wb in wallboxes:
        print(f"Wallbox: {_mask_id(wb.id)}  {wb.name or '—'}")
        print(f"  assigned_ev_id: {_mask_id(wb.assigned_ev_id)}")


def cmd_ems(args: argparse.Namespace) -> None:
    system = _get_system()
    settings = system.get_ems_settings()
    print(f"System:       {system.id()}")
    print(f"EMS mode:     {'AUTO' if settings.auto_mode else 'MANUAL OVERRIDE'}")
    print(f"Time-of-Use:  {'enabled' if settings.time_of_use_enabled else 'disabled'}")
    print(f"Consent:      {'yes' if settings.consent_given else 'no'}")
    print(f"Updated:      {settings.updated_at or '—'}")
    if settings.manual_devices:
        print()
        print("Manual device settings:")
        for dev in settings.manual_devices:
            if dev.type == "EV_CHARGER":
                mode = dev.active_charging_mode or "—"
                ev = dev.assigned_ev_name or dev.assigned_ev_id or "—"
                print(
                    f"  EV_CHARGER  {dev.charger_name or dev.id or '—'}  ->  {mode}  ({ev})"
                )
            elif dev.type == "BATTERY":
                fc = "enabled" if dev.enable_forecast_charging else "disabled"
                print(f"  BATTERY     Forecast charging: {fc}")
            elif dev.type == "HEAT_PUMP":
                surplus = (
                    f"yes  (max {dev.max_solar_surplus_usage_kw:.1f} kW)"
                    if dev.use_solar_surplus
                    and dev.max_solar_surplus_usage_kw is not None
                    else ("yes" if dev.use_solar_surplus else "no")
                )
                print(f"  HEAT_PUMP   {dev.id or '—'}  Solar surplus: {surplus}")
            else:
                print(f"  {dev.type}")


def cmd_weather(args: argparse.Namespace) -> None:
    system = _get_system()
    w = system.get_weather()

    def _day_label(d: Any) -> str:
        symbol = d.weather_description
        sun_h = (
            f"{d.sunshine_minutes / 60:.1f} h"
            if d.sunshine_minutes is not None
            else "—"
        )
        rain = f"{d.precipitation_mm:.1f} mm" if d.precipitation_mm is not None else "—"
        prob = (
            f"{d.precipitation_probability:.0f}%"
            if d.precipitation_probability is not None
            else "—"
        )
        temp = (
            f"{d.temperature_celsius:.1f} °C"
            if d.temperature_celsius is not None
            else "—"
        )
        rise = d.sunrise[:16].replace("T", " ") if d.sunrise else "—"
        sset = d.sunset[:16].replace("T", " ") if d.sunset else "—"
        return f"{symbol:<28}  {temp}  Sun {sun_h}  Rain {rain} ({prob})  Rise {rise}  Set {sset}"

    print(f"System:   {system.id()}")
    print(f"Heute:    {_day_label(w.today)}")
    print(f"Morgen:   {_day_label(w.tomorrow)}")

    if args.forecasts and w.forecasts:
        print()
        print(
            f"{'Zeit (UTC)':<18}  {'Wetter':<28}  {'Temp':>6}  {'Wind':>6}  {'Regen':>8}  {'Prob':>5}  {'Sonne':>6}"
        )
        print("-" * 92)
        for slot in w.forecasts:
            ts = slot.period_start[:16].replace("T", " ")
            desc = slot.weather_description
            temp = (
                f"{slot.temperature_celsius:.1f}°C"
                if slot.temperature_celsius is not None
                else "—"
            )
            wind = f"{slot.wind_speed:.1f} m/s" if slot.wind_speed is not None else "—"
            rain = (
                f"{slot.precipitation_mm:.1f} mm"
                if slot.precipitation_mm is not None
                else "—"
            )
            prob = (
                f"{slot.precipitation_probability:.0f}%"
                if slot.precipitation_probability is not None
                else "—"
            )
            sun = (
                f"{slot.sunshine_minutes:.0f} min"
                if slot.sunshine_minutes is not None
                else "—"
            )
            print(
                f"{ts:<18}  {desc:<28}  {temp:>6}  {wind:>6}  {rain:>8}  {prob:>5}  {sun:>6}"
            )


def _parse_dt(value: str, end_of_day: bool) -> datetime.datetime:
    """Parse a date or datetime string; fill missing time with start/end of day."""
    for fmt in (
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
    ):
        try:
            parsed = datetime.datetime.strptime(value, fmt)
            if fmt == "%Y-%m-%d" and end_of_day:
                parsed = parsed.replace(hour=23, minute=59, second=59)
            return parsed
        except ValueError:
            continue
    raise ValueError(
        f"unrecognised date/time format: {value!r}  (expected YYYY-MM-DD or YYYY-MM-DD HH:MM)"
    )


def cmd_optimizations(args: argparse.Namespace) -> None:
    _print_ai_events(args, "get_optimizations")


def cmd_set_ems(args: argparse.Namespace) -> None:
    auto = args.mode == "auto"
    system = _get_system()
    system.set_ems_mode(auto=auto)
    print(f"System: {system.id()}")
    print(f"EMS mode set to: {'AUTO' if auto else 'MANUAL OVERRIDE'}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _kwh(value: float | None) -> str:
    return f"{value:.2f} kWh" if value is not None else "—"


def _w(value: float | None) -> str:
    if value is None:
        return "—"
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.0f} W"


def _pct(value: float | None) -> str:
    return f"{value:.1f}%" if value is not None else "—"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def _add_customer_id_arg(parser: argparse.ArgumentParser) -> None:
    """Attach the standard optional ``--customer-id`` flag to *parser*."""
    parser.add_argument(
        "--customer-id",
        dest="customer_id",
        metavar="UUID",
        default=None,
        help="Customer UUID (default: looked up via system details)",
    )


def _add_ev_selector_args(parser: argparse.ArgumentParser) -> None:
    """Attach the standard ``--ev`` / ``--all-evs`` selector pair to *parser*."""
    parser.add_argument(
        "--ev",
        metavar="EV_ID",
        default=None,
        help="EV charger ID (required when several are registered)",
    )
    parser.add_argument(
        "--all-evs",
        dest="all_evs",
        action="store_true",
        help="Apply to every registered EV charger",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="1KOMMA5° Heartbeat API CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", metavar="command")
    sub.required = True

    sub.add_parser(
        "info", help="System metadata (address, status, features)"
    ).set_defaults(func=cmd_info)
    sub.add_parser(
        "details", help="Extended system metadata (customer, installer, gateways)"
    ).set_defaults(func=cmd_details)
    sub.add_parser(
        "assets", help="Site connection status + installed hardware assets"
    ).set_defaults(func=cmd_assets)
    sub.add_parser(
        "system-info",
        help="Compact site availability + §14a module enrolment",
    ).set_defaults(func=cmd_system_info)

    features_p = sub.add_parser(
        "features", help="Active site feature flags (per customer + site)"
    )
    _add_customer_id_arg(features_p)
    features_p.set_defaults(func=cmd_features)

    sub.add_parser("live", help="Live power overview").set_defaults(func=cmd_live)

    prices_p = sub.add_parser(
        "prices", help="Market electricity prices (today) [--resolution 1h|15m]"
    )
    prices_p.add_argument(
        "--resolution",
        metavar="RES",
        default="1h",
        choices=["1h", "15m"],
        help="Data resolution: '1h' (default) or '15m'",
    )
    prices_p.set_defaults(func=cmd_prices)

    weather_p = sub.add_parser("weather", help="Weather forecast for the site location")
    weather_p.add_argument(
        "--forecasts",
        action="store_true",
        help="Show 3-hour forecast slots for the next 48 h",
    )
    weather_p.set_defaults(func=cmd_weather)

    sub.add_parser("ev", help="EV charger status").set_defaults(func=cmd_ev)

    sub.add_parser(
        "ev-modes", help="Available EV charging modes for this site"
    ).set_defaults(func=cmd_ev_modes)

    set_ev_p = sub.add_parser("set-ev-mode", help="Set EV charging mode")
    set_ev_p.add_argument(
        "mode",
        metavar="MODE",
        help="Charging mode; `1k5 ev-modes` lists the modes of this site",
    )
    _add_ev_selector_args(set_ev_p)
    set_ev_p.set_defaults(func=cmd_set_ev_mode)

    set_soc_p = sub.add_parser(
        "set-ev-target-soc", help="Set EV target state-of-charge"
    )
    set_soc_p.add_argument("soc", metavar="SOC", help="Target SoC in percent (0–100)")
    _add_ev_selector_args(set_soc_p)
    set_soc_p.set_defaults(func=cmd_set_ev_target_soc)

    set_dep_p = sub.add_parser("set-ev-departure", help="Set EV departure time")
    set_dep_p.add_argument("time", metavar="HH:MM", help="Departure time, e.g. 07:30")
    _add_ev_selector_args(set_dep_p)
    set_dep_p.set_defaults(func=cmd_set_ev_departure)

    sub.add_parser(
        "ev-sessions",
        help="Currently-running EV charging sessions on this site",
    ).set_defaults(func=cmd_ev_sessions)

    ev_sessions_month_p = sub.add_parser(
        "ev-sessions-month",
        help="Completed EV charging sessions for one calendar month",
    )
    ev_sessions_month_p.add_argument(
        "month",
        metavar="YYYY-MM",
        help="Calendar month to list, e.g. 2026-06",
    )
    _add_ev_selector_args(ev_sessions_month_p)
    ev_sessions_month_p.set_defaults(func=cmd_ev_sessions_month)

    ev_summaries_p = sub.add_parser(
        "ev-summaries",
        help="Per-month EV charging totals across all available history",
    )
    _add_ev_selector_args(ev_summaries_p)
    ev_summaries_p.set_defaults(func=cmd_ev_summaries)

    sub.add_parser(
        "ev-diagnose",
        help="Dump the EV-charger fields needed to diagnose empty-session setups",
    ).set_defaults(func=cmd_ev_diagnose)

    sub.add_parser(
        "price-config",
        help="User-configured energy prices (grid, comparison, monthly base)",
    ).set_defaults(func=cmd_price_config)
    sub.add_parser(
        "comparison-price", help="Grid-supplier comparison price (EUR/kWh)"
    ).set_defaults(func=cmd_comparison_price)

    pg_p = sub.add_parser(
        "price-guarantee", help="Contractual electricity-price guarantee"
    )
    _add_customer_id_arg(pg_p)
    pg_p.set_defaults(func=cmd_price_guarantee)

    sub.add_parser(
        "wallboxes", help="Physical wallbox hardware assigned to this system"
    ).set_defaults(func=cmd_wallboxes)
    sub.add_parser(
        "smart-meter",
        help="Smart-meter registration details (EIC, DSO code, concession fee)",
    ).set_defaults(func=cmd_smart_meter)
    sub.add_parser(
        "monthly-trading", help="Average monthly Energy-Trader savings"
    ).set_defaults(func=cmd_monthly_trading)

    ai_dec_p = sub.add_parser(
        "ai-decisions", help="AI self-sufficiency events (companion to 'optimizations')"
    )
    ai_dec_p.add_argument(
        "--from",
        dest="from_date",
        metavar="YYYY-MM-DD[THH:MM]",
        default=None,
        help="Start date/time (default: today 00:00)",
    )
    ai_dec_p.add_argument(
        "--to",
        dest="to_date",
        metavar="YYYY-MM-DD[THH:MM]",
        default=None,
        help="End date/time (default: today 23:59)",
    )
    ai_dec_p.set_defaults(func=cmd_ai_decisions)

    sub.add_parser(
        "site-details", help="Extended site metadata incl. EMS runtime state"
    ).set_defaults(func=cmd_site_details)

    cust_p = sub.add_parser("customer", help="Full customer record (v3)")
    _add_customer_id_arg(cust_p)
    cust_p.set_defaults(func=cmd_customer)

    subs_p = sub.add_parser(
        "subscriptions", help="Customer contracts / subscriptions with monthly cost"
    )
    _add_customer_id_arg(subs_p)
    subs_p.set_defaults(func=cmd_subscriptions)

    sub.add_parser(
        "notifications", help="Recent push/in-app notifications"
    ).set_defaults(func=cmd_notifications)
    sub.add_parser(
        "notification-settings", help="Notification preferences per category"
    ).set_defaults(func=cmd_notification_settings)
    sub.add_parser(
        "versions", help="API compatibility (b2b/b2c target and minimum versions)"
    ).set_defaults(func=cmd_versions)
    sub.add_parser(
        "me", help="Authenticated user profile + connected systems"
    ).set_defaults(func=cmd_me)

    sub.add_parser(
        "impact", help="Lifetime CO2 savings (site + community)"
    ).set_defaults(func=cmd_impact)
    sub.add_parser("trader", help="Lifetime energy-trading savings (€)").set_defaults(
        func=cmd_trader
    )

    sub.add_parser(
        "heartbeat-prices",
        help="Financial breakdown per time window (PV, feed-in, grid, effective HB price)",
    ).set_defaults(func=cmd_heartbeat_prices)

    ai_sum_p = sub.add_parser(
        "ai-summary",
        help="Heartbeat-AI performance summary (self-sufficiency, earnings, CO2)",
    )
    ai_sum_p.add_argument(
        "--resolution",
        metavar="RES",
        default="1M",
        choices=["1W", "1M", "1Y"],
        help="Window: '1W', '1M' (default), or '1Y'. Only '1M' returns all metrics.",
    )
    ai_sum_p.set_defaults(func=cmd_ai_summary)

    savings_p = sub.add_parser(
        "savings", help="Aggregated Heartbeat savings (€) for a date range"
    )
    savings_p.add_argument(
        "--from",
        dest="from_date",
        metavar="YYYY-MM-DD",
        default=None,
        help="Start date (default: API rolling window)",
    )
    savings_p.add_argument(
        "--to",
        dest="to_date",
        metavar="YYYY-MM-DD",
        default=None,
        help="End date (default: API rolling window)",
    )
    savings_p.set_defaults(func=cmd_savings)

    energy_today_p = sub.add_parser(
        "energy-today", help="Energy production and consumption for today"
    )
    energy_today_p.add_argument(
        "--resolution",
        metavar="RES",
        default="1h",
        choices=["1h", "15m"],
        help="Data resolution: '1h' (default) or '15m'",
    )
    energy_today_p.set_defaults(func=cmd_energy_today)

    energy_hist_p = sub.add_parser(
        "energy-historical", help="Historical energy data for a date range"
    )
    energy_hist_p.add_argument(
        "--from",
        dest="from_date",
        metavar="YYYY-MM-DD",
        required=True,
        help="Start date",
    )
    energy_hist_p.add_argument(
        "--to", dest="to_date", metavar="YYYY-MM-DD", required=True, help="End date"
    )
    energy_hist_p.add_argument(
        "--resolution",
        metavar="RES",
        default="1h",
        choices=["1h", "15m"],
        help="Data resolution: '1h' (default) or '15m'",
    )
    energy_hist_p.set_defaults(func=cmd_energy_historical)

    opt_p = sub.add_parser(
        "optimizations", help="AI optimisation decisions for a date range"
    )
    opt_p.add_argument(
        "--from",
        dest="from_date",
        metavar="YYYY-MM-DD[THH:MM]",
        default=None,
        help="Start date/time (default: today 00:00)",
    )
    opt_p.add_argument(
        "--to",
        dest="to_date",
        metavar="YYYY-MM-DD[THH:MM]",
        default=None,
        help="End date/time (default: today 23:59)",
    )
    opt_p.set_defaults(func=cmd_optimizations)

    sub.add_parser("ems", help="EMS mode status").set_defaults(func=cmd_ems)

    set_ems_p = sub.add_parser("set-ems", help="Set EMS operating mode")
    set_ems_p.add_argument(
        "mode",
        choices=["auto", "manual"],
        help="'auto' for automatic optimisation, 'manual' for manual override",
    )
    set_ems_p.set_defaults(func=cmd_set_ems)

    args = parser.parse_args()
    try:
        args.func(args)
    finally:
        for client in list(Client._live):
            client.close()


if __name__ == "__main__":
    main()
