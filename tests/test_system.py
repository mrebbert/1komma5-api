"""Tests for :mod:`onekommafive.system` – per-system API calls."""

from __future__ import annotations

import datetime
import re

import pytest
from aioresponses import aioresponses
from yarl import URL as _URL

from onekommafive.errors import RequestError
from onekommafive.ev_charger import EVCharger
from onekommafive.models import (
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
    HeartbeatPriceWindow,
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
from onekommafive.system import System
from tests.fixtures import (
    FAKE_EV_ID,
    FAKE_SYSTEM_ID,
    FAKE_USER_ID,
    make_active_charging_session_data,
    make_active_features_data,
    make_active_features_data_direct,
    make_client,
    make_comparison_price_data,
    make_customer_data,
    make_device_gateways_data,
    make_displayed_ev_charging_modes_data,
    make_ems_settings_data,
    make_energy_data,
    make_energy_savings_data,
    make_energy_trader_data,
    make_ev_data,
    make_heartbeat_ai_summary_data,
    make_heartbeat_prices_data,
    make_impact_overview_data,
    make_live_overview_data,
    make_monthly_trading_savings_data,
    make_notification_settings_data,
    make_notifications_data,
    make_optimizations_data,
    make_price_customizations_data,
    make_price_data,
    make_price_guarantee_data,
    make_price_guarantee_data_bff,
    make_self_sufficiency_events_data,
    make_site_details_data,
    make_smart_meter_data,
    make_smartcar_ev_data,
    make_status_and_assets_data,
    make_subscription_eligibility_data,
    make_subscriptions_data,
    make_system_data,
    make_system_details_data,
    make_system_info_data,
    make_user_data,
    make_wallboxes_data,
    make_weather_data,
)

_BASE = "https://heartbeat.1komma5grad.com"
_IDENTITY_BASE = "https://customer-identity.1komma5grad.com"
_BFF_BASE = "https://heartbeat-bff.1komma5grad.com"
_SYSTEM_BASE = f"{_BASE}/api/v1/systems/{FAKE_SYSTEM_ID}"
_SYSTEM_BASE_V2 = f"{_BASE}/api/v2/systems/{FAKE_SYSTEM_ID}"
_SYSTEM_BASE_V3 = f"{_BASE}/api/v3/systems/{FAKE_SYSTEM_ID}"
_SYSTEM_BASE_V5 = f"{_BASE}/api/v5/systems/{FAKE_SYSTEM_ID}"
_SITE_BASE_V1 = f"{_BASE}/api/v1/sites/{FAKE_SYSTEM_ID}"
_SITE_BASE_V2 = f"{_BASE}/api/v2/sites/{FAKE_SYSTEM_ID}"
_SITE_BASE_V3 = f"{_BASE}/api/v3/sites/{FAKE_SYSTEM_ID}"
_OPTIMIZATIONS_URL = f"{_BASE}/api/v1/heartbeat-ai/optimizations"
_SELF_SUFFICIENCY_URL = f"{_BASE}/api/v1/heartbeat-ai/self-sufficiency"
_USERS_ME_URL = f"{_IDENTITY_BASE}/api/v1/users/me"


def _make_system() -> System:
    return System(make_client(), make_system_data(FAKE_SYSTEM_ID))


def _recorded_url(m: aioresponses, index: int = -1) -> str:
    """Return the URL string of the *index*-th recorded request across all entries.

    Aioresponses stores requests keyed by (METHOD, URL). Multiple calls to the
    same URL accumulate under that key. This helper flattens the record list
    and returns the URL of the *index*-th call (0-based; -1 = last).
    """
    all_urls: list[str] = []
    for (_method, url), calls in m.requests.items():
        all_urls.extend([str(url)] * len(calls))
    return all_urls[index] if all_urls else ""


def _recorded_body(m: aioresponses, method: str, url: str, index: int = -1) -> dict:
    """Return the JSON body of the *index*-th recorded request to (method, url)."""
    calls = m.requests[(method.upper(), _URL(url))]
    return calls[index].kwargs.get("json") or {}


def _u(url: str) -> re.Pattern[str]:
    """Return a regex that matches *url* with an optional query string appended."""
    return re.compile(re.escape(url) + r"(\?.*)?$")


def _last_body(m: aioresponses) -> dict:
    """Return the JSON body of the most recent recorded request."""
    for (_method, _url), calls in reversed(list(m.requests.items())):
        if calls and calls[-1].kwargs.get("json") is not None:
            return calls[-1].kwargs["json"]
    return {}


# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------


class TestSystemIdentity:
    def test_id_returns_correct_value(self) -> None:
        system = _make_system()
        assert system.id() == FAKE_SYSTEM_ID

    def test_repr_contains_id(self) -> None:
        system = _make_system()
        assert FAKE_SYSTEM_ID in repr(system)

    async def test_info_returns_system_info_instance(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_BASE}/api/v4/systems/{FAKE_SYSTEM_ID}"),
                payload=make_system_data(FAKE_SYSTEM_ID),
                status=200,
            )
            info = await _make_system().info()
            assert isinstance(info, SystemInfo)
            assert info.id == FAKE_SYSTEM_ID
            assert info.name == "My Home System"
            assert info.status == "ACTIVE"
            assert info.address_city == "Hamburg"
            assert info.energy_trader_active is True
            assert info.electricity_contract_active is True


# ---------------------------------------------------------------------------
# System details (v1)
# ---------------------------------------------------------------------------


class TestGetSystemDetails:
    """Tests for System.get_details."""

    async def test_returns_system_details_instance(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE}/details"),
                payload=make_system_details_data(FAKE_SYSTEM_ID),
                status=200,
            )
            details = await _make_system().get_details()
            assert isinstance(details, SystemDetails)
            assert details.id == FAKE_SYSTEM_ID
            assert details.name == "My Home System"
            assert details.status == "ACTIVE"
            assert details.emp_type == "GRIDX"
            assert details.address_city == "Hamburg"
            assert details.address_country == "DE"
            assert details.technical_contact_name == "Example Installer"
            assert details.customer is not None
            assert details.customer.email == "user@example.com"
            assert details.customer.first_name == "John"
            assert details.energy_trader_active is True
            assert details.electricity_contract_active is True
            assert details.external_partner_id is None
            assert details.has_third_party_smart_meter is None  # API returned null
            assert details.earliest_measurement == "2025-01-24"
            assert len(details.device_gateways) == 1
            gw = details.device_gateways[0]
            assert gw.id == "gw-0001-0000-0000-0000-000000000001"
            assert gw.serial_number == "I000-000-000-000-000-X-X"
            assert gw.installation_date == "2025-01-24"

    async def test_handles_minimal_response(self) -> None:
        with aioresponses() as m:
            """Systems with most optional fields missing should still parse."""
            m.get(
                _u(f"{_SYSTEM_BASE}/details"),
                payload={"id": FAKE_SYSTEM_ID},
                status=200,
            )
            details = await _make_system().get_details()
            assert details.id == FAKE_SYSTEM_ID
            assert details.name is None
            assert details.customer is None
            assert details.device_gateways == []
            assert details.energy_trader_active is None
            assert details.electricity_contract_active is None
            assert details.external_partner_id is None
            assert details.has_third_party_smart_meter is None
            assert details.dynamic_pulse_compatible is False

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE}/details"),
                payload={"error": "error"},
                status=500,
            )
            with pytest.raises(RequestError, match="Failed to get system details"):
                await _make_system().get_details()


# ---------------------------------------------------------------------------
# Live overview
# ---------------------------------------------------------------------------


class TestGetLiveOverview:
    """Tests for System.get_live_overview."""

    async def test_returns_live_overview_instance(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V3}/live-overview"),
                payload=make_live_overview_data(),
                status=200,
            )
            overview = await _make_system().get_live_overview()

            assert isinstance(overview, LiveOverview)
            assert overview.pv_power == 2500.0
            assert overview.battery_power == -500.0
            assert overview.battery_soc == 72.5
            assert overview.grid_power == 0.0
            assert overview.consumption_power == 3000.0

    async def test_handles_missing_optional_fields(self) -> None:
        with aioresponses() as m:
            """Systems without batteries should still return a valid LiveOverview."""
            m.get(
                _u(f"{_SYSTEM_BASE_V3}/live-overview"),
                payload={
                    "liveHeroView": {"production": {"value": 1000.0, "unit": "W"}}
                },
                status=200,
            )
            overview = await _make_system().get_live_overview()

            assert overview.pv_power == 1000.0
            assert overview.battery_power is None
            assert overview.battery_soc is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V3}/live-overview"),
                payload={"error": "unavailable"},
                status=503,
            )
            with pytest.raises(RequestError, match="Failed to get live overview"):
                await _make_system().get_live_overview()


# ---------------------------------------------------------------------------
# Displayed EV charging modes
# ---------------------------------------------------------------------------

_SITES_BASE = f"{_BASE}/api/v1/sites/{FAKE_SYSTEM_ID}"


class TestGetDisplayedEvChargingModes:
    """Tests for System.get_displayed_ev_charging_modes."""

    async def test_returns_enabled_charging_modes(self) -> None:
        with aioresponses() as m:
            from onekommafive.models import ChargingMode

            m.get(
                _u(f"{_SITES_BASE}/assets/evs/displayed-ev-charging-modes"),
                payload=make_displayed_ev_charging_modes_data(),
                status=200,
            )
            modes = await _make_system().get_displayed_ev_charging_modes()

            assert ChargingMode.SMART_CHARGE in modes
            assert ChargingMode.SOLAR_CHARGE in modes
            assert ChargingMode.QUICK_CHARGE not in modes  # disabled=True in fixture

    async def test_returns_modes_the_enum_does_not_list(self) -> None:
        from onekommafive.models import ChargingMode

        payload = {
            "displayedEvChargingModes": [
                {"type": "PROGRAM_CHARGE", "disabled": False},
                {"type": "SOLAR_CHARGE", "disabled": False},
                {"type": "FUTURE_CHARGE", "disabled": False},
                {"type": "QUICK_CHARGE", "disabled": True},
            ],
            "emsMode": "SELF_CONSUMPTION",
        }
        with aioresponses() as m:
            m.get(
                _u(f"{_SITES_BASE}/assets/evs/displayed-ev-charging-modes"),
                payload=payload,
                status=200,
            )
            modes = await _make_system().get_displayed_ev_charging_modes()

        assert [mode.value for mode in modes] == [
            "PROGRAM_CHARGE",
            "SOLAR_CHARGE",
            "FUTURE_CHARGE",
        ]
        assert modes[0] is ChargingMode.PROGRAM_CHARGE

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SITES_BASE}/assets/evs/displayed-ev-charging-modes"),
                payload={"error": "error"},
                status=500,
            )
            with pytest.raises(
                RequestError, match="Failed to get displayed EV charging modes"
            ):
                await _make_system().get_displayed_ev_charging_modes()


# ---------------------------------------------------------------------------
# EV chargers
# ---------------------------------------------------------------------------


class TestGetEvChargers:
    """Tests for System.get_ev_chargers."""

    async def test_returns_list_of_ev_charger_instances(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SITE_BASE_V2}/assets/evs"),
                payload=[make_ev_data()],
                status=200,
            )
            chargers = await _make_system().get_ev_chargers()

            assert len(chargers) == 1
            assert isinstance(chargers[0], EVCharger)

    async def test_returns_empty_list_when_no_ev_chargers(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SITE_BASE_V2}/assets/evs"),
                payload=[],
                status=200,
            )
            assert await _make_system().get_ev_chargers() == []

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SITE_BASE_V2}/assets/evs"),
                payload={"error": "error"},
                status=500,
            )
            with pytest.raises(RequestError, match="Failed to get EV chargers"):
                await _make_system().get_ev_chargers()


class TestGetEvChargerById:
    """Tests for System.get_ev_charger_by_id."""

    async def test_returns_single_ev_charger_with_dynamic_fields(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SITE_BASE_V2}/assets/evs/{FAKE_EV_ID}"),
                payload=make_smartcar_ev_data(),
                status=200,
            )
            charger = await _make_system().get_ev_charger_by_id(FAKE_EV_ID)
            assert isinstance(charger, EVCharger)
            # Dynamic fields only the single-vehicle endpoint carries
            assert charger.latest_soc() == pytest.approx(70.0)
            assert charger.ev_charging_sessions_supported() is True
            assert charger.gateway_id() is not None
            assert charger.gateway_id().startswith("SMARTCAR:")

    async def test_raises_on_404(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SITE_BASE_V2}/assets/evs/unknown-ev"),
                payload={"error": "not found"},
                status=404,
            )
            with pytest.raises(RequestError, match="Failed to get EV charger"):
                await _make_system().get_ev_charger_by_id("unknown-ev")


# ---------------------------------------------------------------------------
# Active EV charging sessions (site-scoped)
# ---------------------------------------------------------------------------


class TestGetActiveEvChargingSessions:
    """Tests for System.get_active_ev_charging_sessions."""

    _URL = f"{_SITE_BASE_V1}/ev-charging-sessions/active"

    async def test_returns_parsed_active_sessions(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_active_charging_session_data(), status=200)
            sessions = await _make_system().get_active_ev_charging_sessions()
            assert len(sessions) == 1
            session = sessions[0]
            assert isinstance(session, ActiveChargingSession)
            assert session.current_soc == pytest.approx(70.0)
            assert session.current_soc_source == "MEASURED"
            assert session.power_w == pytest.approx(11000.0)
            assert session.charging_mode is ChargingMode.QUICK_CHARGE
            assert session.plug_state == "PLUGGED_IN"
            assert session.estimated_target_soc == pytest.approx(100.0)

    async def test_returns_empty_list_when_no_sessions(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={"sessions": []}, status=200)
            assert await _make_system().get_active_ev_charging_sessions() == []

    async def test_handles_missing_sessions_key(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=200)
            assert await _make_system().get_active_ev_charging_sessions() == []

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={"error": "boom"}, status=500)
            with pytest.raises(
                RequestError, match="Failed to get active EV charging sessions"
            ):
                await _make_system().get_active_ev_charging_sessions()


# ---------------------------------------------------------------------------
# EMS settings
# ---------------------------------------------------------------------------


class TestGetEmsSettings:
    """Tests for System.get_ems_settings."""

    async def test_returns_ems_settings_in_auto_mode(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE}/ems/actions/get-settings"),
                payload=make_ems_settings_data(override=False),
                status=200,
            )
            settings = await _make_system().get_ems_settings()

            assert isinstance(settings, EmsSettings)
            assert settings.auto_mode is True

    async def test_returns_ems_settings_in_manual_mode(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE}/ems/actions/get-settings"),
                payload=make_ems_settings_data(override=True),
                status=200,
            )
            settings = await _make_system().get_ems_settings()
            assert settings.auto_mode is False

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE}/ems/actions/get-settings"),
                payload={"error": "error"},
                status=500,
            )
            with pytest.raises(RequestError, match="Failed to get EMS settings"):
                await _make_system().get_ems_settings()


# ---------------------------------------------------------------------------
# Set EMS mode
# ---------------------------------------------------------------------------


class TestSetEmsMode:
    """Tests for System.set_ems_mode."""

    async def test_sets_auto_mode(self) -> None:
        with aioresponses() as m:
            m.post(
                _u(f"{_SYSTEM_BASE}/ems/actions/set-manual-override"),
                payload={},
                status=201,
            )
            await _make_system().set_ems_mode(auto=True)  # must not raise

            payload = _last_body(m)
            assert payload["overrideAutoSettings"] is False

    async def test_sets_manual_override(self) -> None:
        with aioresponses() as m:
            m.post(
                _u(f"{_SYSTEM_BASE}/ems/actions/set-manual-override"),
                payload={},
                status=201,
            )
            await _make_system().set_ems_mode(auto=False)

            payload = _last_body(m)
            assert payload["overrideAutoSettings"] is True

    async def test_raises_on_unexpected_status(self) -> None:
        with aioresponses() as m:
            m.post(
                _u(f"{_SYSTEM_BASE}/ems/actions/set-manual-override"),
                payload={},
                status=200,  # API expects 201
            )
            with pytest.raises(RequestError, match="Failed to set EMS mode"):
                await _make_system().set_ems_mode(auto=True)


# ---------------------------------------------------------------------------
# Market prices
# ---------------------------------------------------------------------------


class TestGetPrices:
    """Tests for System.get_prices."""

    async def test_unknown_resolution_passes_timestamps_unchanged(self) -> None:
        """Unknown resolutions skip snapping so the API surfaces its own 422."""
        from onekommafive.system import _align_price_range

        start = datetime.datetime(2024, 6, 1, 12, 34, 56)
        end = datetime.datetime(2024, 6, 1, 13, 45, 6)
        assert _align_price_range(start, end, "5m") == (start, end)

    async def test_returns_market_prices_instance(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V5}/charts/market-prices"),
                payload=make_price_data(),
                status=200,
            )
            result = await _make_system().get_prices(
                datetime.datetime(2024, 6, 1),
                datetime.datetime(2024, 6, 2),
            )

            assert isinstance(result, MarketPrices)
            assert result.average_price == pytest.approx(0.085)
            assert result.highest_price == pytest.approx(0.13)
            assert result.lowest_price == pytest.approx(0.015)
            assert result.grid_costs_total == pytest.approx(0.1637)
            assert result.vat == pytest.approx(0.19)
            assert result.uses_fallback_grid_costs is False

    async def test_prices_dict_keyed_by_timestamp(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V5}/charts/market-prices"),
                payload=make_price_data(),
                status=200,
            )
            result = await _make_system().get_prices(
                datetime.datetime(2024, 6, 1),
                datetime.datetime(2024, 6, 2),
            )

            assert result.prices["2024-06-01T00:00Z"] == pytest.approx(0.08)
            assert result.prices["2024-06-01T01:00Z"] == pytest.approx(0.09)
            assert result.prices_with_grid_costs["2024-06-01T00:00Z"] == pytest.approx(
                0.244
            )

    async def test_uses_zoned_datetime_format_and_default_resolution(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V5}/charts/market-prices"),
                payload=make_price_data(),
                status=200,
            )
            await _make_system().get_prices(
                start=datetime.datetime(2024, 6, 1),
                end=datetime.datetime(2024, 6, 3),
            )

            qs = _recorded_url(m, 0)
            assert "from=2024-06-01T" in qs
            assert "to=2024-06-03T" in qs
            assert "resolution=1h" in qs

    async def test_passes_resolution_when_specified(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V5}/charts/market-prices"),
                payload=make_price_data(),
                status=200,
            )
            await _make_system().get_prices(
                start=datetime.datetime(2024, 6, 1),
                end=datetime.datetime(2024, 6, 2),
                resolution="15m",
            )

            qs = _recorded_url(m, 0)
            assert "resolution=15m" in qs

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V5}/charts/market-prices"),
                payload={"error": "error"},
                status=500,
            )
            with pytest.raises(RequestError, match="Failed to get prices"):
                await _make_system().get_prices(
                    datetime.datetime(2024, 6, 1),
                    datetime.datetime(2024, 6, 2),
                )

    async def test_snaps_unaligned_end_up_to_next_1h_boundary(self) -> None:
        with aioresponses() as m:
            """v4 rejects non-hour-aligned timestamps with HTTP 422 — the SDK
            snaps to the resolution grid so callers don't have to."""
            m.get(
                _u(f"{_SYSTEM_BASE_V5}/charts/market-prices"),
                payload=make_price_data(),
                status=200,
            )
            await _make_system().get_prices(
                start=datetime.datetime(2024, 6, 1, 0, 0, 0),
                end=datetime.datetime(2024, 6, 1, 23, 59, 59),
            )
            qs = _recorded_url(m, 0)
            assert "from=2024-06-01T00:00:00Z" in qs
            assert "to=2024-06-02T00:00:00Z" in qs

    async def test_snaps_unaligned_start_down_and_end_up(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V5}/charts/market-prices"),
                payload=make_price_data(),
                status=200,
            )
            await _make_system().get_prices(
                start=datetime.datetime(2024, 6, 1, 0, 7, 0),
                end=datetime.datetime(2024, 6, 1, 23, 42, 0),
            )
            qs = _recorded_url(m, 0)
            assert "from=2024-06-01T00:00:00Z" in qs
            assert "to=2024-06-02T00:00:00Z" in qs

    async def test_snaps_15m_resolution_to_quarter_hour(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V5}/charts/market-prices"),
                payload=make_price_data(),
                status=200,
            )
            await _make_system().get_prices(
                start=datetime.datetime(2024, 6, 1, 0, 8, 17),
                end=datetime.datetime(2024, 6, 1, 0, 22, 0),
                resolution="15m",
            )
            qs = _recorded_url(m, 0)
            assert "from=2024-06-01T00:00:00Z" in qs
            assert "to=2024-06-01T00:30:00Z" in qs
            assert "resolution=15m" in qs

    async def test_already_aligned_timestamps_pass_through_unchanged(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V5}/charts/market-prices"),
                payload=make_price_data(),
                status=200,
            )
            await _make_system().get_prices(
                start=datetime.datetime(2024, 6, 1, 0, 0, 0),
                end=datetime.datetime(2024, 6, 2, 0, 0, 0),
            )
            qs = _recorded_url(m, 0)
            assert "from=2024-06-01T00:00:00Z" in qs
            assert "to=2024-06-02T00:00:00Z" in qs


# ---------------------------------------------------------------------------
# Energy today
# ---------------------------------------------------------------------------


class TestGetEnergyToday:
    async def test_returns_energy_data_instance(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V2}/energy-today"),
                payload=make_energy_data(),
                status=200,
            )
            result = await _make_system().get_energy_today()
            assert isinstance(result, EnergyData)

    async def test_scalar_totals_parsed(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V2}/energy-today"),
                payload=make_energy_data(),
                status=200,
            )
            result = await _make_system().get_energy_today()
            assert result.energy_produced_kwh == pytest.approx(30.76)
            assert result.self_sufficiency == pytest.approx(0.61)
            assert result.grid_supply_kwh == pytest.approx(10.33)
            assert result.grid_feed_in_kwh == pytest.approx(6.76)
            assert result.battery_charge_kwh == pytest.approx(22.42)
            assert result.battery_discharge_kwh == pytest.approx(14.58)
            assert result.consumption_total_kwh == pytest.approx(26.50)
            assert result.savings_eur == pytest.approx(6.48)
            assert result.updated_at == "2026-03-08T14:00:00Z"

    async def test_consumers_and_consumers_total_parsed(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V2}/energy-today"),
                payload=make_energy_data(),
                status=200,
            )
            result = await _make_system().get_energy_today()
            # direct from PV
            assert result.consumption_household_kwh == pytest.approx(2.5)
            assert result.consumption_heat_pump_kwh == pytest.approx(8.0)
            assert result.consumption_ac_kwh is None
            # total (from all sources)
            assert result.consumption_household_total_kwh == pytest.approx(13.5)
            assert result.consumption_ev_total_kwh == pytest.approx(5.0)
            assert result.consumption_heat_pump_total_kwh == pytest.approx(12.0)
            assert result.consumption_ac_total_kwh is None

    async def test_timeseries_nested_under_data_key(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V2}/energy-today"),
                payload=make_energy_data(),
                status=200,
            )
            result = await _make_system().get_energy_today()
            assert len(result.timeseries) == 2
            slot = result.timeseries["2026-03-08T12:00Z"]
            assert slot.production == pytest.approx(5.008)
            assert slot.grid_supply == pytest.approx(0.334)
            assert slot.grid_feed_in == pytest.approx(0.053)
            assert slot.battery_soc == pytest.approx(0.536)
            assert slot.battery_charge == pytest.approx(4.688)
            assert slot.consumption_household == pytest.approx(0.267)
            assert slot.consumption_household_total == pytest.approx(0.602)
            assert slot.consumption_ac is None
            assert slot.consumption_ac_total is None

    async def test_default_resolution_is_1h(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V2}/energy-today"),
                payload=make_energy_data(),
                status=200,
            )
            await _make_system().get_energy_today()
            assert "resolution=1h" in _recorded_url(m, 0)

    async def test_passes_resolution_15m(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V2}/energy-today"),
                payload=make_energy_data(),
                status=200,
            )
            await _make_system().get_energy_today(resolution="15m")
            assert "resolution=15m" in _recorded_url(m, 0)

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(f"{_SYSTEM_BASE_V2}/energy-today"), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get energy today"):
                await _make_system().get_energy_today()


# ---------------------------------------------------------------------------
# Energy historical
# ---------------------------------------------------------------------------


class TestGetEnergyHistorical:
    async def test_returns_energy_data_instance(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V3}/energy-historical"),
                payload=make_energy_data(),
                status=200,
            )
            result = await _make_system().get_energy_historical(
                from_date=datetime.date(2026, 3, 8), to_date=datetime.date(2026, 3, 8)
            )
            assert isinstance(result, EnergyData)
            assert result.energy_produced_kwh == pytest.approx(30.76)

    async def test_passes_date_and_resolution_params(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V3}/energy-historical"),
                payload=make_energy_data(),
                status=200,
            )
            await _make_system().get_energy_historical(
                from_date=datetime.date(2026, 3, 1), to_date=datetime.date(2026, 3, 2)
            )
            url = _recorded_url(m, 0)
            assert "from=2026-03-01" in url
            assert "to=2026-03-02" in url
            assert "resolution=1h" in url

    async def test_passes_resolution_15m(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V3}/energy-historical"),
                payload=make_energy_data(),
                status=200,
            )
            await _make_system().get_energy_historical(
                from_date=datetime.date(2026, 3, 8),
                to_date=datetime.date(2026, 3, 8),
                resolution="15m",
            )
            assert "resolution=15m" in _recorded_url(m, 0)

    async def test_timeseries_parsed(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SYSTEM_BASE_V3}/energy-historical"),
                payload=make_energy_data(),
                status=200,
            )
            result = await _make_system().get_energy_historical(
                from_date=datetime.date(2026, 3, 8), to_date=datetime.date(2026, 3, 8)
            )
            assert len(result.timeseries) == 2

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(f"{_SYSTEM_BASE_V3}/energy-historical"), payload={}, status=500)
            with pytest.raises(
                RequestError, match="Failed to get historical energy data"
            ):
                await _make_system().get_energy_historical(
                    from_date=datetime.date(2026, 3, 8),
                    to_date=datetime.date(2026, 3, 8),
                )


# ---------------------------------------------------------------------------
# Status and assets (v2)
# ---------------------------------------------------------------------------


class TestGetStatusAndAssets:
    """Tests for System.get_status_and_assets."""

    async def test_returns_site_status_instance(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SITE_BASE_V3}/status-and-assets"),
                payload=make_status_and_assets_data(),
                status=200,
            )
            result = await _make_system().get_status_and_assets()
            assert isinstance(result, SiteStatus)
            assert result.status == "CONNECTED"
            assert len(result.assets) == 4

    async def test_flattens_connection_and_network(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SITE_BASE_V3}/status-and-assets"),
                payload=make_status_and_assets_data(),
                status=200,
            )
            result = await _make_system().get_status_and_assets()
            types = {a.type for a in result.assets}
            assert types == {"HYBRID", "HEAT_PUMP", "METER", "EV_CHARGER"}
            for asset in result.assets:
                assert asset.connection_status == "CONNECTED"
                assert asset.network_address is not None
                assert asset.emp_type == "GRIDX"

    async def test_extracts_optional_fields(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SITE_BASE_V3}/status-and-assets"),
                payload=make_status_and_assets_data(),
                status=200,
            )
            assets = {
                a.type: a for a in (await _make_system().get_status_and_assets()).assets
            }
            # EV charger has a name; others don't
            assert assets["EV_CHARGER"].name == "Wallbox"
            assert assets["HYBRID"].name is None
            # Heat pump has heat_pump_meter_type; others don't
            assert assets["HEAT_PUMP"].heat_pump_meter_type == "HOUSEHOLD"
            assert assets["METER"].heat_pump_meter_type is None
            # serial_number uses lowercase 'n' API field
            assert assets["EV_CHARGER"].serial_number == "00000"

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(f"{_SITE_BASE_V3}/status-and-assets"),
                payload={"error": "error"},
                status=500,
            )
            with pytest.raises(
                RequestError, match="Failed to get site status and assets"
            ):
                await _make_system().get_status_and_assets()


# ---------------------------------------------------------------------------
# System info (v1)
# ---------------------------------------------------------------------------


class TestGetSystemInfo:
    """Tests for System.get_system_info."""

    _URL = f"{_SITE_BASE_V1}/system-info"

    async def test_returns_system_info_populated(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL),
                payload=make_system_info_data(
                    availability="READY",
                    enwg14a_module_value="module-1",
                    enwg14a_module_valid_from="2025-09-19",
                ),
                status=200,
            )
            result = await _make_system().get_system_info()
            assert isinstance(result, SiteSystemInfo)
            assert result.availability == "READY"
            assert result.enwg14a_module is not None
            assert result.enwg14a_module.value == "module-1"
            assert result.enwg14a_module.valid_from_date == "2025-09-19"

    async def test_returns_none_module_when_not_enrolled(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL),
                payload=make_system_info_data(),
                status=200,
            )
            result = await _make_system().get_system_info()
            assert result.availability == "READY"
            assert result.enwg14a_module is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get site system info"):
                await _make_system().get_system_info()


# ---------------------------------------------------------------------------
# Device gateways (v2 standalone endpoint)
# ---------------------------------------------------------------------------


class TestGetDeviceGateways:
    """Tests for System.get_device_gateways."""

    _URL = f"{_BASE}/api/v2/device-gateways"

    async def test_returns_gateway_instances(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_device_gateways_data(), status=200)
            result = await _make_system().get_device_gateways()
            assert len(result) == 1
            assert isinstance(result[0], DeviceGateway)

    async def test_extracts_all_fields(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_device_gateways_data(), status=200)
            gw = (await _make_system().get_device_gateways())[0]
            assert gw.id == "gw-0000-0000-0000-000000000001"
            assert gw.type == "GRIDX"
            assert gw.serial_number == "I482-510-000-014-892-P-X"
            assert gw.system_id == FAKE_SYSTEM_ID
            assert gw.gridx_start_code == "C603BADF65D59E0E"
            assert gw.gridx_system_id == "gx-sys-0000-0000-0000-000000000001"
            assert gw.gridx_gateway_id == "gx-gw-0000-0000-0000-000000000001"
            assert gw.installer_id == "installer-0000-0000-0000-000000000001"
            assert gw.installer_name == "1KOMMA5° Example"
            assert gw.installation_date == "2025-01-24"
            assert gw.claimed_by_user_id == "user-0000-0000-0000-000000000001"
            assert gw.created_at == "2025-01-24T09:59:38.587Z"
            assert gw.updated_at == "2025-01-24T10:14:22.044Z"

    async def test_sends_system_id_query_param(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_device_gateways_data(), status=200)
            await _make_system().get_device_gateways()
            assert _recorded_url(m, 0) == f"{self._URL}?systemId={FAKE_SYSTEM_ID}"

    async def test_empty_data(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={"data": []}, status=200)
            assert await _make_system().get_device_gateways() == []

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={"error": "boom"}, status=500)
            with pytest.raises(RequestError, match="Failed to get device gateways"):
                await _make_system().get_device_gateways()


# ---------------------------------------------------------------------------
# Active features (customer-identity v1)
# ---------------------------------------------------------------------------


class TestGetActiveFeatures:
    """Tests for System.get_active_features."""

    _CUSTOMER_ID = "cust-0001"

    def _direct_url(self) -> str:
        return f"{_IDENTITY_BASE}/api/v2/customers/{self._CUSTOMER_ID}/sites/{FAKE_SYSTEM_ID}/active-features"

    def _bff_url(self) -> str:
        return f"{_BFF_BASE}/v1/active-features/sites/{FAKE_SYSTEM_ID}?customerId={self._CUSTOMER_ID}"

    async def test_returns_bare_list_from_direct_route(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._direct_url()), payload=make_active_features_data_direct(), status=200)
            features = await _make_system().get_active_features(self._CUSTOMER_ID)
            assert features == [
                "DYNAMIC_TARIFF",
                "TIME_OF_USE_OPTIMIZATION",
                "SMART_CHARGING",
            ]

    async def test_returns_wrapped_features_from_bff_route(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("ONEKOMMAFIVE_GATEWAY", "bff")
        with aioresponses() as m:
            m.get(_u(self._bff_url()), payload=make_active_features_data(), status=200)
            features = await _make_system().get_active_features(self._CUSTOMER_ID)
            assert features == [
                "DYNAMIC_TARIFF",
                "TIME_OF_USE_OPTIMIZATION",
                "SMART_CHARGING",
            ]

    async def test_returns_empty_list_when_no_features(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._direct_url()), payload=[], status=200)
            assert await _make_system().get_active_features(self._CUSTOMER_ID) == []

    async def test_handles_missing_features_key(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._direct_url()), payload={}, status=200)
            assert await _make_system().get_active_features(self._CUSTOMER_ID) == []

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._direct_url()), payload={"error": "error"}, status=500)
            with pytest.raises(RequestError, match="Failed to get active features"):
                await _make_system().get_active_features(self._CUSTOMER_ID)


# ---------------------------------------------------------------------------
# Energy savings (v1)
# ---------------------------------------------------------------------------


class TestGetEnergySavings:
    _URL = f"{_SYSTEM_BASE}/energy-savings"

    async def test_returns_savings_instance(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_energy_savings_data(), status=200)
            result = await _make_system().get_energy_savings()
            assert isinstance(result, HeartbeatSavings)
            assert result.savings_eur == pytest.approx(39.39)

    async def test_omits_query_params_when_dates_missing(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_energy_savings_data(), status=200)
            await _make_system().get_energy_savings()
            url = _recorded_url(m, 0)
            assert "from=" not in url
            assert "to=" not in url

    async def test_passes_date_params(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL),
                payload=make_energy_savings_data(value=175.42),
                status=200,
            )
            await _make_system().get_energy_savings(
                from_date=datetime.date(2026, 7, 1),
                to_date=datetime.date(2026, 7, 31),
            )
            url = _recorded_url(m, 0)
            assert "from=2026-07-01" in url
            assert "to=2026-07-31" in url

    async def test_missing_field_yields_none(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=200)
            assert (await _make_system().get_energy_savings()).savings_eur is None

    async def test_null_field_yields_none(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL), payload=make_energy_savings_data(value=None), status=200
            )
            assert (await _make_system().get_energy_savings()).savings_eur is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get energy savings"):
                await _make_system().get_energy_savings()


# ---------------------------------------------------------------------------
# Weather (v1)
# ---------------------------------------------------------------------------


class TestGetWeather:
    _URL = f"{_SYSTEM_BASE}/weather"

    async def test_returns_weather_data_instance(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_weather_data(), status=200)
            result = await _make_system().get_weather()
            assert isinstance(result, WeatherData)
            assert result.today.temperature_celsius == pytest.approx(22.5)
            assert result.today.weather_symbol_id == 2
            assert result.today.weather_description == "Heiter"
            assert len(result.forecasts) == 2
            assert result.forecasts[0].period_start == "2026-06-01T09:00:00Z"
            assert result.forecasts[1].wind_speed == pytest.approx(4.1)

    async def test_missing_symbol_id_yields_placeholder_description(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_weather_data(), status=200)
            result = await _make_system().get_weather()
            assert result.tomorrow.weather_symbol_id is None
            assert result.tomorrow.weather_description == "—"

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get weather"):
                await _make_system().get_weather()


# ---------------------------------------------------------------------------
# Price customizations (v2)
# ---------------------------------------------------------------------------


class TestGetPriceCustomizations:
    _URL = f"{_BASE}/api/v2/systems/{FAKE_SYSTEM_ID}/price-customizations"

    async def test_returns_all_prices(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_price_customizations_data(), status=200)
            result = await _make_system().get_price_customizations()
            assert isinstance(result, PriceCustomizations)
            assert result.grid_energy_price_eur_per_kwh == pytest.approx(0.3039)
            assert result.comparison_energy_price_eur_per_kwh == pytest.approx(0.274)
            assert result.monthly_base_price_eur == pytest.approx(13.9)

    async def test_handles_missing_fields(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=200)
            result = await _make_system().get_price_customizations()
            assert result.grid_energy_price_eur_per_kwh is None
            assert result.monthly_base_price_eur is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(
                RequestError, match="Failed to get price customizations"
            ):
                await _make_system().get_price_customizations()


# ---------------------------------------------------------------------------
# Comparison price (v2)
# ---------------------------------------------------------------------------


class TestGetComparisonPrice:
    _URL = f"{_BASE}/api/v2/comparison-price"

    async def test_returns_price_and_siteid_query(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_comparison_price_data(), status=200)
            result = await _make_system().get_comparison_price()
            assert isinstance(result, ComparisonPrice)
            assert result.price_eur_per_kwh == pytest.approx(0.274)
            assert f"siteId={FAKE_SYSTEM_ID}" in _recorded_url(m, 0)

    async def test_handles_missing_wrapper(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=200)
            assert (
                await _make_system().get_comparison_price()
            ).price_eur_per_kwh is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get comparison price"):
                await _make_system().get_comparison_price()


# ---------------------------------------------------------------------------
# Price guarantee (customer-identity v1)
# ---------------------------------------------------------------------------


class TestGetPriceGuarantee:
    _CUSTOMER_ID = "cust-0001"
    _DIRECT_URL = f"{_IDENTITY_BASE}/api/v1/customers/{_CUSTOMER_ID}/price-guarantee"
    _BFF_URL = f"{_BFF_BASE}/v1/energy-markets/sites/{FAKE_SYSTEM_ID}/price-guarantee"

    async def test_returns_guarantee_with_systemid_query_on_direct_route(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._DIRECT_URL), payload=make_price_guarantee_data(), status=200)
            result = await _make_system().get_price_guarantee(self._CUSTOMER_ID)
            assert isinstance(result, PriceGuarantee)
            assert result.value == pytest.approx(12)
            assert result.unit == "ct/kWh"
            assert result.version == "DE_PRICE_GUARANTEE_V2"
            assert f"systemId={FAKE_SYSTEM_ID}" in _recorded_url(m, 0)

    async def test_returns_guarantee_with_customerid_query_on_bff_route(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("ONEKOMMAFIVE_GATEWAY", "bff")
        with aioresponses() as m:
            m.get(_u(self._BFF_URL), payload=make_price_guarantee_data_bff(), status=200)
            result = await _make_system().get_price_guarantee(self._CUSTOMER_ID)
            assert result.value == pytest.approx(12)
            assert result.unit == "ct/kWh"
            assert result.version == "NONE"
            assert f"customerId={self._CUSTOMER_ID}" in _recorded_url(m, 0)

    async def test_handles_null_value(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._DIRECT_URL),
                payload=make_price_guarantee_data(value=None),
                status=200,
            )
            result = await _make_system().get_price_guarantee(self._CUSTOMER_ID)
            assert result.value is None
            assert result.unit is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._DIRECT_URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get price guarantee"):
                await _make_system().get_price_guarantee(self._CUSTOMER_ID)


# ---------------------------------------------------------------------------
# Wallboxes (v1)
# ---------------------------------------------------------------------------


class TestGetWallboxes:
    _URL = f"{_SITE_BASE_V1}/assets/ev-chargers"

    async def test_returns_list_of_wallboxes(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_wallboxes_data(), status=200)
            boxes = await _make_system().get_wallboxes()
            assert len(boxes) == 1
            assert isinstance(boxes[0], Wallbox)
            assert boxes[0].name == "Wallbox"
            assert boxes[0].id == "wb-0001-0000-0000-0000-000000000001"
            assert boxes[0].assigned_ev_id == "ev-1111-1111-1111-111111111111"

    async def test_plugged_in_state_surfaces_from_response(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_wallboxes_data(), status=200)
            boxes = await _make_system().get_wallboxes()
            assert boxes[0].plugged_in_state == "PLUGGED_IN"

    async def test_plugged_in_state_is_none_when_absent(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL),
                payload=[{"id": "wb-1", "name": "Legacy", "assignedEvId": None}],
                status=200,
            )
            boxes = await _make_system().get_wallboxes()
            assert boxes[0].plugged_in_state is None

    async def test_gridx_hardware_id_is_none_on_site_scoped_response(self) -> None:
        with aioresponses() as m:
            """The site-scoped v0.2.0+ response no longer surfaces the legacy
            `gridxHardwareId` field. Regression protection: the attribute
            stays declared on the model (for backwards-compatible presence
            checks in HA diagnostics) but resolves to None."""
            m.get(_u(self._URL), payload=make_wallboxes_data(), status=200)
            boxes = await _make_system().get_wallboxes()
            assert boxes[0].gridx_hardware_id is None

    async def test_returns_empty_list_when_none(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=[], status=200)
            assert await _make_system().get_wallboxes() == []

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get wallboxes"):
                await _make_system().get_wallboxes()


# ---------------------------------------------------------------------------
# Smart meter (v1)
# ---------------------------------------------------------------------------


class TestGetSmartMeter:
    _URL = f"{_BASE}/api/v1/sites/{FAKE_SYSTEM_ID}/smart-meter"

    async def test_returns_flattened_fields(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_smart_meter_data(), status=200)
            result = await _make_system().get_smart_meter()
            assert isinstance(result, SmartMeter)
            assert result.site_id == FAKE_SYSTEM_ID
            assert result.control_area_eic == "10YDE-RWENET---I"
            assert result.dso_bdew_code == "9900000000009"
            assert result.concession_fee_eur_per_kwh == pytest.approx(0.0159)

    async def test_handles_missing_arrays(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={"siteId": FAKE_SYSTEM_ID}, status=200)
            result = await _make_system().get_smart_meter()
            assert result.dso_bdew_code is None
            assert result.concession_fee_eur_per_kwh is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get smart meter"):
                await _make_system().get_smart_meter()


# ---------------------------------------------------------------------------
# Monthly trading savings (v1)
# ---------------------------------------------------------------------------


class TestGetMonthlyTradingSavings:
    _URL = f"{_BASE}/api/v1/energy-trader-savings/{FAKE_SYSTEM_ID}/month"

    async def test_returns_value(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL), payload=make_monthly_trading_savings_data(), status=200
            )
            result = await _make_system().get_monthly_trading_savings()
            assert isinstance(result, MonthlyTradingSavings)
            assert result.average_past_variable_savings_eur == pytest.approx(12.83)

    async def test_handles_missing_field(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=200)
            assert (
                await _make_system().get_monthly_trading_savings()
            ).average_past_variable_savings_eur is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(
                RequestError, match="Failed to get monthly trading savings"
            ):
                await _make_system().get_monthly_trading_savings()


# ---------------------------------------------------------------------------
# Self-sufficiency events (v1)
# ---------------------------------------------------------------------------


class TestGetSelfSufficiencyEvents:
    async def test_returns_events(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(_SELF_SUFFICIENCY_URL),
                payload=make_self_sufficiency_events_data(),
                status=200,
            )
            result = await _make_system().get_self_sufficiency_events(
                datetime.datetime(2026, 8, 1, 5),
                datetime.datetime(2026, 8, 1, 6),
            )
            assert isinstance(result, SelfSufficiencyEvents)
            assert len(result.events) == 1
            assert result.events[0].decision == "BATTERY_DISCHARGE"
            assert result.events[0].state_of_charge == 56

    async def test_query_params(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(_SELF_SUFFICIENCY_URL),
                payload=make_self_sufficiency_events_data(),
                status=200,
            )
            await _make_system().get_self_sufficiency_events(
                datetime.datetime(2026, 8, 1, 5, 30),
                datetime.datetime(2026, 8, 1, 6, 45),
            )
            url = _recorded_url(m, 0)
            assert f"siteId={FAKE_SYSTEM_ID}" in url
            assert "from=2026-08-01T05:30:00.000Z" in url
            assert "to=2026-08-01T06:45:00.999Z" in url

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(_SELF_SUFFICIENCY_URL), payload={}, status=500)
            with pytest.raises(
                RequestError, match="Failed to get self-sufficiency events"
            ):
                await _make_system().get_self_sufficiency_events(
                    datetime.datetime(2026, 8, 1, 5),
                    datetime.datetime(2026, 8, 1, 6),
                )


# ---------------------------------------------------------------------------
# Site details (v3)
# ---------------------------------------------------------------------------


class TestGetSiteDetails:
    _URL = f"{_BASE}/api/v3/sites/{FAKE_SYSTEM_ID}/details"

    async def test_returns_extended_fields(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_site_details_data(), status=200)
            result = await _make_system().get_site_details()
            assert isinstance(result, SiteDetails)
            assert result.id == FAKE_SYSTEM_ID
            assert result.name == "My Home Site"
            assert result.bidding_zone == "DE_LU"
            assert result.ems_mode == "TOU"
            assert result.ems_state == "OPERATIONAL"
            assert result.ems_state_reasons == []
            assert result.emp_details["serialNumber"] == "I000-000-000-000-000-X-X"

    async def test_returns_newly_mapped_fields(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_site_details_data(), status=200)
            result = await _make_system().get_site_details()
            assert result.earliest_measurement == "2025-01-24"
            assert result.energy_trader_active is True
            assert result.electricity_contract_active is True
            assert result.impacted_by_enwg is False
            assert result.external_partner_id is None
            assert result.emp_reference_id == "emp-ref-0001"
            assert result.customer is not None
            assert result.customer.first_name == "John"
            assert result.customer.email == "user@example.com"
            assert result.grid_connection_point_phases == 3
            assert result.max_current_per_phase_ampere == pytest.approx(63.0)

    async def test_handles_missing_optional_fields(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={"id": FAKE_SYSTEM_ID}, status=200)
            result = await _make_system().get_site_details()
            assert result.bidding_zone is None
            assert result.ems_mode is None
            assert result.ems_state_reasons == []
            assert result.emp_details is None
            assert result.customer is None
            assert result.energy_trader_active is None
            assert result.electricity_contract_active is None
            assert result.impacted_by_enwg is None
            assert result.external_partner_id is None
            assert result.earliest_measurement is None
            assert result.emp_reference_id is None
            assert result.grid_connection_point_phases is None
            assert result.max_current_per_phase_ampere is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get site details"):
                await _make_system().get_site_details()


# ---------------------------------------------------------------------------
# Customer (v3, customer-identity)
# ---------------------------------------------------------------------------


class TestGetCustomer:
    _CUSTOMER_ID = "cust-0001"
    _URL = f"{_IDENTITY_BASE}/api/v3/customers/{_CUSTOMER_ID}"

    async def test_returns_full_customer(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_customer_data(), status=200)
            result = await _make_system().get_customer(self._CUSTOMER_ID)
            assert isinstance(result, Customer)
            assert result.id == self._CUSTOMER_ID
            assert result.first_name == "John"
            assert result.contact_email == "user@example.com"
            assert result.address_city == "Hamburg"
            assert result.crm_branch_location == "1KOMMA5° Example"

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get customer"):
                await _make_system().get_customer(self._CUSTOMER_ID)


# ---------------------------------------------------------------------------
# Subscriptions (customer-identity v4)
# ---------------------------------------------------------------------------


class TestGetSubscriptionEligibility:
    _URL = f"{_SITE_BASE_V2}/subscription-eligibility"

    async def test_returns_eligibilities(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL),
                payload=make_subscription_eligibility_data(),
                status=200,
            )
            result = await _make_system().get_subscription_eligibility()
            assert isinstance(result, SubscriptionEligibilityList)
            assert len(result.subscriptions) == 4
            types = {s.type for s in result.subscriptions}
            assert types == {"PV_SERVICE", "MAINTENANCE_HEAT_PUMP", "HEARTBEAT_AI"}

    async def test_eligible_types_helper(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL),
                payload=make_subscription_eligibility_data(),
                status=200,
            )
            result = await _make_system().get_subscription_eligibility()
            assert result.eligible_types() == {"MAINTENANCE_HEAT_PUMP"}

    async def test_plan_selector_populated_for_heartbeat_ai(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL),
                payload=make_subscription_eligibility_data(),
                status=200,
            )
            subs = (
                await _make_system().get_subscription_eligibility()
            ).subscriptions
            ai_plans = {s.plan for s in subs if s.type == "HEARTBEAT_AI"}
            assert ai_plans == {
                "HEARTBEAT_AI_DE_FEED_IN_TARIFF",
                "HEARTBEAT_AI_DE_DIRECT_MARKETING",
            }
            pv = next(s for s in subs if s.type == "PV_SERVICE")
            assert pv.plan is None

    async def test_reason_passthrough_and_null(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL),
                payload=make_subscription_eligibility_data(),
                status=200,
            )
            by_type = {
                s.type: s
                for s in (
                    await _make_system().get_subscription_eligibility()
                ).subscriptions
                if s.plan is None
            }
            assert by_type["PV_SERVICE"].eligible is False
            assert "eligibility1K5Care" in by_type["PV_SERVICE"].reason
            assert by_type["MAINTENANCE_HEAT_PUMP"].eligible is True
            assert by_type["MAINTENANCE_HEAT_PUMP"].reason is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(
                RequestError, match="Failed to get subscription eligibility"
            ):
                await _make_system().get_subscription_eligibility()


class TestGetSubscriptions:
    _CUSTOMER_ID = "cust-0001"
    _URL = f"{_IDENTITY_BASE}/api/v4/customers/{_CUSTOMER_ID}/subscriptions"

    async def test_returns_all_four_subscription_types(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_subscriptions_data(), status=200)
            result = await _make_system().get_subscriptions(self._CUSTOMER_ID)
            assert isinstance(result, SubscriptionsList)
            types = {s.type for s in result.subscriptions}
            assert types == {
                "DYNAMIC_PULSE",
                "SMART_METER",
                "HEARTBEAT",
                "ENERGY_TRADER",
            }

    async def test_agreed_terms_parsed(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_subscriptions_data(), status=200)
            subs = {
                s.type: s
                for s in (
                    await _make_system().get_subscriptions(self._CUSTOMER_ID)
                ).subscriptions
            }
            [term] = subs["DYNAMIC_PULSE"].agreed_terms
            assert term.id == "terms-0001-0000-0000-0000-000000000001"
            assert term.product_subscription_id == "sub-dp-0000-0000-0000-000000000001"
            assert term.revision == 1
            assert term.reason == "INITIAL"
            assert term.price_amount_minor == 0
            assert term.price_currency == "EUR"
            assert term.billing_frequency == "MONTHLY"
            assert term.renewal == "AUTOMATIC"
            assert term.notice_period_interval == "MONTHS"
            assert term.notice_period_number == 1
            assert term.effective_until is None
            assert term.terms_and_conditions[0]["name"] == "GENERAL"
            assert term.raw["productTerms"] is None
            # Contracts without the field yield an empty list.
            assert subs["HEARTBEAT"].agreed_terms == []

    async def test_universal_fields_parsed(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_subscriptions_data(), status=200)
            subs = {
                s.type: s
                for s in (
                    await _make_system().get_subscriptions(self._CUSTOMER_ID)
                ).subscriptions
            }
            dp = subs["DYNAMIC_PULSE"]
            assert dp.id == "sub-dp-0000-0000-0000-000000000001"
            assert dp.status == "ACTIVE"
            assert dp.price_eur == 0
            assert dp.currency == "EURO"
            assert dp.billing_frequency == "MONTHLY"
            assert dp.notice_period_interval == "MONTHS"
            assert dp.notice_period_number == 1
            assert dp.renewal == "AUTOMATIC"
            assert dp.payment_method == "DIRECT_DEBIT"
            assert dp.country_code == "DE"
            assert dp.terms_and_conditions_url == "https://1k5.link/tos-dynamic-pulse"
            assert dp.site_id == FAKE_SYSTEM_ID
            assert dp.customer_id == "cust-0001"

    async def test_dynamic_pulse_specific_fields(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_subscriptions_data(), status=200)
            subs = {
                s.type: s
                for s in (
                    await _make_system().get_subscriptions(self._CUSTOMER_ID)
                ).subscriptions
            }
            dp = subs["DYNAMIC_PULSE"]
            # v1-only fields dropped by the v4 response — SDK attributes
            # stay for source-compat but always return None now.
            assert dp.electricity_contract_number is None
            assert dp.market_location_id is None
            # v3/v4 plan/product identity
            assert dp.plan_id == "plan-dp-0000-0000-0000-000000000001"
            assert dp.plan_key == "dynamic-pulse"
            assert dp.product_id == "prod-dp-0000-0000-0000-000000000001"
            assert dp.product_key == "dynamic-pulse-product"
            assert dp.price_guarantee_value == 12
            assert dp.price_guarantee_unit == "ct/kWh"
            assert dp.price_guarantee_version == "DE_PRICE_GUARANTEE_V2"

    async def test_non_dynamic_pulse_has_no_plan_identity(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_subscriptions_data(), status=200)
            subs = {
                s.type: s
                for s in (
                    await _make_system().get_subscriptions(self._CUSTOMER_ID)
                ).subscriptions
            }
            for kind in ("SMART_METER", "HEARTBEAT", "ENERGY_TRADER"):
                s = subs[kind]
                assert s.plan_id is None
                assert s.plan_key is None
                assert s.product_id is None
                assert s.product_key is None

    async def test_smart_meter_type_recognized_but_hardware_fields_not_mapped(
        self,
    ) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_subscriptions_data(), status=200)
            subs = {
                s.type: s
                for s in (
                    await _make_system().get_subscriptions(self._CUSTOMER_ID)
                ).subscriptions
            }
            sm = subs["SMART_METER"]
            assert sm.type == "SMART_METER"
            assert sm.notice_period_number == 24
            assert sm.price_eur is None  # SMART_METER has null price
            # SMART_METER-specific hardware fields must NOT be mapped as attributes
            for attr in (
                "meter_id",
                "supplier",
                "device_manufacturer",
                "device_measuring_type",
            ):
                assert not hasattr(sm, attr), (
                    f"{attr!r} must not be a mapped attribute (kept in raw only)"
                )

    async def test_raw_preserves_pii_fields(self) -> None:
        with aioresponses() as m:
            """Regression protection: PII fields must stay in raw, NOT be mapped as attributes.

            Breaks the moment someone accidentally maps IBAN / metadata.payload
            / statusHistory / CRM IDs onto Subscription.
            """
            m.get(_u(self._URL), payload=make_subscriptions_data(), status=200)
            subs = {
                s.type: s
                for s in (
                    await _make_system().get_subscriptions(self._CUSTOMER_ID)
                ).subscriptions
            }
            dp = subs["DYNAMIC_PULSE"]
            # PII is available via raw
            assert dp.raw["paymentIban"] == "DE00000000000000000000"
            assert (
                dp.raw["metadata"]["payload"]["payment_iban"]
                == "DE00000000000000000000"
            )
            assert (
                dp.raw["metadata"]["payload"]["former_supplier_id"] == "9900000000000"
            )
            assert dp.raw["lumenazaContractId"] == "600000001"
            assert dp.raw["deliveryAddressStreet"] == "Musterstraße"
            assert len(dp.raw["statusHistory"]) == 1
            # PII is NOT a Subscription attribute
            for pii_attr in (
                "payment_iban",
                "metadata_payload",
                "delivery_address_street",
                "lumenaza_contract_id",
                "zoho_reference_id",
                "status_history",
            ):
                assert not hasattr(dp, pii_attr), (
                    f"{pii_attr!r} must not be a mapped attribute"
                )

    async def test_pagination_metadata(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_subscriptions_data(), status=200)
            result = await _make_system().get_subscriptions(self._CUSTOMER_ID)
            assert result.total_items == 4
            assert result.page_index == 0
            assert result.page_size == 15
            assert result.total_pages == 1

    async def test_empty_list_when_no_subscriptions(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL),
                payload={
                    "data": [],
                    "pageIndex": 0,
                    "pageSize": 15,
                    "totalPages": 0,
                    "totalItems": 0,
                },
                status=200,
            )
            result = await _make_system().get_subscriptions(self._CUSTOMER_ID)
            assert result.subscriptions == []
            assert result.total_items == 0

    async def test_url_uses_identity_host(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_subscriptions_data(), status=200)
            await _make_system().get_subscriptions(self._CUSTOMER_ID)
            assert "customer-identity" in _recorded_url(m, 0)
            assert "heartbeat" not in _recorded_url(m, 0)

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get subscriptions"):
                await _make_system().get_subscriptions(self._CUSTOMER_ID)


# ---------------------------------------------------------------------------
# Notifications (v1)
# ---------------------------------------------------------------------------


class TestGetNotifications:
    _URL = f"{_BASE}/api/v1/users/{FAKE_USER_ID}/notifications/latest"

    async def test_returns_notifications_and_query(self) -> None:
        with aioresponses() as m:
            m.get(_u(_USERS_ME_URL), payload=make_user_data(), status=200)
            m.get(_u(self._URL), payload=make_notifications_data(), status=200)
            result = await _make_system().get_notifications()
            assert isinstance(result, NotificationsList)
            assert len(result.notifications) == 1
            assert result.notifications[0].type == "ENERGY_MARKET_UPPER_TARGET_REACHED"
            assert result.notifications[0].title == "Energiepreise steigen"
            assert result.notifications[0].created_at == "2026-07-31T18:06:38.141Z"
            assert result.notifications[0].updated_at == "2026-07-31T18:06:38.141Z"
            assert result.notifications[0].meta["price"]["value"] == 20.41
            # Second call (notifications/latest) has systemId query
            assert f"systemId={FAKE_SYSTEM_ID}" in _recorded_url(m, 1)

    async def test_empty_list_when_no_notifications(self) -> None:
        with aioresponses() as m:
            m.get(_u(_USERS_ME_URL), payload=make_user_data(), status=200)
            m.get(_u(self._URL), payload={"data": []}, status=200)
            assert (await _make_system().get_notifications()).notifications == []

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(_USERS_ME_URL), payload=make_user_data(), status=200)
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get notifications"):
                await _make_system().get_notifications()


# ---------------------------------------------------------------------------
# Notification settings (v1)
# ---------------------------------------------------------------------------


class TestGetNotificationSettings:
    _URL = f"{_SYSTEM_BASE}/users/{FAKE_USER_ID}/notifications/settings"

    async def test_returns_settings_with_channel_toggles(self) -> None:
        with aioresponses() as m:
            m.get(_u(_USERS_ME_URL), payload=make_user_data(), status=200)
            m.get(_u(self._URL), payload=make_notification_settings_data(), status=200)
            result = await _make_system().get_notification_settings()
            assert isinstance(result, NotificationSettings)
            assert result.lang_code == "de"
            assert result.settings["CO2_IMPACT"] == []
            broadcast = result.settings["BROADCAST_NEW_ELECTRICITY_PRICES"]
            assert len(broadcast) == 1
            assert broadcast[0].app is True
            assert broadcast[0].email is False
            health = result.settings["SYSTEM_HEALTH"]
            assert health[0].email is True

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(_USERS_ME_URL), payload=make_user_data(), status=200)
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(
                RequestError, match="Failed to get notification settings"
            ):
                await _make_system().get_notification_settings()


# ---------------------------------------------------------------------------
# Impact overview (v2)
# ---------------------------------------------------------------------------


class TestGetImpactOverview:
    _URL = f"{_BASE}/api/v2/systems/{FAKE_SYSTEM_ID}/impact-overview"

    async def test_returns_instance(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_impact_overview_data(), status=200)
            result = await _make_system().get_impact_overview()
            assert isinstance(result, ImpactOverview)
            assert result.co2_savings_kg == pytest.approx(1234.5)
            assert result.co2_collective_savings_kg == pytest.approx(50_000_000.0)
            assert result.co2_global_savings_estimate_tons == pytest.approx(2_000_000.0)

    async def test_handles_missing_fields(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=200)
            result = await _make_system().get_impact_overview()
            assert result.co2_savings_kg is None
            assert result.co2_collective_savings_kg is None
            assert result.co2_global_savings_estimate_tons is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get impact overview"):
                await _make_system().get_impact_overview()


# ---------------------------------------------------------------------------
# Energy trader (v2)
# ---------------------------------------------------------------------------


class TestGetEnergyTrader:
    _URL = f"{_BASE}/api/v2/energy-trader"

    async def test_returns_instance_and_query_param(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_energy_trader_data(), status=200)
            result = await _make_system().get_energy_trader()
            assert isinstance(result, EnergyTrader)
            assert result.status == "ACTIVE"
            assert result.green_energy_savings_eur == pytest.approx(1500.75)
            assert result.energy_trader_savings_eur == pytest.approx(125.40)
            assert f"siteId={FAKE_SYSTEM_ID}" in _recorded_url(m, 0)

    async def test_handles_missing_wrapper(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=200)
            result = await _make_system().get_energy_trader()
            assert result.status is None
            assert result.green_energy_savings_eur is None

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get energy trader"):
                await _make_system().get_energy_trader()


# ---------------------------------------------------------------------------
# Heartbeat AI summary (v2)
# ---------------------------------------------------------------------------


class TestGetHeartbeatPrices:
    _URL = f"{_BASE}/api/v3/heartbeat-prices"

    async def test_returns_all_five_windows(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_heartbeat_prices_data(), status=200)
            result = await _make_system().get_heartbeat_prices()
            assert isinstance(result, HeartbeatPrices)
            for name in ("day", "week", "month", "half_year", "year"):
                assert isinstance(getattr(result, name), HeartbeatPriceWindow)

    async def test_correct_price_attribution_year_window(self) -> None:
        with aioresponses() as m:
            """Regression protection for the three distinct price semantics."""
            m.get(_u(self._URL), payload=make_heartbeat_prices_data(), status=200)
            y = (await _make_system().get_heartbeat_prices()).year
            assert y.pv_valuation_price_eur_per_kwh == pytest.approx(0.05)
            assert y.grid_feed_in_tariff_eur_per_kwh == pytest.approx(0.0803)
            assert y.grid_consumption_price_eur_per_kwh == pytest.approx(0.2699)
            assert y.heartbeat_price_eur_per_kwh == pytest.approx(0.1825)
            assert y.comparison_tariff_eur_per_kwh == pytest.approx(0.274)

    async def test_energy_and_cost_values_extracted(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_heartbeat_prices_data(), status=200)
            y = (await _make_system().get_heartbeat_prices()).year
            assert y.pv_produced_kwh == pytest.approx(7212.1)
            assert y.grid_feed_in_kwh == pytest.approx(1819.3)
            assert y.grid_feed_in_compensation_eur == pytest.approx(146.09)
            assert y.grid_consumed_kwh == pytest.approx(8807.7)
            assert y.grid_consumption_cost_eur == pytest.approx(2377.00)
            assert y.total_consumption_kwh == pytest.approx(14200.6)
            assert y.total_energy_cost_eur == pytest.approx(2591.52)

    async def test_implausibility_flag_per_window(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_heartbeat_prices_data(), status=200)
            r = await _make_system().get_heartbeat_prices()
            assert r.day.should_report_implausible_pv_and_feed_in is False
            assert r.week.should_report_implausible_pv_and_feed_in is False
            assert r.month.should_report_implausible_pv_and_feed_in is False
            assert r.half_year.should_report_implausible_pv_and_feed_in is True
            assert r.year.should_report_implausible_pv_and_feed_in is True

    async def test_null_regional_fields_pass_through(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_heartbeat_prices_data(), status=200)
            y = (await _make_system().get_heartbeat_prices()).year
            assert y.peak_shaving_savings_raw is None
            assert y.swedish_costs_and_savings_raw is None

    async def test_module1_fields_populated_when_provisioned(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_heartbeat_prices_data(), status=200)
            r = await _make_system().get_heartbeat_prices()
            d = r.day
            assert d.module1_provisioning_date == "2025-09-19T00:00Z"
            assert d.module1_active_days == 1
            assert d.module1_savings_per_year_eur == pytest.approx(121)
            assert d.module1_total_savings_eur == pytest.approx(0.331506849)

    async def test_module1_fields_none_when_not_provisioned(self) -> None:
        """A window that carries no module1 block (unprovisioned site) must
        degrade all four module1 attributes to ``None`` without error."""
        payload = make_heartbeat_prices_data()
        # Null the module1 block in a single window to simulate an
        # unprovisioned site. The live 2026-12 backend emits the fields
        # in every window once module1 is active.
        for key in (
            "module1ProvisioningDate",
            "module1ActiveDaysCount",
            "grossModule1SavingsPerYear",
            "grossModule1TotalSavings",
        ):
            payload["year"][key] = None
        with aioresponses() as m:
            m.get(_u(self._URL), payload=payload, status=200)
            y = (await _make_system().get_heartbeat_prices()).year
            assert y.module1_provisioning_date is None
            assert y.module1_active_days is None
            assert y.module1_savings_per_year_eur is None
            assert y.module1_total_savings_eur is None

    async def test_module3_fields_populated_on_participating_window(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_heartbeat_prices_data(), status=200)
            r = await _make_system().get_heartbeat_prices()
            mo = r.month
            assert mo.comparison_grid_fee_eur_per_kwh == pytest.approx(0.0989)
            assert mo.comparison_grid_fees_total_eur == pytest.approx(21.42)
            assert mo.variable_grid_fee_eur_per_kwh == pytest.approx(0.0866)
            assert mo.variable_grid_fees_total_eur == pytest.approx(18.76)
            assert mo.enwg14a_total_savings_eur == pytest.approx(12.60)
            assert mo.module3_total_savings_eur == pytest.approx(2.66)

    async def test_module3_fields_none_without_participation(self) -> None:
        """Module-3 fields degrade to ``None`` on a non-participating window.

        ``enwg14a_total_savings_eur`` is populated across all windows in
        the 2026-12 backend because it aggregates both module 1 and
        module 3 savings; a module-3-only test would have to zero it
        explicitly on top of the fixture."""
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_heartbeat_prices_data(), status=200)
            y = (await _make_system().get_heartbeat_prices()).year
            assert y.comparison_grid_fee_eur_per_kwh is None
            assert y.comparison_grid_fees_total_eur is None
            assert y.variable_grid_fee_eur_per_kwh is None
            assert y.variable_grid_fees_total_eur is None
            assert y.module3_total_savings_eur is None

    async def test_module3_savings_convenience_returns_window_value(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_heartbeat_prices_data(), status=200)
            r = await _make_system().get_heartbeat_prices()
            assert r.module3_savings() == pytest.approx(2.66)  # default: month
            assert r.module3_savings("month") == pytest.approx(2.66)
            assert r.module3_savings("year") is None

    def test_module3_savings_rejects_unknown_window(self) -> None:
        prices = HeartbeatPrices.from_dict(make_heartbeat_prices_data())
        with pytest.raises(ValueError, match="Unknown window 'quarter'"):
            prices.module3_savings("quarter")

    def test_module3_savings_rejects_internal_attribute(self) -> None:
        prices = HeartbeatPrices.from_dict(make_heartbeat_prices_data())
        with pytest.raises(ValueError, match="Unknown window 'raw'"):
            prices.module3_savings("raw")

    async def test_url_and_site_id_query_param(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload=make_heartbeat_prices_data(), status=200)
            await _make_system().get_heartbeat_prices()
            assert f"siteId={FAKE_SYSTEM_ID}" in _recorded_url(m, 0)

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(RequestError, match="Failed to get heartbeat prices"):
                await _make_system().get_heartbeat_prices()


class TestGetHeartbeatAiSummary:
    _URL = f"{_BASE}/api/v2/heartbeat-ai/summary"

    async def test_1m_returns_all_metrics(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL), payload=make_heartbeat_ai_summary_data("1M"), status=200
            )
            result = await _make_system().get_heartbeat_ai_summary()
            assert isinstance(result, HeartbeatAiSummary)
            assert result.resolution == "1M"
            assert result.self_sufficiency_percent == pytest.approx(0.73)
            assert result.self_sufficiency_by_solar_kwh == pytest.approx(331.25)
            assert result.earned_amount_eur == pytest.approx(30.41)
            assert result.feed_in_price_eur_per_kwh == pytest.approx(0.0803)
            assert result.co2_saved_kg == pytest.approx(210.5)
            assert result.heartbeat_price_eur_per_kwh == pytest.approx(0.0745)
            assert result.peak_price_avoided_eur == pytest.approx(22.50)
            assert result.peak_battery_charging_cost_eur == pytest.approx(37.68)
            assert result.peak_grid_charging_cost_eur == pytest.approx(60.18)

    async def test_peak_price_avoided_absent_yields_none(self) -> None:
        with aioresponses() as m:
            body = make_heartbeat_ai_summary_data("1M")
            body["peakPriceAvoided"] = None
            m.get(_u(self._URL), payload=body, status=200)
            result = await _make_system().get_heartbeat_ai_summary()
            assert result.peak_price_avoided_eur is None
            assert result.peak_battery_charging_cost_eur is None
            assert result.peak_grid_charging_cost_eur is None

    async def test_1w_leaves_self_sufficiency_none(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL), payload=make_heartbeat_ai_summary_data("1W"), status=200
            )
            result = await _make_system().get_heartbeat_ai_summary(resolution="1W")
            assert result.resolution == "1W"
            assert result.self_sufficiency_percent is None
            assert result.earned_amount_eur is None
            assert result.co2_saved_kg == pytest.approx(210.5)  # co2 still populated

    async def test_passes_query_params(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL), payload=make_heartbeat_ai_summary_data("1Y"), status=200
            )
            await _make_system().get_heartbeat_ai_summary(resolution="1Y")
            url = _recorded_url(m, 0)
            assert f"siteId={FAKE_SYSTEM_ID}" in url
            assert "resolution=1Y" in url

    async def test_defaults_to_1m(self) -> None:
        with aioresponses() as m:
            m.get(
                _u(self._URL), payload=make_heartbeat_ai_summary_data("1M"), status=200
            )
            await _make_system().get_heartbeat_ai_summary()
            assert "resolution=1M" in _recorded_url(m, 0)

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(self._URL), payload={}, status=500)
            with pytest.raises(
                RequestError, match="Failed to get Heartbeat AI summary"
            ):
                await _make_system().get_heartbeat_ai_summary()


# ---------------------------------------------------------------------------
# Optimizations (v1)
# ---------------------------------------------------------------------------


class TestGetOptimizations:
    async def test_returns_optimization_events(self) -> None:
        with aioresponses() as m:
            m.get(_u(_OPTIMIZATIONS_URL), payload=make_optimizations_data(), status=200)
            result = await _make_system().get_optimizations(
                datetime.datetime(2026, 6, 1, 10),
                datetime.datetime(2026, 6, 1, 12),
            )
            assert isinstance(result, OptimizationEvents)
            assert len(result.events) == 2
            first = result.events[0]
            assert first.decision == "BATTERY_CHARGE_FROM_GRID"
            assert first.asset == "BATTERY"
            assert first.market_price == pytest.approx(0.075)
            assert first.market_price_currency == "EUR"
            assert first.state_of_charge == 42
            assert first.log == [
                "2026-06-01T10:15:00Z",
                "2026-06-01T10:30:00Z",
                "2026-06-01T10:45:00Z",
            ]

    async def test_slot_count_and_end_time(self) -> None:
        with aioresponses() as m:
            m.get(_u(_OPTIMIZATIONS_URL), payload=make_optimizations_data(), status=200)
            result = await _make_system().get_optimizations(
                datetime.datetime(2026, 6, 1, 10),
                datetime.datetime(2026, 6, 1, 12),
            )
            aggregated = result.events[0]
            assert aggregated.slot_count == 4
            assert aggregated.end_time == "2026-06-01T11:00:00Z"
            single = result.events[1]
            assert single.slot_count == 1
            assert single.end_time == single.to_time == "2026-06-01T11:15:00Z"

    async def test_null_market_price_stays_none(self) -> None:
        with aioresponses() as m:
            m.get(_u(_OPTIMIZATIONS_URL), payload=make_optimizations_data(), status=200)
            result = await _make_system().get_optimizations(
                datetime.datetime(2026, 6, 1, 10),
                datetime.datetime(2026, 6, 1, 12),
            )
            second = result.events[1]
            assert second.market_price is None
            assert second.total_cost is None
            assert second.state_of_charge is None
            assert second.log == []

    async def test_url_and_query_params(self) -> None:
        with aioresponses() as m:
            m.get(_u(_OPTIMIZATIONS_URL), payload=make_optimizations_data(), status=200)
            await _make_system().get_optimizations(
                datetime.datetime(2026, 6, 1, 10, 15, 30),
                datetime.datetime(2026, 6, 1, 12, 45, 15),
            )
            url = _recorded_url(m, 0)
            assert f"siteId={FAKE_SYSTEM_ID}" in url
            assert "from=2026-06-01T10:15:30.000Z" in url
            assert "to=2026-06-01T12:45:15.999Z" in url
            assert "view=historic" in url

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(_OPTIMIZATIONS_URL), payload={"error": "boom"}, status=500)
            with pytest.raises(RequestError, match="Failed to get optimizations"):
                await _make_system().get_optimizations(
                    datetime.datetime(2026, 6, 1, 10),
                    datetime.datetime(2026, 6, 1, 12),
                )


class TestGetLiveOptimizations:
    async def test_returns_optimization_events(self) -> None:
        with aioresponses() as m:
            m.get(_u(_OPTIMIZATIONS_URL), payload=make_optimizations_data(), status=200)
            result = await _make_system().get_live_optimizations()
            assert isinstance(result, OptimizationEvents)
            assert len(result.events) == 2

    async def test_uses_view_live_and_15min_window(self) -> None:
        with aioresponses() as m:
            m.get(_u(_OPTIMIZATIONS_URL), payload=make_optimizations_data(), status=200)
            before = datetime.datetime.now(datetime.UTC)
            await _make_system().get_live_optimizations()
            after = datetime.datetime.now(datetime.UTC)
            url = _recorded_url(m, 0)
            assert f"siteId={FAKE_SYSTEM_ID}" in url
            assert "view=live" in url

            from urllib.parse import parse_qs, urlparse

            qs = parse_qs(urlparse(url).query)
            start = datetime.datetime.strptime(
                qs["from"][0], "%Y-%m-%dT%H:%M:%S.000Z"
            ).replace(tzinfo=datetime.UTC)
            end = datetime.datetime.strptime(
                qs["to"][0], "%Y-%m-%dT%H:%M:%S.999Z"
            ).replace(tzinfo=datetime.UTC)
            assert (end - start) == datetime.timedelta(minutes=15)
            assert before - datetime.timedelta(seconds=2) <= end <= after

    async def test_raises_on_server_error(self) -> None:
        with aioresponses() as m:
            m.get(_u(_OPTIMIZATIONS_URL), payload={"error": "boom"}, status=500)
            with pytest.raises(RequestError, match="Failed to get optimizations"):
                await _make_system().get_live_optimizations()
