"""EV / wallbox related models."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

# ---------------------------------------------------------------------------
# Internal helpers for session dataclasses.
# ---------------------------------------------------------------------------


def _soc_from_percent(val: Any) -> float | None:
    """Convert an already-percentage SoC (0-100 integer or float) to float."""
    if val is None:
        return None
    return float(val)


def _power_w(node: dict[str, Any] | None) -> float | None:
    """Return a ``{value, unit}`` power node normalised to Watts."""
    if not node or node.get("value") is None:
        return None
    value = float(node["value"])
    if node.get("unit") == "kW":
        value *= 1000
    return value


def _energy_wh(node: dict[str, Any] | None) -> float | None:
    """Return a ``{value, unit}`` energy node normalised to Wh."""
    if not node or node.get("value") is None:
        return None
    value = float(node["value"])
    if node.get("unit") == "kWh":
        value *= 1000
    return value


def _money(node: dict[str, Any] | None) -> tuple[float | None, str | None]:
    """Return ``(amount, currency)`` from a ``{amount, currency}`` money node."""
    if not node:
        return None, None
    amount = node.get("amount")
    return (float(amount) if amount is not None else None), node.get("currency")


def _rate_per_kwh(node: dict[str, Any] | None) -> float | None:
    """Return the per-kWh amount from a ``{price:{amount,currency}, unit}`` node."""
    if not node:
        return None
    price = node.get("price") or {}
    amount = price.get("amount")
    return float(amount) if amount is not None else None


class ChargingMode(StrEnum):
    """Charging strategy for an EV charger.

    The vendor decides which modes a site offers (see
    :meth:`~onekommafive.System.get_displayed_ev_charging_modes`), so the
    members below are the values seen so far, not a closed set. A value the
    library does not know yet still converts: ``ChargingMode("NEW_MODE")``
    returns a member whose ``value`` is ``"NEW_MODE"``. Only the empty string
    raises ``ValueError``.
    """

    SMART_CHARGE = "SMART_CHARGE"
    """Charge according to the energy-management system's optimisation."""

    QUICK_CHARGE = "QUICK_CHARGE"
    """Charge as fast as possible regardless of grid price."""

    SOLAR_CHARGE = "SOLAR_CHARGE"
    """Charge only when surplus solar power is available."""

    PROGRAM_CHARGE = "PROGRAM_CHARGE"
    """Offered instead of ``SMART_CHARGE`` by sites in an early registration stage."""

    @classmethod
    def _missing_(cls, value: object) -> "ChargingMode | None":
        """Create (and cache) a member for a value the enum does not list."""
        if not isinstance(value, str) or not value:
            return None
        member = str.__new__(cls, value)
        member._name_ = value
        member._value_ = value
        return cls._value2member_map_.setdefault(value, member)  # type: ignore[return-value]


@dataclass
class Wallbox:
    """Physical wallbox hardware assigned to a system.

    Returned by :meth:`~onekommafive.System.get_wallboxes`
    (``GET /api/v1/sites/{id}/assets/ev-chargers``).

    Distinct from :class:`~onekommafive.EVCharger`, which represents the
    **vehicle-side** charging profile (charging mode, target SoC, departure
    schedule) bound to a wallbox via :attr:`assigned_ev_id`.
    """

    id: str | None
    """Canonical wallbox identifier."""

    gridx_hardware_id: str | None
    """Legacy GridX hardware UUID. Always ``None``; kept for
    backwards-compatible presence-check callers."""

    name: str | None
    """Human-readable wallbox name, e.g. ``"Wallbox"``."""

    assigned_ev_id: str | None
    """UUID of the EV/vehicle profile currently paired with this wallbox
    (matches the ``id`` returned by :meth:`~onekommafive.System.get_ev_chargers`)."""

    plugged_in_state: str | None
    """Cable state of the wallbox.

    **Observed value:** ``"PLUGGED_IN"``. The backend may return other
    values (plausibly ``"UNPLUGGED"``) and may omit the field on older
    firmwares; the SDK returns the raw string or ``None`` unchanged."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Wallbox":
        return cls(
            id=data.get("id"),
            gridx_hardware_id=data.get("gridxHardwareId"),
            name=data.get("name"),
            assigned_ev_id=data.get("assignedEvId"),
            plugged_in_state=data.get("pluggedInState"),
            raw=data,
        )


# ---------------------------------------------------------------------------
# Charging sessions
#
# The three session endpoints (active, per-month, monthly-summaries) share
# unit conventions with the rest of the SDK: SoC values are floats in the
# 0–100 range (even though the API ships them as integer percent in these
# responses, unlike the vehicle profile which ships 0–1 decimals). Energy
# values normalise to Wh, power values to W, money amounts to float EUR.
# ---------------------------------------------------------------------------


@dataclass
class ActiveChargingSession:
    """Currently-running EV charging session.

    Element of the list returned by
    :meth:`~onekommafive.System.get_active_ev_charging_sessions`
    (``GET /api/v1/sites/{id}/ev-charging-sessions/active``). The endpoint
    is **site-scoped**: one entry per vehicle currently plugged into one of
    the site's wallboxes; filter by :attr:`ev_id` for a specific vehicle.

    Only populated on vehicles whose
    :meth:`~onekommafive.EVCharger.ev_charging_sessions_supported` flag is
    true (SMARTCAR-backed accounts as of 2026-12; GridX-backed vehicles do
    not surface live sessions).

    **String field conventions.** Fields typed as ``str | None`` are open
    enumerations: they ship whichever value the backend sends, with the
    observed set documented per attribute. Match defensively: the backend
    can introduce new values without a SDK release, and the SDK returns
    the raw string in that case.
    """

    session_id: str
    """Backend session identifier, e.g. ``"<charger_uuid>:unknown"``."""

    updated_at: str
    """ISO-8601 timestamp of the last telemetry update."""

    ev_id: str | None
    """UUID of the vehicle this session belongs to."""

    ev_display_name: str | None
    """Human-readable vehicle name as stored in the app, e.g. ``"My Car"``."""

    charger_id: str | None
    """UUID of the wallbox the vehicle is plugged into."""

    charger_display_name: str | None
    """Human-readable wallbox name as stored in the app, e.g. ``"Wallbox"``."""

    charging_mode: ChargingMode
    """Active charging strategy at the time of the measurement."""

    plug_state: str | None
    """Plug state reported by the wallbox.

    **Observed value:** ``"PLUGGED_IN"``. The backend may return other
    states (plausibly ``"UNPLUGGED"``, ``"DISCONNECTED"``,
    ``"PLUG_ERROR"``); the SDK passes the raw string through."""

    charging_state: str | None
    """Charging state reported by the wallbox.

    **Observed value:** ``"CHARGING"``. The backend may return other
    states (plausibly ``"IDLE"``, ``"PAUSED"``, ``"COMPLETE"``,
    ``"WAITING"``, ``"ERROR"``); the SDK passes the raw string through."""

    power_source: str | None
    """Dominant energy source for the current draw.

    **Observed value:** ``"GRID"``. The backend may return other sources
    (plausibly ``"PV"``, ``"BATTERY"``, ``"MIXED"``); the SDK passes the
    raw string through."""

    current_soc: float | None
    """Vehicle-reported state of charge as a percentage (0–100), or ``None``."""

    current_soc_source: str | None
    """Provenance of :attr:`current_soc`.

    **Observed values:** ``"MEASURED"``, ``"CALCULATED"``. Open set; the
    SDK passes the raw string through."""

    power_w: float | None
    """Instantaneous charging power in Watts (normalised from ``metrics.power``)."""

    energy_delivered_wh: float | None
    """Energy delivered so far in this session, in Wh (normalised)."""

    duration_minutes: int | None
    """Elapsed charging time in minutes."""

    plan: dict[str, Any] | None
    """Raw ``plan`` block.

    **Observed:** ``None`` for ``QUICK_CHARGE``. Populated shape for
    ``SMART_CHARGE`` / ``SOLAR_CHARGE`` is not yet captured, so the SDK
    passes whatever the backend sends through as a bare dict without
    structural assumptions."""

    estimated_target_soc: float | None
    """SoC (0–100) the backend projects the session will reach by
    :attr:`estimated_reach_at`, or ``None`` when no estimate is available."""

    estimated_reach_at: str | None
    """ISO-8601 timestamp at which :attr:`estimated_target_soc` is projected
    to be reached, or ``None``."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ActiveChargingSession":
        ev = data.get("ev") or {}
        charger = data.get("evCharger") or {}
        phase = data.get("phase") or {}
        soc = data.get("soc") or {}
        metrics = data.get("metrics") or {}
        reach = data.get("estimatedReach") or {}
        return cls(
            session_id=str(data.get("sessionId")),
            updated_at=str(data.get("updatedAt")),
            ev_id=ev.get("id"),
            ev_display_name=ev.get("displayName"),
            charger_id=charger.get("id"),
            charger_display_name=charger.get("displayName"),
            charging_mode=ChargingMode(data.get("chargingMode") or ""),
            plug_state=phase.get("plugState"),
            charging_state=phase.get("chargingState"),
            power_source=phase.get("powerSource"),
            current_soc=_soc_from_percent(soc.get("currentPercent")),
            current_soc_source=soc.get("currentPercentSource"),
            power_w=_power_w(metrics.get("power")),
            energy_delivered_wh=_energy_wh(metrics.get("energyDelivered")),
            duration_minutes=metrics.get("durationMinutes"),
            plan=data.get("plan"),
            estimated_target_soc=_soc_from_percent(reach.get("targetSocPercent"))
            if reach
            else None,
            estimated_reach_at=reach.get("reachAt") if reach else None,
            raw=data,
        )


@dataclass
class CompletedChargingSession:
    """A past (completed, aborted, …) charging session.

    Element of :attr:`ChargingSessionsForMonth.sessions`.

    **String field conventions.** Same as
    :class:`ActiveChargingSession`: ``str | None`` fields ship whichever
    value the backend sends, with the observed set documented per
    attribute. Match defensively; new values pass through unchanged.
    """

    session_id: str
    """Backend session identifier."""

    status: str | None
    """Lifecycle status.

    **Observed value:** ``"COMPLETED"``. The backend may return other
    states for sessions that did not finish cleanly (plausibly
    ``"IN_PROGRESS"``, ``"ABORTED"``, ``"INTERRUPTED"``); the SDK passes
    the raw string through."""

    started_at: str | None
    """ISO-8601 session start timestamp."""

    ended_at: str | None
    """ISO-8601 session end timestamp."""

    charger_id: str | None
    """UUID of the wallbox used."""

    charger_display_name: str | None
    """Human-readable wallbox name."""

    energy_delivered_wh: float | None
    """Total energy delivered by this session in Wh (normalised from kWh)."""

    total_cost: float | None
    """Total cost of the session, parsed from ``summary.totalCost.amount``.
    Value is in the currency reported by :attr:`cost_currency`."""

    cost_currency: str | None
    """ISO currency code for :attr:`total_cost`, :attr:`average_grid_price_per_kwh`
    and :attr:`average_price_per_kwh`.

    **Observed value:** ``"EUR"`` on DE accounts. 1KOMMA5° operates
    across several countries (plausibly ``"CHF"``, ``"SEK"``, ``"GBP"``,
    ``"AUD"``, …); the SDK returns the raw string without conversion."""

    energy_from_pv_wh: float | None
    """Portion of :attr:`energy_delivered_wh` sourced from PV, in Wh."""

    energy_from_grid_wh: float | None
    """Portion sourced from grid, in Wh."""

    energy_from_battery_wh: float | None
    """Portion sourced from the home battery, in Wh."""

    average_grid_price_per_kwh: float | None
    """Volume-weighted grid tariff during the session, per kWh.
    Represents what the energy would have cost at pure grid supply.
    Currency: :attr:`cost_currency`."""

    average_price_per_kwh: float | None
    """Volume-weighted effective price actually paid, per kWh.
    Reflects PV / battery contribution and is typically lower than
    :attr:`average_grid_price_per_kwh`. Currency: :attr:`cost_currency`."""

    start_soc: float | None
    """SoC (0–100) at :attr:`started_at`, or ``None``."""

    start_soc_source: str | None
    """Provenance of :attr:`start_soc`.

    **Observed values:** ``"MEASURED"``, ``"CALCULATED"``. Open set."""

    end_soc: float | None
    """SoC (0–100) at :attr:`ended_at`, or ``None``."""

    end_soc_source: str | None
    """Provenance of :attr:`end_soc`. Same open set as
    :attr:`start_soc_source`."""

    delta_soc: float | None
    """SoC gain over the session (0–100 scale)."""

    delta_soc_source: str | None
    """Provenance of :attr:`delta_soc`.

    **Observed value:** ``"CALCULATED"`` (the backend derives it from
    start/end SoC). Open set; the SDK returns the raw string."""

    assigned_ev_onboarding_type: str | None
    """How the vehicle was onboarded.

    **Observed value:** ``"AUTOMATED"``. Plausibly ``"MANUAL"`` for
    user-driven setups; the SDK passes the raw string through."""

    rated_capacity_wh: float | None
    """Battery capacity used by the backend for %→kWh conversions, in Wh."""

    data_quality_issues: list[str]
    """Free-form backend diagnostics.

    **Observed items:** ``"pv_direct_out_of_range"``,
    ``"ev_telemetry:missing ev - <uuid> single resolution telemetry"``,
    ``"charger_telemetry:missing ev_charger - <uuid> single resolution telemetry"``.
    The set is open-ended; entries are passed through verbatim and the
    SDK does not parse or categorise them."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CompletedChargingSession":
        summary = data.get("summary") or {}
        charger = data.get("evCharger") or {}
        energy = data.get("energy") or {}
        cost = data.get("cost") or {}
        soc = data.get("soc") or {}
        total_cost, cost_currency = _money(summary.get("totalCost"))
        return cls(
            session_id=str(data.get("sessionId")),
            status=data.get("status"),
            started_at=data.get("startedAt"),
            ended_at=data.get("endedAt"),
            charger_id=charger.get("id"),
            charger_display_name=charger.get("displayName"),
            energy_delivered_wh=_energy_wh(summary.get("energyDelivered")),
            total_cost=total_cost,
            cost_currency=cost_currency,
            energy_from_pv_wh=_energy_wh(energy.get("fromPv")),
            energy_from_grid_wh=_energy_wh(energy.get("fromGrid")),
            energy_from_battery_wh=_energy_wh(energy.get("fromBattery")),
            average_grid_price_per_kwh=_rate_per_kwh(cost.get("averageGridPrice")),
            average_price_per_kwh=_rate_per_kwh(cost.get("averagePrice")),
            start_soc=_soc_from_percent(soc.get("startPercent")),
            start_soc_source=soc.get("startPercentSource"),
            end_soc=_soc_from_percent(soc.get("endPercent")),
            end_soc_source=soc.get("endPercentSource"),
            delta_soc=_soc_from_percent(soc.get("deltaPercent")),
            delta_soc_source=soc.get("deltaPercentSource"),
            assigned_ev_onboarding_type=data.get("assignedEvOnboardingType"),
            rated_capacity_wh=_energy_wh(data.get("ratedCapacity")),
            data_quality_issues=list(data.get("dataQualityIssues") or []),
            raw=data,
        )


@dataclass
class ChargingSessionsForMonth:
    """All EV charging sessions in a single calendar month.

    Returned by :meth:`~onekommafive.EVCharger.get_charging_sessions_for_month`
    (``GET /api/v1/sites/{id}/assets/evs/{ev_id}/charging-sessions?month=<iso>``).
    """

    ev_id: str | None
    """UUID of the vehicle these sessions belong to."""

    ev_display_name: str | None
    """Human-readable vehicle name."""

    month: str | None
    """ISO-8601 datetime echoing the ``month`` query parameter (first-of-month)."""

    total_energy_delivered_wh: float | None
    """Monthly energy total across :attr:`sessions`, in Wh."""

    total_cost: float | None
    """Monthly cost total in the currency reported by :attr:`cost_currency`."""

    cost_currency: str | None
    """ISO currency code of :attr:`total_cost`. Backend-supplied; the SDK
    does not convert values between currencies."""

    sessions: list[CompletedChargingSession]
    """Individual completed sessions in the month, ordered as returned by the API."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChargingSessionsForMonth":
        ev = data.get("ev") or {}
        summary = data.get("summary") or {}
        total_cost, cost_currency = _money(summary.get("totalCost"))
        sessions = [
            CompletedChargingSession.from_dict(s) for s in (data.get("sessions") or [])
        ]
        return cls(
            ev_id=ev.get("id"),
            ev_display_name=ev.get("displayName"),
            month=data.get("month"),
            total_energy_delivered_wh=_energy_wh(summary.get("energyDelivered")),
            total_cost=total_cost,
            cost_currency=cost_currency,
            sessions=sessions,
            raw=data,
        )


@dataclass
class MonthlyChargingSummary:
    """Per-month charging aggregate for an EV.

    Element of :attr:`EvChargingHistory.monthly_summaries`.
    """

    month: str | None
    """ISO-8601 datetime (first of month) this bucket represents."""

    energy_delivered_wh: float | None
    """Energy delivered during the month, in Wh."""

    total_cost: float | None
    """Cost accrued during the month in the currency reported by
    :attr:`cost_currency`."""

    cost_currency: str | None
    """ISO currency code of :attr:`total_cost`."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MonthlyChargingSummary":
        summary = data.get("summary") or {}
        total_cost, cost_currency = _money(summary.get("totalCost"))
        return cls(
            month=data.get("month"),
            energy_delivered_wh=_energy_wh(summary.get("energyDelivered")),
            total_cost=total_cost,
            cost_currency=cost_currency,
            raw=data,
        )


@dataclass
class EvChargingHistory:
    """Per-vehicle monthly charging history across all available years.

    Returned by :meth:`~onekommafive.EVCharger.get_monthly_summaries`
    (``GET /api/v1/sites/{id}/assets/evs/{ev_id}/charging-sessions/monthly-summaries``).

    The API nests months under years (``years[].months[]``); this wrapper
    flattens them into :attr:`monthly_summaries`, preserving the API's
    order (newest month first within a year, newest year first).
    """

    ev_id: str | None
    """UUID of the vehicle."""

    ev_display_name: str | None
    """Human-readable vehicle name."""

    monthly_summaries: list[MonthlyChargingSummary]
    """Flattened month buckets across all years returned by the API."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EvChargingHistory":
        ev = data.get("ev") or {}
        summaries: list[MonthlyChargingSummary] = []
        for year_entry in data.get("years") or []:
            for month_entry in year_entry.get("months") or []:
                summaries.append(MonthlyChargingSummary.from_dict(month_entry))
        return cls(
            ev_id=ev.get("id"),
            ev_display_name=ev.get("displayName"),
            monthly_summaries=summaries,
            raw=data,
        )
