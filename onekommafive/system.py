"""System resource for the 1KOMMA5° Heartbeat API."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, Any

from .models import (
    ActiveChargingSession,
    ChargingMode,
    ComparisonPrice,
    Customer,
    DeviceGateway,
    EmsSettings,
    EnergyData,
    EnergyTrader,
    HeartbeatAiSummary,
    HeartbeatPrices,
    HeartbeatSavings,
    ImpactOverview,
    LiveOverview,
    MarketPrices,
    MonthlyTradingSavings,
    NotificationSettings,
    NotificationsList,
    OptimizationEvents,
    PriceCustomizations,
    PriceGuarantee,
    SelfSufficiencyEvents,
    SiteDetails,
    SiteStatus,
    SiteSystemInfo,
    SmartMeter,
    SubscriptionEligibilityList,
    SubscriptionsList,
    SystemDetails,
    SystemInfo,
    Wallbox,
    WeatherData,
)

if TYPE_CHECKING:
    from .client import Client
    from .ev_charger import EVCharger


_PRICE_RESOLUTION_SECONDS = {"1h": 3600, "15m": 900}


def _align_price_range(
    start: datetime.datetime,
    end: datetime.datetime,
    resolution: str,
) -> tuple[datetime.datetime, datetime.datetime]:
    """Snap start down and end up to the resolution boundary.

    The /charts/market-prices endpoint validates that both timestamps
    align to the resolution grid (whole hour for "1h", 15-min slot for
    "15m") and returns HTTP 422 otherwise. Unknown resolutions pass
    through unchanged so the API surfaces its own error.
    """
    step = _PRICE_RESOLUTION_SECONDS.get(resolution)
    if step is None:
        return start, end

    epoch = datetime.datetime(1970, 1, 1, tzinfo=start.tzinfo)

    def _floor(ts: datetime.datetime) -> datetime.datetime:
        delta = int((ts - epoch).total_seconds())
        return ts - datetime.timedelta(
            seconds=delta % step, microseconds=ts.microsecond
        )

    def _ceil(ts: datetime.datetime) -> datetime.datetime:
        floored = _floor(ts)
        return floored if floored == ts else floored + datetime.timedelta(seconds=step)

    return _floor(start), _ceil(end)


class System:
    """A single 1KOMMA5° energy system (site).

    Obtain via :class:`~onekommafive.Systems` rather than constructing directly.
    """

    def __init__(self, client: Client, data: dict[str, Any]) -> None:
        self._client = client
        self._data = data

    # ------------------------------------------------------------------
    # URL helpers
    # ------------------------------------------------------------------

    def _systems_url(self, version: str, *parts: str) -> str:
        """Heartbeat URL scoped to this system (``/api/{version}/systems/{id}/...``)."""
        return self._client.heartbeat_url(version, "systems", self.id(), *parts)

    def _sites_url(self, version: str, *parts: str) -> str:
        """Heartbeat URL scoped to this site (``/api/{version}/sites/{id}/...``)."""
        return self._client.heartbeat_url(version, "sites", self.id(), *parts)

    # ------------------------------------------------------------------
    # Identity
    # ------------------------------------------------------------------

    def id(self) -> str:
        return str(self._data["id"])

    async def info(self) -> SystemInfo:
        """Return static metadata for this system (``GET /api/v4/systems/{id}``)."""
        data = await self._client._request(
            "GET",
            self._systems_url("v4"),
            error_label="Failed to get system info",
        )
        return SystemInfo.from_dict(data)

    async def get_details(self) -> SystemDetails:
        """Return extended metadata (``GET /api/v1/systems/{id}/details``).

        Richer than :meth:`info`: includes EMP type, technical contact,
        embedded customer details, smart-meter status, earliest measurement
        date, and installed device gateways.
        """
        data = await self._client._request(
            "GET",
            self._systems_url("v1", "details"),
            error_label="Failed to get system details",
        )
        return SystemDetails.from_dict(data)

    async def get_status_and_assets(self) -> SiteStatus:
        """Return site connection status and installed asset inventory."""
        data = await self._client._request(
            "GET",
            self._sites_url("v3", "status-and-assets"),
            error_label="Failed to get site status and assets",
        )
        return SiteStatus.from_dict(data)

    async def get_system_info(self) -> SiteSystemInfo:
        """Return the compact site-level system info.

        ``GET /api/v1/sites/{id}/system-info``. Added in the 2026-10
        backend rollout; carries ``availability`` and the §14a module
        the site is enrolled in (``None`` when not enrolled).
        """
        data = await self._client._request(
            "GET",
            self._sites_url("v1", "system-info"),
            error_label="Failed to get site system info",
        )
        return SiteSystemInfo.from_dict(data)

    async def get_device_gateways(self) -> list[DeviceGateway]:
        """Return all device gateways registered to this system.

        ``GET /api/v2/device-gateways?systemId={id}``. Richer than the nested
        gateway list on :class:`SystemDetails`: adds gateway ``type``, GridX
        backend identifiers, installer name, and registration timestamps.
        """
        data = await self._client._request(
            "GET",
            self._client.heartbeat_url("v2", "device-gateways"),
            params={"systemId": self.id()},
            error_label="Failed to get device gateways",
        )
        return [DeviceGateway.from_dict(g) for g in data.get("data", [])]

    async def get_active_features(self, customer_id: str) -> list[str]:
        """Return active feature flags for this site (e.g. ``"DYNAMIC_TARIFF"``).

        ``customer_id`` is available via :meth:`get_details`
        (``SystemDetails.customer_id``). The BFF route wraps the list
        under a ``features`` key; the direct route returns a bare list.
        """
        if self._client.gateway == "bff":
            url = self._client.bff_url("v1", "active-features", "sites", self.id())
            params = {"customerId": customer_id}
        else:
            url = self._client.identity_url("v2", "customers", customer_id, "sites", self.id(), "active-features")
            params = {}
        data = await self._client._request(
            "GET", url, params=params, error_label="Failed to get active features"
        )
        if isinstance(data, dict):
            return list(data.get("features", []))
        return list(data)

    # ------------------------------------------------------------------
    # Live data
    # ------------------------------------------------------------------

    async def get_live_overview(self) -> LiveOverview:
        """Fetch the current real-time energy overview for this system."""
        data = await self._client._request(
            "GET",
            self._systems_url("v3", "live-overview"),
            error_label="Failed to get live overview",
        )
        return LiveOverview.from_dict(data)

    # ------------------------------------------------------------------
    # EV chargers
    # ------------------------------------------------------------------

    async def get_displayed_ev_charging_modes(self) -> list[ChargingMode]:
        """Fetch the EV charging modes available (and enabled) for this site."""
        data = await self._client._request(
            "GET",
            self._sites_url("v1", "assets", "evs", "displayed-ev-charging-modes"),
            error_label="Failed to get displayed EV charging modes",
        )
        return [
            ChargingMode(entry["type"])
            for entry in data.get("displayedEvChargingModes", [])
            if not entry.get("disabled", False)
        ]

    async def get_ev_chargers(self) -> list[EVCharger]:
        """Retrieve all EV (vehicle-side) charging profiles bound to this site.

        ``GET /api/v2/sites/{id}/assets/evs``.

        The list response carries the static vehicle data (name, manufacturer,
        model, capacity, charging mode, target SoC, `gatewayId`, flat
        min/max charging current, `phasesSupported`, `year`, `firmware`,
        `chargerId`) for every registered vehicle, but it drops the three
        dynamic SMARTCAR fields: `latestSoc`, `latestSocTimestamp` and
        `evChargingSessionsSupported`. To read those for a specific vehicle,
        call :meth:`get_ev_charger_by_id` with its id.
        """
        from .ev_charger import EVCharger

        data = await self._client._request(
            "GET",
            self._sites_url("v2", "assets", "evs"),
            error_label="Failed to get EV chargers",
        )
        return [EVCharger(self._client, self, ev) for ev in data]

    async def get_ev_charger_by_id(self, ev_id: str) -> EVCharger:
        """Retrieve the full vehicle profile for one EV on this site.

        ``GET /api/v2/sites/{id}/assets/evs/{ev_id}``.

        Unlike :meth:`get_ev_chargers`, the single-vehicle response carries
        the three dynamic SMARTCAR fields ``latestSoc``,
        ``latestSocTimestamp`` and ``evChargingSessionsSupported`` when the
        vehicle has an automated gateway. Call this once per vehicle at
        setup time if you need the live SoC or an authoritative support
        flag; the list endpoint is cheaper for everything else.

        Raises:
            RequestError: If the server returns a non-200 response
                (for example when ``ev_id`` is not registered on this site).
        """
        from .ev_charger import EVCharger

        data = await self._client._request(
            "GET",
            self._sites_url("v2", "assets", "evs", ev_id),
            error_label=f"Failed to get EV charger {ev_id!r}",
        )
        return EVCharger(self._client, self, data)

    async def get_active_ev_charging_sessions(self) -> list[ActiveChargingSession]:
        """Retrieve all currently-running EV charging sessions on this site.

        ``GET /api/v1/sites/{id}/ev-charging-sessions/active``

        Site-scoped: the response contains one entry per vehicle currently
        plugged into one of the site's wallboxes. Filter by
        :attr:`~onekommafive.models.ActiveChargingSession.ev_id` for a
        single-vehicle view.

        Returns an empty list when no vehicle is currently charging, or when
        none of the site's vehicles have
        :meth:`~onekommafive.EVCharger.ev_charging_sessions_supported`
        enabled (typical for pure GridX setups).
        """
        data = await self._client._request(
            "GET",
            self._sites_url("v1", "ev-charging-sessions", "active"),
            error_label="Failed to get active EV charging sessions",
        )
        sessions = (data or {}).get("sessions") or []
        return [ActiveChargingSession.from_dict(s) for s in sessions]

    # ------------------------------------------------------------------
    # Energy data
    # ------------------------------------------------------------------

    async def get_energy_today(self, resolution: str = "1h") -> EnergyData:
        """Fetch today's energy production and consumption (``resolution``: ``"1h"`` or ``"15m"``)."""
        data = await self._client._request(
            "GET",
            self._systems_url("v2", "energy-today"),
            params={"resolution": resolution},
            error_label="Failed to get energy today",
        )
        return EnergyData.from_dict(data)

    async def get_energy_savings(
        self,
        from_date: datetime.date | None = None,
        to_date: datetime.date | None = None,
    ) -> HeartbeatSavings:
        """Fetch aggregated Heartbeat savings for an inclusive date range.

        When both dates are omitted the API returns its default rolling
        window (undocumented). Dates must be date-only (``YYYY-MM-DD``);
        passing ISO datetimes with a time component is rejected by the API.
        """
        params: dict[str, str] = {}
        if from_date is not None:
            params["from"] = from_date.isoformat()
        if to_date is not None:
            params["to"] = to_date.isoformat()
        data = await self._client._request(
            "GET",
            self._systems_url("v1", "energy-savings"),
            params=params or None,
            error_label="Failed to get energy savings",
        )
        return HeartbeatSavings.from_dict(data)

    async def get_energy_historical(
        self,
        from_date: datetime.date,
        to_date: datetime.date,
        resolution: str = "1h",
    ) -> EnergyData:
        """Fetch historical energy data for an inclusive date range.

        For ``resolution="15m"`` both dates must be the same day; for ``"1h"``
        ``to_date`` may be at most one day after ``from_date``.
        """
        data = await self._client._request(
            "GET",
            self._systems_url("v3", "energy-historical"),
            params={
                "from": from_date.isoformat(),
                "to": to_date.isoformat(),
                "resolution": resolution,
            },
            error_label="Failed to get historical energy data",
        )
        return EnergyData.from_dict(data)

    # ------------------------------------------------------------------
    # EMS
    # ------------------------------------------------------------------

    async def get_ems_settings(self) -> EmsSettings:
        """Fetch the current energy-management system settings."""
        data = await self._client._request(
            "GET",
            self._systems_url("v1", "ems", "actions", "get-settings"),
            error_label="Failed to get EMS settings",
        )
        return EmsSettings.from_dict(data)

    async def set_ems_mode(self, auto: bool) -> None:
        """Switch the EMS between auto (``True``) and manual override (``False``)."""
        await self._client._request(
            "POST",
            self._systems_url("v1", "ems", "actions", "set-manual-override"),
            json={"manualSettings": {}, "overrideAutoSettings": not auto},
            expected_status=201,
            error_label="Failed to set EMS mode",
        )

    # ------------------------------------------------------------------
    # Prices
    # ------------------------------------------------------------------

    async def get_prices(
        self,
        start: datetime.datetime,
        end: datetime.datetime,
        resolution: str = "1h",
    ) -> MarketPrices:
        """Fetch market electricity prices for ``[start, end]`` (``"1h"`` or ``"15m"``).

        The endpoint rejects timestamps that don't sit on the
        resolution boundary (HTTP 422 ``Validation failed``). This
        method snaps ``start`` down and ``end`` up to the nearest
        boundary so callers can pass natural ranges (e.g. today
        00:00 – today 23:59:59) without hitting that constraint.
        The snapped range always covers the requested window.

        Uses API v5, which adds the §14a EnWG Modul-3 Netzentgelt
        fields on each timeseries slot. The two fields stay empty on
        :class:`~onekommafive.models.MarketPrices` when the site does
        not use Modul 3.
        """
        start, end = _align_price_range(start, end, resolution)
        data = await self._client._request(
            "GET",
            self._systems_url("v5", "charts", "market-prices"),
            params={
                "from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "to": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "resolution": resolution,
            },
            error_label="Failed to get prices",
        )
        return MarketPrices.from_dict(data)

    # ------------------------------------------------------------------
    # Weather
    # ------------------------------------------------------------------

    async def get_weather(self) -> WeatherData:
        """Fetch the weather forecast: today + tomorrow summaries, plus 48 h of 3 h slots."""
        data = await self._client._request(
            "GET",
            self._systems_url("v1", "weather"),
            error_label="Failed to get weather",
        )
        return WeatherData.from_dict(data)

    # ------------------------------------------------------------------
    # Prices — customizations, comparison, guarantee
    # ------------------------------------------------------------------

    async def get_price_customizations(self) -> PriceCustomizations:
        """Fetch user-configured energy prices (grid, comparison, monthly base)."""
        data = await self._client._request(
            "GET",
            self._systems_url("v2", "price-customizations"),
            error_label="Failed to get price customizations",
        )
        return PriceCustomizations.from_dict(data)

    async def get_comparison_price(self) -> ComparisonPrice:
        """Fetch the site's grid-supplier comparison price (EUR/kWh)."""
        data = await self._client._request(
            "GET",
            self._client.heartbeat_url("v2", "comparison-price"),
            params={"siteId": self.id()},
            error_label="Failed to get comparison price",
        )
        return ComparisonPrice.from_dict(data)

    async def get_price_guarantee(self, customer_id: str) -> PriceGuarantee:
        """Fetch the contractual electricity-price guarantee for this customer.

        ``customer_id`` is available via :meth:`get_details`
        (``SystemDetails.customer_id``). BFF and direct routes use different
        key names; :meth:`PriceGuarantee.from_dict` reads both.
        """
        if self._client.gateway == "bff":
            url = self._client.bff_url("v1", "energy-markets", "sites", self.id(), "price-guarantee")
            params = {"customerId": customer_id}
        else:
            url = self._client.identity_url("v1", "customers", customer_id, "price-guarantee")
            params = {"systemId": self.id()}
        data = await self._client._request(
            "GET", url, params=params, error_label="Failed to get price guarantee"
        )
        return PriceGuarantee.from_dict(data)

    # ------------------------------------------------------------------
    # Wallboxes (physical charging hardware) and smart meter
    # ------------------------------------------------------------------

    async def get_wallboxes(self) -> list[Wallbox]:
        """Fetch physical wallbox hardware for this site.

        ``GET /api/v1/sites/{id}/assets/ev-chargers``. Complements
        :meth:`get_ev_chargers` which returns the vehicle-side profiles.
        """
        data = await self._client._request(
            "GET",
            self._sites_url("v1", "assets", "ev-chargers"),
            error_label="Failed to get wallboxes",
        )
        return [Wallbox.from_dict(w) for w in data or []]

    async def get_smart_meter(self) -> SmartMeter:
        """Fetch smart-meter registration details for this site (EIC, DSO code, concession fee)."""
        data = await self._client._request(
            "GET",
            self._sites_url("v1", "smart-meter"),
            error_label="Failed to get smart meter",
        )
        return SmartMeter.from_dict(data)

    # ------------------------------------------------------------------
    # Analytics — CO2, trading, and AI-summary
    # ------------------------------------------------------------------

    async def get_impact_overview(self) -> ImpactOverview:
        """Fetch lifetime CO2-savings figures for this site.

        Ignores any query params; the response is always lifetime totals.
        """
        data = await self._client._request(
            "GET",
            self._systems_url("v2", "impact-overview"),
            error_label="Failed to get impact overview",
        )
        return ImpactOverview.from_dict(data)

    async def get_energy_trader(self) -> EnergyTrader:
        """Fetch lifetime energy-trading statistics for this site.

        Uses the account-wide endpoint ``/api/v2/energy-trader`` with the
        site ID passed as a ``siteId`` query parameter (not a path segment).
        """
        data = await self._client._request(
            "GET",
            self._client.heartbeat_url("v2", "energy-trader"),
            params={"siteId": self.id()},
            error_label="Failed to get energy trader",
        )
        return EnergyTrader.from_dict(data)

    async def get_heartbeat_prices(self) -> HeartbeatPrices:
        """Fetch the site's financial breakdown across five aggregation windows.

        ``GET /api/v3/heartbeat-prices?siteId={id}`` — for each of
        ``day`` / ``week`` / ``month`` / ``halfYear`` / ``year`` returns
        PV production, grid feed-in, grid consumption, site totals, and
        the effective per-kWh Heartbeat price.

        See :class:`~onekommafive.HeartbeatPriceWindow` for the VAT
        convention (**most likely gross**, matching the German consumer
        UI) and the three distinct price semantics (PV valuation,
        feed-in tariff, grid consumption price, effective Heartbeat
        price, comparison tariff).
        """
        data = await self._client._request(
            "GET",
            self._client.heartbeat_url("v3", "heartbeat-prices"),
            params={"siteId": self.id()},
            error_label="Failed to get heartbeat prices",
        )
        return HeartbeatPrices.from_dict(data)

    async def get_monthly_trading_savings(self) -> MonthlyTradingSavings:
        """Fetch the average monthly savings from Energy Trader activity.

        Uses ``/api/v1/energy-trader-savings/{site_id}/month`` with the
        site (not customer) ID as the path segment — verified live.
        """
        data = await self._client._request(
            "GET",
            self._client.heartbeat_url("v1", "energy-trader-savings", self.id(), "month"),
            error_label="Failed to get monthly trading savings",
        )
        return MonthlyTradingSavings.from_dict(data)

    async def get_heartbeat_ai_summary(
        self, resolution: str = "1M"
    ) -> HeartbeatAiSummary:
        """Fetch aggregated Heartbeat-AI metrics for a resolution window.

        ``resolution`` must be one of ``"1W"``, ``"1M"``, or ``"1Y"``.
        ``"1W"`` and ``"1Y"`` return only CO2/production figures; the
        self-sufficiency and earnings fields are ``None`` in those cases.
        """
        data = await self._client._request(
            "GET",
            self._client.heartbeat_url("v2", "heartbeat-ai", "summary"),
            params={"siteId": self.id(), "resolution": resolution},
            error_label="Failed to get Heartbeat AI summary",
        )
        return HeartbeatAiSummary.from_dict(resolution, data)

    # ------------------------------------------------------------------
    # AI optimisations
    # ------------------------------------------------------------------

    async def _fetch_optimizations(
        self,
        start: datetime.datetime,
        end: datetime.datetime,
        view: str,
    ) -> OptimizationEvents:
        data = await self._client._request(
            "GET",
            self._client.heartbeat_url("v1", "heartbeat-ai", "optimizations"),
            params={
                "siteId": self.id(),
                "from": start.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "to": end.strftime("%Y-%m-%dT%H:%M:%S.999Z"),
                "view": view,
            },
            error_label="Failed to get optimizations",
        )
        return OptimizationEvents.from_dict(data)

    async def get_optimizations(
        self,
        start: datetime.datetime,
        end: datetime.datetime,
    ) -> OptimizationEvents:
        """Fetch past AI optimisation decisions for ``[start, end]`` (inclusive).

        Sends ``view=historic`` — the endpoint requires the parameter and
        returns an empty ``events`` list without it. For the currently
        running optimisation slot use :meth:`get_live_optimizations`.
        """
        return await self._fetch_optimizations(start, end, view="historic")

    async def get_live_optimizations(self) -> OptimizationEvents:
        """Fetch the AI optimisation slot the system is running right now.

        The SPA polls this with a fixed 15-minute window ending on the
        current instant; the wrapper mirrors that shape. Use
        :meth:`get_optimizations` for arbitrary past ranges.
        """
        now = datetime.datetime.now(datetime.UTC)
        start = now - datetime.timedelta(minutes=15)
        return await self._fetch_optimizations(start, now, view="live")

    async def get_self_sufficiency_events(
        self,
        start: datetime.datetime,
        end: datetime.datetime,
    ) -> SelfSufficiencyEvents:
        """Fetch AI self-sufficiency events for ``[start, end]`` (inclusive).

        Same payload shape as :meth:`get_optimizations` but a different
        endpoint that surfaces a **different subset** of AI activity
        (typically the granular battery-discharge trace).
        """
        data = await self._client._request(
            "GET",
            self._client.heartbeat_url("v1", "heartbeat-ai", "self-sufficiency"),
            params={
                "siteId": self.id(),
                "from": start.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "to": end.strftime("%Y-%m-%dT%H:%M:%S.999Z"),
            },
            error_label="Failed to get self-sufficiency events",
        )
        return SelfSufficiencyEvents.from_dict(data)

    # ------------------------------------------------------------------
    # Site details, customer, notifications
    # ------------------------------------------------------------------

    async def get_site_details(self) -> SiteDetails:
        """Fetch extended site metadata (``GET /api/v3/sites/{id}/details``).

        Superset of :meth:`info`/:meth:`get_details`: adds bidding zone,
        EMP connection block and — most useful — the current EMS runtime
        state (``ems_mode``, ``ems_state``, ``ems_state_reasons``).
        """
        data = await self._client._request(
            "GET",
            self._sites_url("v3", "details"),
            error_label="Failed to get site details",
        )
        return SiteDetails.from_dict(data)

    async def get_customer(self, customer_id: str) -> Customer:
        """Fetch the full customer record (``GET /api/v3/customers/{id}``, IDENTITY host).

        Superset of the embedded :class:`~onekommafive.SystemCustomer`
        (which only exposes id/name/email). ``customer_id`` is available
        via :meth:`get_details`.
        """
        data = await self._client._request(
            "GET",
            self._client.identity_url("v3", "customers", customer_id),
            error_label="Failed to get customer",
        )
        return Customer.from_dict(data)

    async def get_subscription_eligibility(self) -> SubscriptionEligibilityList:
        """Fetch add-on subscription eligibility for the site.

        ``GET /api/v2/sites/{id}/subscription-eligibility``. Returns one
        entry per 1KOMMA5°Care add-on (``PV_SERVICE``,
        ``MAINTENANCE_HEAT_PUMP``, ``HEARTBEAT_AI``, …) with the
        ``eligible`` flag, a human-readable ``reason`` when
        ineligibility is CRM-gated, and (v2+) a ``plan`` selector that
        distinguishes variants within a product type.

        Not the same as :meth:`get_subscriptions`, which lists
        already-active contracts.
        """
        data = await self._client._request(
            "GET",
            self._sites_url("v2", "subscription-eligibility"),
            error_label="Failed to get subscription eligibility",
        )
        return SubscriptionEligibilityList.from_dict(data)

    async def get_subscriptions(self, customer_id: str) -> SubscriptionsList:
        """Fetch all customer subscriptions / contracts.

        ``GET /api/v4/customers/{cid}/subscriptions`` (IDENTITY host).
        Returns all active contracts for a customer — electricity
        (``DYNAMIC_PULSE``), smart-meter (``SMART_METER``), platform
        (``HEARTBEAT``), trading (``ENERGY_TRADER``) — with universal
        contract metadata mapped and PII-heavy fields (IBAN, addresses,
        CRM IDs, ``metadata.payload``, ``statusHistory``) retained only
        in :attr:`~onekommafive.Subscription.raw`.

        See :class:`~onekommafive.Subscription` for the mapped subset
        and PII handling. ``electricityContractNumber`` and
        ``marketLocationId`` disappeared with the v4 migration and
        always return ``None``.

        ``customer_id`` is available via :meth:`get_details` — same
        pattern as :meth:`get_customer`.
        """
        data = await self._client._request(
            "GET",
            self._client.identity_url("v4", "customers", customer_id, "subscriptions"),
            error_label="Failed to get subscriptions",
        )
        return SubscriptionsList.from_dict(data)

    async def get_notifications(self) -> NotificationsList:
        """Fetch recent push/in-app notifications for the authenticated user.

        ``GET /api/v1/users/{uid}/notifications/latest?systemId={id}``.
        The user id is looked up lazily via :meth:`~onekommafive.Client.get_user`.
        """
        user = await self._client.get_user()
        data = await self._client._request(
            "GET",
            self._client.heartbeat_url("v1", "users", user.id, "notifications", "latest"),
            params={"systemId": self.id()},
            error_label="Failed to get notifications",
        )
        return NotificationsList.from_dict(data)

    async def get_notification_settings(self) -> NotificationSettings:
        """Fetch the user's notification preferences for this system.

        ``GET /api/v1/systems/{id}/users/{uid}/notifications/settings``.
        The user id is looked up lazily via :meth:`~onekommafive.Client.get_user`.
        """
        user = await self._client.get_user()
        data = await self._client._request(
            "GET",
            self._systems_url("v1", "users", user.id, "notifications", "settings"),
            error_label="Failed to get notification settings",
        )
        return NotificationSettings.from_dict(data)

    def __repr__(self) -> str:
        return f"System(id={self.id()!r})"
