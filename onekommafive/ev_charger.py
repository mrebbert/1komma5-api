"""EV charger resource for the 1KOMMA5° Heartbeat API."""

from __future__ import annotations

import datetime
import re
from typing import TYPE_CHECKING, Any

from .models import (
    ChargingMode,
    ChargingSessionsForMonth,
    EvChargingHistory,
)

if TYPE_CHECKING:
    from .client import Client
    from .system import System


_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
_MONTH_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _normalise_month_arg(
    month: datetime.date | datetime.datetime | str,
) -> str:
    """Return a full ISO-8601 datetime the ``month`` query parameter accepts.

    Accepts ``datetime.date``, ``datetime.datetime`` or a string; short string
    forms (``"YYYY-MM"``, ``"YYYY-MM-DD"``) are padded to midnight UTC. Longer
    strings pass through unchanged, including ones already carrying a time
    component or timezone offset.
    """
    if isinstance(month, datetime.datetime):
        return month.isoformat()
    if isinstance(month, datetime.date):
        return f"{month.year:04d}-{month.month:02d}-01T00:00:00Z"
    if _MONTH_RE.match(month):
        return f"{month}-01T00:00:00Z"
    if _MONTH_DAY_RE.match(month):
        return f"{month}T00:00:00Z"
    return month


class EVCharger:
    """Represents a single EV charger device within a 1KOMMA5° system.

    Instances should be obtained through :meth:`~onekommafive.System.get_ev_chargers`
    rather than constructed directly.

    Args:
        client: An authenticated :class:`~onekommafive.Client`.
        system: The :class:`~onekommafive.System` this charger belongs to.
        data: Raw device dictionary as returned by the Heartbeat API.
    """

    def __init__(self, client: Client, system: System, data: dict[str, Any]) -> None:
        self._client = client
        self._system = system
        self._data = data

    # ------------------------------------------------------------------
    # Read-only properties
    # ------------------------------------------------------------------

    def id(self) -> str:
        """Return the unique device identifier."""
        return str(self._data["id"])

    def name(self) -> str | None:
        """Return the human-readable name configured in the app, or ``None``."""
        return self._data.get("name")

    def manufacturer(self) -> str | None:
        """Return the vehicle manufacturer name (whitespace-stripped), or ``None``."""
        value = self._data.get("manufacturer")
        return value.strip() if value else None

    def model(self) -> str | None:
        """Return the vehicle model name, or ``None``."""
        return self._data.get("model")

    def capacity_wh(self) -> float | None:
        """Return the battery capacity in Wh, or ``None``.

        The site-scoped v2 API surfaces ``capacity`` in either ``Wh`` or
        ``kWh`` depending on the user's setup. This method normalises
        to Wh so the returned value is consistent.
        """
        cap = self._data.get("capacity")
        if not cap:
            return None
        value = float(cap["value"])
        if cap.get("unit") == "kWh":
            value *= 1000
        return value

    def min_charging_current_a(self) -> float | None:
        """Return the minimum charging current in A, or ``None``.

        GridX-backed accounts ship this as ``minChargingCurrent: {value, unit}``.
        SMARTCAR-backed accounts ship a flat ``minChargeCurrentA`` integer.
        The reader accepts either form so callers see a consistent value.
        """
        node = self._data.get("minChargingCurrent")
        if node and node.get("value") is not None:
            return float(node["value"])
        val = self._data.get("minChargeCurrentA")
        return float(val) if val is not None else None

    def max_charging_current_a(self) -> float | None:
        """Return the maximum charging current in A, or ``None``.

        Only surfaced by SMARTCAR-backed vehicle profiles (flat
        ``maxChargeCurrentA`` integer). ``None`` on GridX.
        """
        val = self._data.get("maxChargeCurrentA")
        return float(val) if val is not None else None

    def phases_supported(self) -> list[int]:
        """Return the AC phases the vehicle can charge on, e.g. ``[1, 3]``.

        Only surfaced by SMARTCAR-backed vehicle profiles; ``[]`` on GridX.
        """
        return list(self._data.get("phasesSupported") or [])

    def model_year(self) -> int | None:
        """Return the vehicle's model year, or ``None``."""
        val = self._data.get("year")
        return int(val) if val is not None else None

    def firmware(self) -> str | None:
        """Return the vehicle firmware string (often ``"-"``), or ``None``."""
        return self._data.get("firmware")

    def data_source(self) -> str | None:
        """Return the SoC data-source flag, or ``None``.

        **Observed values:** ``"AUTOMATED"`` (gateway reads live SoC),
        ``"USER_INPUT"`` (user types current SoC into the app). The set
        is open; the SDK returns whichever string the backend sends.
        """
        return self._data.get("dataSource")

    def gateway_id(self) -> str | None:
        """Return the raw vehicle gateway identifier, or ``None``.

        The backend returns a composite string: the prefix before ``":"``
        names the gateway kind, the suffix is its id.

        **Observed prefixes:** ``"SMARTCAR"`` (OEM automated gateway),
        ``"GRIDX"`` (physical GridX device gateway), ``"MANUAL"`` (user-
        tracked vehicle without an automated gateway). Other prefixes are
        plausible on third-party hardware; the SDK returns the full
        composite string unchanged so callers can match the prefix
        themselves.
        """
        return self._data.get("gatewayId")

    def emp_type(self) -> str | None:
        """Return the site-level EMP (energy management platform) type.

        **Observed values:** ``"GRIDX"``, ``"1K5"``. The set is open;
        the SDK returns the raw string. Orthogonal to :meth:`gateway_id`,
        which identifies the vehicle gateway on the same site.
        """
        return self._data.get("empType")

    def latest_soc(self) -> float | None:
        """Return the vehicle-reported live SoC as a percentage (0–100).

        Set by the vehicle gateway (SMARTCAR, …) when it can read the car's
        real SoC; ``None`` when the account has no automated gateway or the
        reading has not yet landed.

        Distinct from :meth:`current_soc`, which returns the manually entered
        ``manualSoc`` used by SMART_CHARGE planning.
        """
        val = self._data.get("latestSoc")
        return float(val * 100) if val is not None else None

    def latest_soc_timestamp(self) -> str | None:
        """Return the ISO-8601 timestamp of the :meth:`latest_soc` reading."""
        return self._data.get("latestSocTimestamp")

    def ev_charging_sessions_supported(self) -> bool | None:
        """Return whether the backend records charging sessions for this vehicle.

        Gates the three session endpoints
        (:meth:`~onekommafive.System.get_active_ev_charging_sessions`,
        :meth:`get_charging_sessions_for_month`, :meth:`get_monthly_summaries`):
        when ``False`` the endpoints return empty lists.

        - ``True`` / ``False`` — the backend returned the flag explicitly.
          Observed ``True`` on SMARTCAR-backed accounts.
        - ``None`` — the field is absent from this response. The list
          endpoint (``GET /api/v2/sites/{sid}/assets/evs``) drops the flag
          for every vehicle, SMARTCAR or not; only the single-vehicle
          endpoint (``GET /api/v2/sites/{sid}/assets/evs/{ev_id}``) carries
          it on gateway-backed vehicles. Callers that need an authoritative
          value should fetch that endpoint via
          :meth:`~onekommafive.System.get_ev_charger_by_id`, or fall back to
          a prefix heuristic on :meth:`gateway_id` such as
          ``ev.gateway_id().startswith("SMARTCAR:")``.
        """
        value = self._data.get("evChargingSessionsSupported")
        if value is None:
            return None
        return bool(value)

    def safety_range_km(self) -> float | None:
        """Return the safety range buffer in km, or ``None``.

        Not surfaced by the v2 API; always ``None``.
        """
        return None

    def assigned_charger_id(self) -> str | None:
        """Return the ID of the physical wallbox assigned to this vehicle, or ``None``.

        Writable via :meth:`assign_charger`.
        """
        return self._data.get("chargerId")

    def manual_soc_timestamp(self) -> str | None:
        """Return the ISO-8601 timestamp of the last manual SoC update, or ``None``."""
        return self._data.get("manualSocTimestamp")

    def updated_at(self) -> str | None:
        """Return the ISO-8601 timestamp of the last record update, or ``None``.

        Not surfaced by the v2 API; always ``None``.
        """
        return None

    def charging_mode(self) -> ChargingMode:
        """Return the currently active :class:`~onekommafive.models.ChargingMode`."""
        return ChargingMode(self._data["chargingMode"])

    def charging_mode_updated_at(self) -> str | None:
        """Return the ISO-8601 timestamp when the charging mode was last changed, or ``None``.

        Not surfaced by the v2 API; always ``None``.
        """
        return None

    def default_soc(self) -> float | None:
        """Return the default target SoC as a percentage (0–100), or ``None``."""
        val = self._data.get("defaultSoc")
        return float(val * 100) if val is not None else None

    def target_soc(self) -> float | None:
        """Return the user-selected target SoC as a percentage (0–100), or ``None``."""
        val = self._data.get("targetSoc")
        return float(val * 100) if val is not None else None

    def primary_schedule_days(self) -> list[str]:
        """Return the list of days in the primary schedule.

        Not surfaced by the v2 API; always ``[]``.
        """
        return []

    def primary_schedule_departure_time(self) -> str | None:
        """Return the scheduled departure time as ``'HH:MM'``, or ``None``."""
        return self._data.get("departureTime")

    def primary_schedule_departure_soc(self) -> float | None:
        """Return the departure-time target SoC as a percentage (0–100).

        Aliases :meth:`target_soc` — v2 API consolidated the two.
        """
        return self.target_soc()

    def secondary_schedule_departure_time(self) -> str | None:
        """Return the secondary departure time as ``'HH:MM'``, or ``None``.

        Not surfaced by the v2 API; always ``None``.
        """
        return None

    def secondary_schedule_departure_soc(self) -> float | None:
        """Return the secondary schedule target departure SoC as a percentage (0–100), or ``None``.

        Not surfaced by the v2 API; always ``None``.
        """
        return None

    def current_soc(self) -> float | None:
        """Return the manually entered current state-of-charge as a percentage (0–100).

        This is the value a user types into the app (``manualSoc``) so that
        smart charging can plan; it does not come from the vehicle. The
        vehicle's own reading, when the wallbox provides one, is
        :attr:`~onekommafive.models.LiveEvCharger.current_soc`.

        Returns ``None`` when the charger is not in
        :attr:`~onekommafive.models.ChargingMode.SMART_CHARGE` mode or when no
        value has been entered.
        """
        if self.charging_mode() != ChargingMode.SMART_CHARGE:
            return None
        manual_soc = self._data.get("manualSoc")
        if manual_soc is None:
            return None
        return float(manual_soc * 100.0)

    # ------------------------------------------------------------------
    # Mutating operations
    # ------------------------------------------------------------------

    def _url(self) -> str:
        """Return the device endpoint URL for this charger."""
        return self._client.heartbeat_url("v2", "sites", self._system.id(), "assets", "evs", self.id())

    async def set_charging_mode(self, mode: ChargingMode) -> None:
        """Change the charging strategy of this EV charger.

        No-ops silently when *mode* matches the currently active mode.

        Args:
            mode: The desired :class:`~onekommafive.models.ChargingMode`.

        Raises:
            RequestError: If the server returns a non-200 response.
        """
        if self.charging_mode() == mode:
            return

        await self._client._request(
            "PATCH",
            self._url(),
            json={"chargingMode": mode.value},
            error_label="Failed to set charging mode",
        )
        self._data["chargingMode"] = mode.value

    async def set_current_soc(self, soc: float) -> None:
        """Set the manually entered current state-of-charge.

        Only effective in :attr:`~onekommafive.models.ChargingMode.SMART_CHARGE`
        mode; silently ignores calls in other modes.

        Args:
            soc: Current SoC as a percentage between 0 and 100 (inclusive).

        Raises:
            RequestError: If the server returns a non-200 response.
        """
        if self.charging_mode() != ChargingMode.SMART_CHARGE:
            return

        soc_decimal = float(soc / 100.0) if soc > 0 else 0.0

        await self._client._request(
            "PATCH",
            self._url(),
            json={"manualSoc": soc_decimal},
            error_label="Failed to set state of charge",
        )
        self._data["manualSoc"] = soc_decimal

    async def set_target_soc(self, soc: float) -> None:
        """Set the target state-of-charge for SMART_CHARGE mode.

        No-ops silently when *soc* matches the current target.

        Args:
            soc: Target SoC as a percentage between 0 and 100 (inclusive).

        Raises:
            RequestError: If the server returns a non-200 response.
        """
        if self.target_soc() == soc:
            return

        soc_decimal = soc / 100.0
        await self._client._request(
            "PATCH",
            self._url(),
            json={"targetSoc": soc_decimal},
            error_label="Failed to set target state of charge",
        )
        self._data["targetSoc"] = soc_decimal

    async def set_primary_departure_time(self, time: str) -> None:
        """Set the scheduled departure time.

        No-ops silently when *time* matches the current departure time.
        The method name keeps its ``primary`` prefix for backwards
        compatibility (v1 API had ``primary``/``secondary`` slots; v2
        has a single slot).

        Args:
            time: Departure time as ``'HH:MM'``, e.g. ``'06:00'``.

        Raises:
            RequestError: If the server returns a non-200 response.
        """
        if self.primary_schedule_departure_time() == time:
            return

        await self._client._request(
            "PATCH",
            self._url(),
            json={"departureTime": time},
            error_label="Failed to set departure time",
        )
        self._data["departureTime"] = time

    async def assign_charger(self, charger_id: str) -> None:
        """Bind this vehicle to the physical wallbox with ``charger_id``.

        The 1KOMMA5° model is 1:1 exclusive: a wallbox is always assigned
        to exactly one EV. Setting ``chargerId`` on this vehicle
        automatically releases whichever EV was previously bound to the
        same wallbox — no separate "unassign" call is needed, and the
        app UI does not expose one either.

        No-ops silently when *charger_id* matches the current assignment.

        Args:
            charger_id: UUID of the target wallbox, discoverable via
                :meth:`~onekommafive.System.get_wallboxes` (each
                :class:`~onekommafive.models.Wallbox` has an ``id``).

        Raises:
            RequestError: If the server returns a non-200 response.
        """
        if self.assigned_charger_id() == charger_id:
            return

        await self._client._request(
            "PATCH",
            self._url(),
            json={"chargerId": charger_id},
            error_label="Failed to assign charger",
        )
        self._data["chargerId"] = charger_id

    # ------------------------------------------------------------------
    # Historical charging sessions
    # ------------------------------------------------------------------

    def _sessions_url(self, *parts: str) -> str:
        """Return the charging-sessions endpoint URL for this vehicle."""
        return self._client.heartbeat_url(
            "v1",
            "sites",
            self._system.id(),
            "assets",
            "evs",
            self.id(),
            "charging-sessions",
            *parts,
        )

    async def get_charging_sessions_for_month(
        self,
        month: datetime.date | datetime.datetime | str,
    ) -> ChargingSessionsForMonth:
        """Retrieve all completed charging sessions for a calendar month.

        ``GET /api/v1/sites/{sid}/assets/evs/{ev_id}/charging-sessions?month=<iso>``

        The API requires a full ISO-8601 datetime for the ``month`` query
        parameter; shorter forms (``"YYYY-MM"``, ``"YYYY-MM-DD"``) are rejected
        with HTTP 400 ``Invalid ISO datetime``. The SDK normalises every accepted
        input to the full form:

        - :class:`datetime.date` → ``YYYY-MM-01T00:00:00Z``
        - :class:`datetime.datetime` → :meth:`~datetime.datetime.isoformat`
        - ``"YYYY-MM"`` → ``YYYY-MM-01T00:00:00Z``
        - ``"YYYY-MM-DD"`` → ``YYYY-MM-DDT00:00:00Z``
        - any longer string (containing ``T``) → passed through unchanged

        Returns an empty :attr:`~onekommafive.models.ChargingSessionsForMonth.sessions`
        list when :meth:`ev_charging_sessions_supported` is ``False``.

        Raises:
            RequestError: If the server returns a non-200 response.
        """
        iso = _normalise_month_arg(month)
        data = await self._client._request(
            "GET",
            self._sessions_url(),
            params={"month": iso},
            error_label="Failed to get charging sessions for month",
        )
        return ChargingSessionsForMonth.from_dict(data)

    async def get_monthly_summaries(self) -> EvChargingHistory:
        """Retrieve per-month charging totals for this vehicle across all years.

        ``GET /api/v1/sites/{sid}/assets/evs/{ev_id}/charging-sessions/monthly-summaries``

        Returns an empty
        :attr:`~onekommafive.models.EvChargingHistory.monthly_summaries`
        list when :meth:`ev_charging_sessions_supported` is ``False``.

        Raises:
            RequestError: If the server returns a non-200 response.
        """
        data = await self._client._request(
            "GET",
            self._sessions_url("monthly-summaries"),
            error_label="Failed to get monthly charging summaries",
        )
        return EvChargingHistory.from_dict(data)

    def __repr__(self) -> str:
        return f"EVCharger(id={self.id()!r}, name={self.name()!r}, mode={self.charging_mode().value!r})"
