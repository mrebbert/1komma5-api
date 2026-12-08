"""Live energy overview model (``/api/v3/systems/{id}/live-overview``)."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class LiveEvCharger:
    """Per-EV-charger snapshot from ``summaryCards.evChargers[]``.

    The 2026-12 backend rollout added per-device cards alongside the
    existing ``liveHeroView.evChargersAggregated`` total so a
    multi-wallbox site can show each box individually.
    """

    appliance_id: str | None
    """Wallbox UUID matching ``Wallbox.id``."""

    power: float | None
    """Instantaneous charging power in W."""

    current_soc: float | None
    """Latest reported state-of-charge as a decimal 0–1, or ``None``
    when no vehicle SoC is available."""

    power_source: str | None
    """Energy source tag the backend attributes the current charging to
    (e.g. ``"PV"`` or ``"GRID"``). ``None`` when idle."""


@dataclass
class LiveHeatPump:
    """Per-heat-pump snapshot from ``summaryCards.heatPumps[]``."""

    appliance_id: str | None
    """Heat-pump UUID."""

    power: float | None
    """Instantaneous power draw in W."""


@dataclass
class LiveOverview:
    """Real-time energy overview for a system.

    All power values are in **Watts**.
    Fields may be ``None`` when the relevant device is not installed or the
    field is absent from the API response.
    """

    timestamp: str | None
    """ISO-8601 timestamp of the reading."""

    status: str | None
    """System connection status, e.g. ``'ONLINE'``."""

    pv_power: float | None
    """Current photovoltaic generation, in W."""

    battery_power: float | None
    """Battery charge (positive) or discharge (negative) power, in W."""

    battery_soc: float | None
    """Battery state-of-charge as a percentage (0–100)."""

    grid_power: float | None
    """Power imported from (positive) or exported to (negative) the grid, in W."""

    grid_consumption_power: float | None
    """Raw grid import power (always ≥ 0), in W (``gridConsumption`` in the API)."""

    grid_feed_in_power: float | None
    """Raw grid export / feed-in power (always ≥ 0), in W (``gridFeedIn`` in the API)."""

    consumption_power: float | None
    """Total site consumption power (all loads combined), in W."""

    household_power: float | None
    """Base household consumption excluding smart devices (EV chargers, heat pumps, ACs), in W."""

    self_sufficiency: float | None
    """Self-sufficiency ratio (0.0–1.0)."""

    ev_chargers_power: float | None
    """Aggregated EV charger power, in W."""

    heat_pumps_power: float | None
    """Aggregated heat pump power, in W."""

    acs_power: float | None
    """Aggregated air-conditioner power, in W."""

    acs_power_direct: float | None
    """Direct AC power draw in W, as reported under
    ``liveHeroView.acsAggregated.powerDirect`` since the 2026-12 rollout.
    ``None`` when the API omits the field (no AC installed)."""

    heat_pumps_power_external: float | None
    """External heat-pump power reading in W, as reported under
    ``heatPumpsAggregated.powerExternal`` (e.g. supplementary meter).
    ``None`` when absent."""

    pv_production_external: float | None
    """External PV production reading in W, as reported under
    ``summaryCards.photovoltaic.productionExternal`` (supplementary
    inverter). ``None`` when absent."""

    ev_chargers: list[LiveEvCharger]
    """Per-wallbox snapshots (power, SoC, source). Empty when no
    wallbox is registered or the API omits the list."""

    heat_pumps: list[LiveHeatPump]
    """Per-heat-pump snapshots. Empty when no heat pump is registered
    or the API omits the list."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LiveOverview":
        """Construct a :class:`LiveOverview` from a raw API response dictionary."""
        hero = data.get("liveHeroView", {})
        cards = data.get("summaryCards", {})

        pv = hero.get("production", {}).get("value")
        consumption = hero.get("consumption", {}).get("value")
        grid_import = hero.get("gridConsumption", {}).get("value")
        grid_export = hero.get("gridFeedIn", {}).get("value")
        soc_frac = hero.get("totalStateOfCharge")

        # Battery: prefer direct summaryCards measurement (sign: negative = charging).
        # Fall back to power-balance derivation when summaryCards is absent.
        raw_battery = (cards.get("battery", {}).get("power") or {}).get("value")
        if raw_battery is not None:
            # Flip sign: API uses negative-for-charging; we use positive-for-charging.
            battery_power: float | None = -raw_battery
        elif None not in (pv, consumption, grid_import, grid_export):
            battery_power = pv + grid_import - grid_export - consumption
        else:
            battery_power = None

        # Grid: prefer direct summaryCards measurement (positive = importing from grid).
        raw_grid = (cards.get("grid", {}).get("power") or {}).get("value")
        if raw_grid is not None:
            grid_power: float | None = raw_grid
        elif None not in (grid_import, grid_export):
            grid_power = grid_import - grid_export
        else:
            grid_power = None

        def _power(node: dict[str, Any] | None) -> float | None:
            return (node or {}).get("power", {}).get("value") if node else None

        def _value(node: dict[str, Any] | None) -> float | None:
            return (node or {}).get("value") if node else None

        acs_agg = hero.get("acsAggregated") or {}
        acs_direct = _value(acs_agg.get("powerDirect"))

        heat_pumps_agg_cards = cards.get("heatPumpsAggregated") or {}
        heat_pumps_power_external = _value(heat_pumps_agg_cards.get("powerExternal"))

        photovoltaic = cards.get("photovoltaic") or {}
        pv_production_external = _value(photovoltaic.get("productionExternal"))

        ev_cards = cards.get("evChargers") or []
        ev_chargers = [
            LiveEvCharger(
                appliance_id=card.get("applianceId"),
                power=_value(card.get("power") or {}),
                current_soc=card.get("currentSoc"),
                power_source=card.get("powerSource"),
            )
            for card in ev_cards
        ]

        hp_cards = cards.get("heatPumps") or []
        heat_pumps = [
            LiveHeatPump(
                appliance_id=card.get("applianceId"),
                power=_value(card.get("power") or {}),
            )
            for card in hp_cards
        ]

        return cls(
            timestamp=data.get("timestamp"),
            status=data.get("status"),
            pv_power=pv,
            battery_power=battery_power,
            battery_soc=soc_frac * 100 if soc_frac is not None else None,
            grid_power=grid_power,
            grid_consumption_power=grid_import,
            grid_feed_in_power=grid_export,
            consumption_power=consumption,
            household_power=_power(cards.get("household")),
            self_sufficiency=hero.get("selfSufficiency"),
            ev_chargers_power=_power(hero.get("evChargersAggregated")),
            heat_pumps_power=_power(hero.get("heatPumpsAggregated")),
            acs_power=_power(hero.get("acsAggregated")),
            acs_power_direct=acs_direct,
            heat_pumps_power_external=heat_pumps_power_external,
            pv_production_external=pv_production_external,
            ev_chargers=ev_chargers,
            heat_pumps=heat_pumps,
            raw=data,
        )
