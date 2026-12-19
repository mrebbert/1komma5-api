"""Tests for :mod:`onekommafive.cli` – command-line interface."""

from __future__ import annotations

import datetime
from unittest.mock import MagicMock, patch

import pytest

from onekommafive.cli import main
from onekommafive.errors import RequestError
from onekommafive.models import (
    ChargingMode,
    ComparisonPrice,
    Customer,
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
    SubscriptionsList,
    SupportedVersions,
    SystemDetails,
    SystemInfo,
    User,
    Wallbox,
    WeatherData,
)
from tests.fixtures import (
    FAKE_EV_ID,
    FAKE_SYSTEM_ID,
    FAKE_USER_ID,
    make_active_features_data,
    make_comparison_price_data,
    make_customer_data,
    make_ems_settings_data,
    make_energy_data,
    make_energy_savings_data,
    make_energy_trader_data,
    make_ev_charger_mock,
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
    make_self_sufficiency_events_data,
    make_site_details_data,
    make_smart_meter_data,
    make_status_and_assets_data,
    make_subscriptions_data,
    make_supported_versions_data,
    make_system_data,
    make_system_details_data,
    make_system_info_data,
    make_two_ambiguous_evs,
    make_user_data,
    make_wallboxes_data,
    make_weather_data,
)


def _run(*argv: str) -> None:
    """Invoke main() with the given argv list."""
    with patch("sys.argv", ["cli.py", *argv]):
        main()


@pytest.fixture
def mock_system():
    """Patch _get_system so command handlers see a mock instead of a live call."""
    system = MagicMock()
    system.id.return_value = FAKE_SYSTEM_ID
    # An empty answer defers mode validation to the server; tests that need a
    # site-specific list override this.
    system.get_displayed_ev_charging_modes.return_value = []
    with patch("onekommafive.cli._get_system", return_value=system):
        yield system


# ---------------------------------------------------------------------------
# info
# ---------------------------------------------------------------------------


class TestCmdInfo:
    def test_prints_system_id(self, mock_system, capsys) -> None:
        mock_system.info.return_value = SystemInfo.from_dict(make_system_data())
        _run("info")
        assert FAKE_SYSTEM_ID in capsys.readouterr().out

    def test_prints_name(self, mock_system, capsys) -> None:
        mock_system.info.return_value = SystemInfo.from_dict(make_system_data())
        _run("info")
        assert "My Home System" in capsys.readouterr().out

    def test_prints_status(self, mock_system, capsys) -> None:
        mock_system.info.return_value = SystemInfo.from_dict(make_system_data())
        _run("info")
        assert "ACTIVE" in capsys.readouterr().out

    def test_prints_address(self, mock_system, capsys) -> None:
        mock_system.info.return_value = SystemInfo.from_dict(make_system_data())
        _run("info")
        out = capsys.readouterr().out
        assert "Musterstraße 1" in out
        assert "Hamburg" in out

    def test_prints_coordinates(self, mock_system, capsys) -> None:
        mock_system.info.return_value = SystemInfo.from_dict(make_system_data())
        _run("info")
        out = capsys.readouterr().out
        assert "53.5000" in out
        assert "10.0000" in out

    def test_prints_feature_flags(self, mock_system, capsys) -> None:
        mock_system.info.return_value = SystemInfo.from_dict(make_system_data())
        _run("info")
        out = capsys.readouterr().out
        assert "Dynamic Pulse" in out
        assert "Energy trading" in out
        assert "Electricity contract" in out

    def test_prints_dash_for_missing_name(self, mock_system, capsys) -> None:
        data = make_system_data()
        data["systemName"] = None
        mock_system.info.return_value = SystemInfo.from_dict(data)
        _run("info")
        assert "—" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# live
# ---------------------------------------------------------------------------


class TestCmdLive:
    def test_prints_system_id(self, mock_system, capsys) -> None:
        mock_system.get_live_overview.return_value = LiveOverview.from_dict(
            make_live_overview_data()
        )
        _run("live")
        assert FAKE_SYSTEM_ID in capsys.readouterr().out

    def test_prints_pv_power(self, mock_system, capsys) -> None:
        mock_system.get_live_overview.return_value = LiveOverview.from_dict(
            make_live_overview_data()
        )
        _run("live")
        assert "2500" in capsys.readouterr().out  # fixture PV = 2500 W

    def test_prints_battery_soc(self, mock_system, capsys) -> None:
        mock_system.get_live_overview.return_value = LiveOverview.from_dict(
            make_live_overview_data()
        )
        _run("live")
        assert "72.5%" in capsys.readouterr().out  # fixture SoC = 0.725

    def test_prints_status(self, mock_system, capsys) -> None:
        mock_system.get_live_overview.return_value = LiveOverview.from_dict(
            make_live_overview_data()
        )
        _run("live")
        assert "ONLINE" in capsys.readouterr().out

    def test_prints_household_power(self, mock_system, capsys) -> None:
        mock_system.get_live_overview.return_value = LiveOverview.from_dict(
            make_live_overview_data()
        )
        _run("live")
        assert "1900" in capsys.readouterr().out  # fixture household = 1900 W

    def test_prints_smart_device_powers(self, mock_system, capsys) -> None:
        mock_system.get_live_overview.return_value = LiveOverview.from_dict(
            make_live_overview_data()
        )
        _run("live")
        out = capsys.readouterr().out
        assert "100" in out  # EV chargers = 100 W
        assert "800" in out  # heat pumps = 800 W
        assert "200" in out  # ACs = 200 W

    def test_prints_self_sufficiency(self, mock_system, capsys) -> None:
        mock_system.get_live_overview.return_value = LiveOverview.from_dict(
            make_live_overview_data()
        )
        _run("live")
        assert "0.0%" in capsys.readouterr().out  # fixture selfSufficiency = 0.0

    def test_prints_grid_import_and_export(self, mock_system, capsys) -> None:
        mock_system.get_live_overview.return_value = LiveOverview.from_dict(
            make_live_overview_data()
        )
        _run("live")
        out = capsys.readouterr().out
        assert "import" in out
        assert "export" in out


# ---------------------------------------------------------------------------
# prices
# ---------------------------------------------------------------------------


class TestCmdPrices:
    def test_prints_eur_unit(self, mock_system, capsys) -> None:
        mock_system.get_prices.return_value = MarketPrices.from_dict(make_price_data())
        _run("prices")
        assert "EUR/kWh" in capsys.readouterr().out

    def test_default_resolution_is_1h(self, mock_system, capsys) -> None:
        mock_system.get_prices.return_value = MarketPrices.from_dict(make_price_data())
        _run("prices")
        assert mock_system.get_prices.call_args.kwargs["resolution"] == "1h"

    def test_custom_resolution_15m(self, mock_system, capsys) -> None:
        mock_system.get_prices.return_value = MarketPrices.from_dict(make_price_data())
        _run("prices", "--resolution", "15m")
        assert mock_system.get_prices.call_args.kwargs["resolution"] == "15m"

    def test_prints_average_price(self, mock_system, capsys) -> None:
        mock_system.get_prices.return_value = MarketPrices.from_dict(make_price_data())
        _run("prices")
        assert "0.0850" in capsys.readouterr().out

    def test_prints_timeseries_rows(self, mock_system, capsys) -> None:
        mock_system.get_prices.return_value = MarketPrices.from_dict(make_price_data())
        _run("prices")
        out = capsys.readouterr().out
        assert "2024-06-01T00:00Z" in out
        assert "2024-06-01T01:00Z" in out

    def test_invalid_resolution_rejected(self, mock_system) -> None:
        with pytest.raises(SystemExit):
            _run("prices", "--resolution", "2h")

    def test_end_is_hour_aligned_next_midnight(self, mock_system) -> None:
        """Regression: market-prices rejects non-hour-aligned end (HTTP 422).

        End must land on a resolution boundary; midnight of the next day
        covers all 24 hourly slots without tripping validation.
        """
        mock_system.get_prices.return_value = MarketPrices.from_dict(make_price_data())
        _run("prices")
        kwargs = mock_system.get_prices.call_args.kwargs
        start, end = kwargs["start"], kwargs["end"]
        assert (end.hour, end.minute, end.second, end.microsecond) == (0, 0, 0, 0)
        assert (end - start) == datetime.timedelta(days=1)

    def test_shows_enwg14a_column_when_modul1_active(
        self, mock_system, capsys
    ) -> None:
        mock_system.get_prices.return_value = MarketPrices.from_dict(make_price_data())
        _run("prices")
        out = capsys.readouterr().out
        assert "§14a" in out
        # fixture slot 1 carries enwg14aGridFeeWithVat=0.02261
        assert "0.0226" in out

    def test_hides_enwg14a_column_when_modul1_absent(
        self, mock_system, capsys
    ) -> None:
        data = make_price_data()
        for slot in data["timeseries"].values():
            slot["enwg14aGridFee"] = None
            slot["enwg14aGridFeeWithVat"] = None
        mock_system.get_prices.return_value = MarketPrices.from_dict(data)
        _run("prices")
        out = capsys.readouterr().out
        assert "§14a" not in out


# ---------------------------------------------------------------------------
# ev
# ---------------------------------------------------------------------------


class TestCmdEv:
    def test_prints_no_chargers_when_empty(self, mock_system, capsys) -> None:
        mock_system.get_ev_chargers.return_value = []
        _run("ev")
        assert "No EV chargers" in capsys.readouterr().out

    def _ev_mock(self, ev_id: str = FAKE_EV_ID) -> MagicMock:
        """Return a fully-stubbed EV charger mock."""
        ev = MagicMock()
        ev.id.return_value = ev_id
        ev.name.return_value = "My Car"
        ev.manufacturer.return_value = "Volkswagen"
        ev.model.return_value = "Id.4"
        ev.capacity_wh.return_value = 77000.0
        ev.assigned_charger_id.return_value = "charger-001"
        ev.charging_mode.return_value = ChargingMode.SMART_CHARGE
        ev.current_soc.return_value = 80.0
        ev.target_soc.return_value = 80.0
        ev.default_soc.return_value = 35.0
        ev.primary_schedule_days.return_value = []
        ev.updated_at.return_value = "2026-02-28T07:35:39.367Z"
        return ev

    def test_prints_charger_id_name_mode_soc(self, mock_system, capsys) -> None:
        mock_system.get_ev_chargers.return_value = [self._ev_mock()]
        _run("ev")
        out = capsys.readouterr().out
        assert FAKE_EV_ID in out
        assert "My Car" in out
        assert "SMART_CHARGE" in out
        assert "80%" in out

    def test_shows_dash_when_no_soc(self, mock_system, capsys) -> None:
        ev = self._ev_mock()
        ev.name.return_value = None
        ev.charging_mode.return_value = ChargingMode.SOLAR_CHARGE
        ev.current_soc.return_value = None
        mock_system.get_ev_chargers.return_value = [ev]
        _run("ev")
        assert "—" in capsys.readouterr().out

    def test_charger_shows_wallbox_name_when_available(
        self, mock_system, capsys
    ) -> None:
        """Cross-endpoint lookup: charger_id resolves to wallbox name."""
        ev = self._ev_mock()
        ev.assigned_charger_id.return_value = "wb-0001"
        mock_system.get_ev_chargers.return_value = [ev]
        wallbox_payload = {
            "id": "wb-0001",
            "name": "Garage Wallbox",
            "assignedEvId": FAKE_EV_ID,
        }
        mock_system.get_wallboxes.return_value = [Wallbox.from_dict(wallbox_payload)]
        _run("ev")
        out = capsys.readouterr().out
        assert "Garage Wallbox" in out
        assert "wb-0001" in out


# ---------------------------------------------------------------------------
# ev-modes
# ---------------------------------------------------------------------------


class TestCmdEvModes:
    def test_prints_enabled_modes(self, mock_system, capsys) -> None:
        mock_system.get_displayed_ev_charging_modes.return_value = [
            ChargingMode.SMART_CHARGE,
            ChargingMode.SOLAR_CHARGE,
        ]
        _run("ev-modes")
        out = capsys.readouterr().out
        assert "SMART_CHARGE" in out
        assert "SOLAR_CHARGE" in out

    def test_prints_no_modes_when_empty(self, mock_system, capsys) -> None:
        mock_system.get_displayed_ev_charging_modes.return_value = []
        _run("ev-modes")
        assert "No EV charging modes" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# set-ev-mode
# ---------------------------------------------------------------------------


class TestCmdSetEvMode:
    def test_sets_mode_on_first_charger_by_default(self, mock_system, capsys) -> None:
        ev = make_ev_charger_mock()
        mock_system.get_ev_chargers.return_value = [ev]
        _run("set-ev-mode", "SOLAR_CHARGE")
        ev.set_charging_mode.assert_called_once_with(ChargingMode.SOLAR_CHARGE)
        assert "SOLAR_CHARGE" in capsys.readouterr().out

    def test_selects_charger_by_id(self, mock_system, capsys) -> None:
        ev1 = make_ev_charger_mock("ev-aaa")
        ev2 = make_ev_charger_mock("ev-bbb")
        mock_system.get_ev_chargers.return_value = [ev1, ev2]
        _run("set-ev-mode", "QUICK_CHARGE", "--ev", "ev-bbb")
        ev1.set_charging_mode.assert_not_called()
        ev2.set_charging_mode.assert_called_once_with(ChargingMode.QUICK_CHARGE)

    def test_exits_when_charger_id_not_found(self, mock_system) -> None:
        mock_system.get_ev_chargers.return_value = [make_ev_charger_mock("ev-aaa")]
        with pytest.raises(SystemExit):
            _run("set-ev-mode", "SMART_CHARGE", "--ev", "ev-xxx")

    def test_exits_when_no_chargers(self, mock_system) -> None:
        mock_system.get_ev_chargers.return_value = []
        with pytest.raises(SystemExit):
            _run("set-ev-mode", "SMART_CHARGE")

    def test_mode_missing_at_site_is_rejected_with_available_list(
        self, mock_system
    ) -> None:
        mock_system.get_displayed_ev_charging_modes.return_value = [
            ChargingMode.PROGRAM_CHARGE,
            ChargingMode.SOLAR_CHARGE,
        ]
        ev = make_ev_charger_mock()
        mock_system.get_ev_chargers.return_value = [ev]
        with pytest.raises(SystemExit) as exc:
            _run("set-ev-mode", "SMART_CHARGE")
        msg = str(exc.value)
        assert "not available at this site" in msg
        assert "PROGRAM_CHARGE" in msg
        ev.set_charging_mode.assert_not_called()

    def test_site_specific_mode_is_accepted(self, mock_system, capsys) -> None:
        mock_system.get_displayed_ev_charging_modes.return_value = [
            ChargingMode("FUTURE_CHARGE")
        ]
        ev = make_ev_charger_mock()
        mock_system.get_ev_chargers.return_value = [ev]
        _run("set-ev-mode", "future_charge")
        ev.set_charging_mode.assert_called_once_with(ChargingMode("FUTURE_CHARGE"))
        assert "FUTURE_CHARGE" in capsys.readouterr().out

    def test_multi_ev_without_flag_exits_with_listing(
        self, mock_system, capsys
    ) -> None:
        """Fail-fast so a caller cannot silently steer the wrong vehicle."""
        ev1, ev2 = make_two_ambiguous_evs()
        # This test additionally checks that manufacturer/model labels
        # surface in the listing, so populate them on top of the default.
        ev1.manufacturer.return_value = "Volkswagen"
        ev1.model.return_value = "Id.4"
        ev2.manufacturer.return_value = "Tesla"
        ev2.model.return_value = "Model 3"
        mock_system.get_ev_chargers.return_value = [ev1, ev2]
        with pytest.raises(SystemExit) as exc:
            _run("set-ev-mode", "SMART_CHARGE")
        msg = str(exc.value)
        assert "multiple EV chargers" in msg
        assert "--ev" in msg
        assert "ev-aaa" in msg
        assert "ev-bbb" in msg
        ev1.set_charging_mode.assert_not_called()
        ev2.set_charging_mode.assert_not_called()

    def test_all_evs_flag_applies_to_every_charger(self, mock_system, capsys) -> None:
        ev1 = make_ev_charger_mock("ev-aaa")
        ev2 = make_ev_charger_mock("ev-bbb")
        mock_system.get_ev_chargers.return_value = [ev1, ev2]
        _run("set-ev-mode", "SOLAR_CHARGE", "--all-evs")
        ev1.set_charging_mode.assert_called_once_with(ChargingMode.SOLAR_CHARGE)
        ev2.set_charging_mode.assert_called_once_with(ChargingMode.SOLAR_CHARGE)
        out = capsys.readouterr().out
        assert "ev-aaa" in out
        assert "ev-bbb" in out


# ---------------------------------------------------------------------------
# set-ev-target-soc
# ---------------------------------------------------------------------------


class TestCmdSetEvTargetSoc:
    def test_sets_target_soc_on_first_charger(self, mock_system, capsys) -> None:
        ev = make_ev_charger_mock()
        mock_system.get_ev_chargers.return_value = [ev]
        _run("set-ev-target-soc", "90")
        ev.set_target_soc.assert_called_once_with(90.0)
        assert "90%" in capsys.readouterr().out

    def test_selects_charger_by_id(self, mock_system) -> None:
        ev1 = make_ev_charger_mock("ev-aaa")
        ev2 = make_ev_charger_mock("ev-bbb")
        mock_system.get_ev_chargers.return_value = [ev1, ev2]
        _run("set-ev-target-soc", "80", "--ev", "ev-bbb")
        ev1.set_target_soc.assert_not_called()
        ev2.set_target_soc.assert_called_once_with(80.0)

    def test_exits_on_invalid_soc_value(self, mock_system) -> None:
        mock_system.get_ev_chargers.return_value = [make_ev_charger_mock()]
        with pytest.raises(SystemExit):
            _run("set-ev-target-soc", "not-a-number")

    def test_exits_on_out_of_range_soc(self, mock_system) -> None:
        mock_system.get_ev_chargers.return_value = [make_ev_charger_mock()]
        with pytest.raises(SystemExit):
            _run("set-ev-target-soc", "110")

    def test_exits_when_no_chargers(self, mock_system) -> None:
        mock_system.get_ev_chargers.return_value = []
        with pytest.raises(SystemExit):
            _run("set-ev-target-soc", "80")

    def test_multi_ev_without_flag_exits(self, mock_system) -> None:
        ev1, ev2 = make_two_ambiguous_evs()
        mock_system.get_ev_chargers.return_value = [ev1, ev2]
        with pytest.raises(SystemExit):
            _run("set-ev-target-soc", "80")
        ev1.set_target_soc.assert_not_called()
        ev2.set_target_soc.assert_not_called()

    def test_all_evs_flag_applies_to_every_charger(self, mock_system) -> None:
        ev1 = make_ev_charger_mock("ev-aaa")
        ev2 = make_ev_charger_mock("ev-bbb")
        mock_system.get_ev_chargers.return_value = [ev1, ev2]
        _run("set-ev-target-soc", "75", "--all-evs")
        ev1.set_target_soc.assert_called_once_with(75.0)
        ev2.set_target_soc.assert_called_once_with(75.0)


# ---------------------------------------------------------------------------
# set-ev-departure
# ---------------------------------------------------------------------------


class TestCmdSetEvDeparture:
    def test_sets_departure_on_first_charger(self, mock_system, capsys) -> None:
        ev = make_ev_charger_mock()
        mock_system.get_ev_chargers.return_value = [ev]
        _run("set-ev-departure", "07:30")
        ev.set_primary_departure_time.assert_called_once_with("07:30")
        assert "07:30" in capsys.readouterr().out

    def test_selects_charger_by_id(self, mock_system) -> None:
        ev1 = make_ev_charger_mock("ev-aaa")
        ev2 = make_ev_charger_mock("ev-bbb")
        mock_system.get_ev_chargers.return_value = [ev1, ev2]
        _run("set-ev-departure", "06:00", "--ev", "ev-bbb")
        ev1.set_primary_departure_time.assert_not_called()
        ev2.set_primary_departure_time.assert_called_once_with("06:00")

    def test_exits_when_no_chargers(self, mock_system) -> None:
        mock_system.get_ev_chargers.return_value = []
        with pytest.raises(SystemExit):
            _run("set-ev-departure", "07:30")

    def test_multi_ev_without_flag_exits(self, mock_system) -> None:
        ev1, ev2 = make_two_ambiguous_evs()
        mock_system.get_ev_chargers.return_value = [ev1, ev2]
        with pytest.raises(SystemExit):
            _run("set-ev-departure", "07:30")
        ev1.set_primary_departure_time.assert_not_called()
        ev2.set_primary_departure_time.assert_not_called()

    def test_all_evs_flag_applies_to_every_charger(self, mock_system) -> None:
        ev1 = make_ev_charger_mock("ev-aaa")
        ev2 = make_ev_charger_mock("ev-bbb")
        mock_system.get_ev_chargers.return_value = [ev1, ev2]
        _run("set-ev-departure", "06:00", "--all-evs")
        ev1.set_primary_departure_time.assert_called_once_with("06:00")
        ev2.set_primary_departure_time.assert_called_once_with("06:00")


# ---------------------------------------------------------------------------
# ev-sessions
# ---------------------------------------------------------------------------


class TestCmdEvSessions:
    def _active_session_mock(self) -> MagicMock:
        from onekommafive.models import ActiveChargingSession

        return ActiveChargingSession.from_dict(
            {
                "sessionId": "s-1",
                "updatedAt": "2026-06-15T12:05:00Z",
                "ev": {"id": FAKE_EV_ID, "displayName": "Example EV"},
                "evCharger": {"id": "wb-1", "displayName": "Example Wallbox"},
                "chargingMode": "QUICK_CHARGE",
                "phase": {
                    "plugState": "PLUGGED_IN",
                    "chargingState": "CHARGING",
                    "powerSource": "GRID",
                },
                "soc": {"currentPercent": 70, "currentPercentSource": "MEASURED"},
                "metrics": {
                    "power": {"value": 11.0, "unit": "kW"},
                    "energyDelivered": {"value": 0, "unit": "kWh"},
                    "durationMinutes": 0,
                },
                "plan": None,
                "estimatedReach": {
                    "targetSocPercent": 100,
                    "reachAt": "2026-06-15T18:00:00Z",
                },
            }
        )

    def test_prints_empty_when_no_active_sessions(self, mock_system, capsys) -> None:
        mock_system.get_active_ev_charging_sessions.return_value = []
        _run("ev-sessions")
        out = capsys.readouterr().out
        assert "No active charging sessions." in out

    def test_prints_populated_session_details(self, mock_system, capsys) -> None:
        mock_system.get_active_ev_charging_sessions.return_value = [
            self._active_session_mock()
        ]
        _run("ev-sessions")
        out = capsys.readouterr().out
        assert "s-1" in out
        assert "Example EV" in out
        assert "Example Wallbox" in out
        assert "QUICK_CHARGE" in out
        assert "PLUGGED_IN" in out
        assert "70%" in out
        assert "11.000 kW" in out
        assert "100%" in out


# ---------------------------------------------------------------------------
# ev-sessions-month
# ---------------------------------------------------------------------------


class TestCmdEvSessionsMonth:
    def _month_result_mock(self) -> MagicMock:
        from onekommafive.models import ChargingSessionsForMonth

        return ChargingSessionsForMonth.from_dict(
            {
                "ev": {"id": FAKE_EV_ID, "displayName": "Example EV"},
                "month": "2026-06-01T00:00:00+02:00",
                "summary": {
                    "energyDelivered": {"value": 16.0, "unit": "kWh"},
                    "totalCost": {"amount": "2.55", "currency": "EUR"},
                },
                "sessions": [
                    {
                        "sessionId": "s-42",
                        "status": "COMPLETED",
                        "startedAt": "2026-06-15T12:00:00Z",
                        "endedAt": "2026-06-15T18:00:00Z",
                        "summary": {
                            "energyDelivered": {"value": 15.0, "unit": "kWh"},
                            "totalCost": {"amount": "2.50", "currency": "EUR"},
                        },
                        "evCharger": {"id": "wb-1", "displayName": "Example Wallbox"},
                        "energy": {
                            "fromPv": {"value": 4.5, "unit": "kWh"},
                            "fromGrid": {"value": 9.0, "unit": "kWh"},
                            "fromBattery": {"value": 1.5, "unit": "kWh"},
                        },
                        "cost": {
                            "averageGridPrice": {
                                "price": {"amount": "0.26", "currency": "EUR"},
                                "unit": "kWh",
                            },
                            "averagePrice": {
                                "price": {"amount": "0.16", "currency": "EUR"},
                                "unit": "kWh",
                            },
                        },
                        "soc": {
                            "startPercent": 60,
                            "startPercentSource": "MEASURED",
                            "endPercent": 75,
                            "endPercentSource": "MEASURED",
                            "deltaPercent": 15,
                            "deltaPercentSource": "CALCULATED",
                        },
                        "assignedEvOnboardingType": "AUTOMATED",
                        "ratedCapacity": {"value": 80, "unit": "kWh"},
                        "dataQualityIssues": ["pv_direct_out_of_range"],
                    }
                ],
            }
        )

    def test_prints_monthly_total_and_session_details(
        self, mock_system, capsys
    ) -> None:
        ev = make_ev_charger_mock()
        ev.get_charging_sessions_for_month.return_value = self._month_result_mock()
        mock_system.get_ev_chargers.return_value = [ev]
        _run("ev-sessions-month", "2026-06")
        ev.get_charging_sessions_for_month.assert_called_once_with(
            datetime.date(2026, 6, 1)
        )
        out = capsys.readouterr().out
        assert "s-42" in out
        assert "COMPLETED" in out
        assert "16.00 kWh" in out
        assert "2.55 EUR" in out
        assert "15.00 kWh" in out
        assert "pv 4.50 kWh" in out
        assert "grid 9.00 kWh" in out
        assert "battery 1.50 kWh" in out
        assert "0.2600 EUR/kWh" in out
        assert "60%" in out and "75%" in out
        assert "pv_direct_out_of_range" in out

    def test_prints_empty_when_no_sessions(self, mock_system, capsys) -> None:
        from onekommafive.models import ChargingSessionsForMonth

        ev = make_ev_charger_mock()
        ev.get_charging_sessions_for_month.return_value = (
            ChargingSessionsForMonth.from_dict(
                {
                    "ev": {"id": FAKE_EV_ID, "displayName": "Example EV"},
                    "month": "2026-01-01T00:00:00+01:00",
                    "summary": {
                        "energyDelivered": {"value": 0, "unit": "kWh"},
                        "totalCost": {"amount": "0.00", "currency": "EUR"},
                    },
                    "sessions": [],
                }
            )
        )
        mock_system.get_ev_chargers.return_value = [ev]
        _run("ev-sessions-month", "2026-01")
        assert "No completed sessions" in capsys.readouterr().out

    def test_exits_on_invalid_month(self, mock_system) -> None:
        mock_system.get_ev_chargers.return_value = [make_ev_charger_mock()]
        with pytest.raises(SystemExit):
            _run("ev-sessions-month", "not-a-month")


# ---------------------------------------------------------------------------
# ev-summaries
# ---------------------------------------------------------------------------


class TestCmdEvSummaries:
    def test_prints_month_rows(self, mock_system, capsys) -> None:
        from onekommafive.models import EvChargingHistory

        ev = make_ev_charger_mock()
        ev.get_monthly_summaries.return_value = EvChargingHistory.from_dict(
            {
                "ev": {"id": FAKE_EV_ID, "displayName": "Example EV"},
                "years": [
                    {
                        "year": "2026-01-01T00:00:00+01:00",
                        "months": [
                            {
                                "month": "2026-06-01T00:00:00+02:00",
                                "summary": {
                                    "energyDelivered": {"value": 60.0, "unit": "kWh"},
                                    "totalCost": {
                                        "amount": "15.00",
                                        "currency": "EUR",
                                    },
                                },
                            },
                            {
                                "month": "2026-05-01T00:00:00+02:00",
                                "summary": {
                                    "energyDelivered": {"value": 100.0, "unit": "kWh"},
                                    "totalCost": {
                                        "amount": "20.00",
                                        "currency": "EUR",
                                    },
                                },
                            },
                        ],
                    }
                ],
            }
        )
        mock_system.get_ev_chargers.return_value = [ev]
        _run("ev-summaries")
        out = capsys.readouterr().out
        assert "2026-06-01T00:00:00+02:00" in out
        assert "60.00 kWh" in out
        assert "15.00 EUR" in out
        assert "2026-05-01T00:00:00+02:00" in out
        assert "100.00 kWh" in out

    def test_prints_empty_when_no_history(self, mock_system, capsys) -> None:
        from onekommafive.models import EvChargingHistory

        ev = make_ev_charger_mock()
        ev.get_monthly_summaries.return_value = EvChargingHistory.from_dict(
            {"ev": {"id": FAKE_EV_ID, "displayName": "Example EV"}, "years": []}
        )
        mock_system.get_ev_chargers.return_value = [ev]
        _run("ev-summaries")
        assert "No monthly summaries" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# ev-diagnose
# ---------------------------------------------------------------------------


class TestCmdEvDiagnose:
    def _ev_mock(
        self,
        ev_id: str = FAKE_EV_ID,
        supported: bool | None = True,
    ) -> MagicMock:
        ev = MagicMock()
        ev.id.return_value = ev_id
        ev.name.return_value = "Example EV"
        ev.manufacturer.return_value = "ACME"
        ev.model.return_value = "Model X"
        ev.gateway_id.return_value = (
            "SMARTCAR:11111111-2222-3333-4444-555555555555"
        )
        ev.data_source.return_value = "AUTOMATED"
        ev.ev_charging_sessions_supported.return_value = supported
        ev.latest_soc.return_value = 70.0
        ev.latest_soc_timestamp.return_value = "2026-06-15T12:00:00Z"
        ev.assigned_charger_id.return_value = "cccccccc-0000-0000-0000-000000000001"
        return ev

    def test_prints_masked_ids_only(self, mock_system, capsys) -> None:
        ev = self._ev_mock()
        mock_system.get_ev_chargers.return_value = [ev]
        mock_system.get_wallboxes.return_value = []
        _run("ev-diagnose")
        out = capsys.readouterr().out
        # Full UUIDs must not appear
        assert FAKE_EV_ID not in out
        assert "11111111-2222-3333-4444-555555555555" not in out
        assert "cccccccc-0000-0000-0000-000000000001" not in out
        # Gateway kind stays visible so the reader sees the shape
        assert "SMARTCAR:" in out
        # Diagnostics fields present
        assert "AUTOMATED" in out
        assert "True" in out
        assert "70%" in out

    def test_reports_none_when_flag_absent(self, mock_system, capsys) -> None:
        ev = self._ev_mock(supported=None)
        mock_system.get_ev_chargers.return_value = [ev]
        mock_system.get_wallboxes.return_value = []
        _run("ev-diagnose")
        assert "None (field absent)" in capsys.readouterr().out

    def test_prints_wallbox_section(self, mock_system, capsys) -> None:
        mock_system.get_ev_chargers.return_value = [self._ev_mock()]
        mock_system.get_wallboxes.return_value = [
            Wallbox.from_dict(
                {
                    "id": "wb-0001-4321",
                    "name": "Garage",
                    "assignedEvId": FAKE_EV_ID,
                }
            )
        ]
        _run("ev-diagnose")
        out = capsys.readouterr().out
        assert "Wallbox" in out
        assert "Garage" in out
        # wallbox id and assigned-ev id are both masked
        assert "wb-0001-4321" not in out
        assert FAKE_EV_ID not in out

    def test_reports_empty_system(self, mock_system, capsys) -> None:
        mock_system.get_ev_chargers.return_value = []
        mock_system.get_wallboxes.return_value = []
        _run("ev-diagnose")
        out = capsys.readouterr().out
        assert "No EV chargers" in out
        assert "No wallboxes" in out


# ---------------------------------------------------------------------------
# ems
# ---------------------------------------------------------------------------


class TestCmdEms:
    def test_prints_auto_mode(self, mock_system, capsys) -> None:
        mock_system.get_ems_settings.return_value = EmsSettings.from_dict(
            make_ems_settings_data(override=False)
        )
        _run("ems")
        assert "AUTO" in capsys.readouterr().out

    def test_prints_manual_override(self, mock_system, capsys) -> None:
        mock_system.get_ems_settings.return_value = EmsSettings.from_dict(
            make_ems_settings_data(override=True)
        )
        _run("ems")
        assert "MANUAL OVERRIDE" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# set-ems
# ---------------------------------------------------------------------------


class TestCmdSetEms:
    def test_enables_auto(self, mock_system, capsys) -> None:
        _run("set-ems", "auto")
        mock_system.set_ems_mode.assert_called_once_with(auto=True)
        assert "AUTO" in capsys.readouterr().out

    def test_enables_manual(self, mock_system, capsys) -> None:
        _run("set-ems", "manual")
        mock_system.set_ems_mode.assert_called_once_with(auto=False)
        assert "MANUAL OVERRIDE" in capsys.readouterr().out

    def test_invalid_mode_rejected_by_argparse(self, mock_system) -> None:
        with pytest.raises(SystemExit):
            _run("set-ems", "turbo")


# ---------------------------------------------------------------------------
# savings
# ---------------------------------------------------------------------------


class TestCmdSavings:
    def test_prints_savings_value(self, mock_system, capsys) -> None:
        mock_system.get_energy_savings.return_value = HeartbeatSavings.from_dict(
            make_energy_savings_data(value=175.42)
        )
        _run("savings", "--from", "2026-07-01", "--to", "2026-07-31")
        out = capsys.readouterr().out
        assert "175.42" in out
        assert "2026-07-01" in out
        assert "2026-07-31" in out

    def test_default_window_labeled(self, mock_system, capsys) -> None:
        mock_system.get_energy_savings.return_value = HeartbeatSavings.from_dict(
            make_energy_savings_data()
        )
        _run("savings")
        out = capsys.readouterr().out
        assert "API default" in out
        assert "39.39" in out

    def test_missing_value_prints_dash(self, mock_system, capsys) -> None:
        mock_system.get_energy_savings.return_value = HeartbeatSavings.from_dict(
            make_energy_savings_data(value=None)
        )
        _run("savings")
        assert "—" in capsys.readouterr().out

    def test_invalid_date_rejected(self, mock_system) -> None:
        with pytest.raises(SystemExit):
            _run("savings", "--from", "not-a-date")


# ---------------------------------------------------------------------------
# price-config
# ---------------------------------------------------------------------------


class TestCmdPriceConfig:
    def test_prints_all_prices(self, mock_system, capsys) -> None:
        mock_system.get_price_customizations.return_value = (
            PriceCustomizations.from_dict(make_price_customizations_data())
        )
        _run("price-config")
        out = capsys.readouterr().out
        assert "0.3039" in out
        assert "0.2740" in out
        assert "13.90" in out


# ---------------------------------------------------------------------------
# comparison-price
# ---------------------------------------------------------------------------


class TestCmdComparisonPrice:
    def test_prints_price(self, mock_system, capsys) -> None:
        mock_system.get_comparison_price.return_value = ComparisonPrice.from_dict(
            make_comparison_price_data()
        )
        _run("comparison-price")
        assert "0.2740" in capsys.readouterr().out

    def test_prints_dash_when_missing(self, mock_system, capsys) -> None:
        mock_system.get_comparison_price.return_value = ComparisonPrice.from_dict({})
        _run("comparison-price")
        assert "—" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# price-guarantee
# ---------------------------------------------------------------------------


class TestCmdPriceGuarantee:
    def test_uses_explicit_customer_id(self, mock_system, capsys) -> None:
        mock_system.get_price_guarantee.return_value = PriceGuarantee.from_dict(
            make_price_guarantee_data()
        )
        _run("price-guarantee", "--customer-id", "cust-explicit")
        mock_system.get_price_guarantee.assert_called_once_with("cust-explicit")
        out = capsys.readouterr().out
        assert "12" in out
        assert "ct/kWh" in out
        assert "DE_PRICE_GUARANTEE_V2" in out

    def test_falls_back_to_details_customer_id(self, mock_system, capsys) -> None:
        details = MagicMock()
        details.customer_id = "cust-from-details"
        mock_system.get_details.return_value = details
        mock_system.get_price_guarantee.return_value = PriceGuarantee.from_dict(
            make_price_guarantee_data()
        )
        _run("price-guarantee")
        mock_system.get_price_guarantee.assert_called_once_with("cust-from-details")

    def test_exits_when_no_customer_id_available(self, mock_system) -> None:
        details = MagicMock()
        details.customer_id = None
        mock_system.get_details.return_value = details
        with pytest.raises(SystemExit):
            _run("price-guarantee")


# ---------------------------------------------------------------------------
# wallboxes
# ---------------------------------------------------------------------------


class TestCmdWallboxes:
    def test_prints_wallbox_info(self, mock_system, capsys) -> None:
        mock_system.get_wallboxes.return_value = [
            Wallbox.from_dict(w) for w in make_wallboxes_data()
        ]
        _run("wallboxes")
        out = capsys.readouterr().out
        assert "Wallbox" in out
        assert "wb-0001" in out
        assert FAKE_EV_ID in out

    def test_prints_empty_message(self, mock_system, capsys) -> None:
        mock_system.get_wallboxes.return_value = []
        _run("wallboxes")
        assert "No wallboxes" in capsys.readouterr().out

    def test_enriches_from_status_and_assets_when_names_match(
        self, mock_system, capsys
    ) -> None:
        """Multi-wallbox parity with the HA integration: name-match against
        /status-and-assets brings in manufacturer/model/firmware/connection."""
        mock_system.get_wallboxes.return_value = [
            Wallbox.from_dict(w) for w in make_wallboxes_data()
        ]
        status_payload = {
            "status": "CONNECTED",
            "assets": [
                {
                    "id": "asset-1",
                    "type": "EV_CHARGER",
                    "name": "Wallbox",
                    "manufacturer": "go-e",
                    "model": "HOMEfix 11kW",
                    "firmware": "057.5",
                    "connectionStatus": {"status": "CONNECTED"},
                },
            ],
        }
        mock_system.get_status_and_assets.return_value = SiteStatus.from_dict(
            status_payload
        )
        _run("wallboxes")
        out = capsys.readouterr().out
        assert "go-e" in out
        assert "HOMEfix 11kW" in out
        assert "057.5" in out
        assert "CONNECTED" in out

    def test_survives_request_error_from_enrichment_call(
        self, mock_system, capsys
    ) -> None:
        """The enrichment call is best-effort: a RequestError must not
        break the primary wallbox listing."""
        mock_system.get_wallboxes.return_value = [
            Wallbox.from_dict(w) for w in make_wallboxes_data()
        ]
        mock_system.get_status_and_assets.side_effect = RequestError("boom")
        _run("wallboxes")
        out = capsys.readouterr().out
        assert "Wallbox" in out
        assert "wb-0001" in out
        # Enrichment lines are absent because the call failed
        assert "Manufacturer" not in out


# ---------------------------------------------------------------------------
# smart-meter
# ---------------------------------------------------------------------------


class TestCmdSmartMeter:
    def test_prints_flattened_fields(self, mock_system, capsys) -> None:
        mock_system.get_smart_meter.return_value = SmartMeter.from_dict(
            make_smart_meter_data()
        )
        _run("smart-meter")
        out = capsys.readouterr().out
        assert "10YDE-RWENET---I" in out
        assert "9900000000009" in out
        assert "0.0159" in out


# ---------------------------------------------------------------------------
# monthly-trading
# ---------------------------------------------------------------------------


class TestCmdMonthlyTrading:
    def test_prints_value(self, mock_system, capsys) -> None:
        mock_system.get_monthly_trading_savings.return_value = (
            MonthlyTradingSavings.from_dict(make_monthly_trading_savings_data())
        )
        _run("monthly-trading")
        assert "12.83" in capsys.readouterr().out

    def test_prints_dash_when_missing(self, mock_system, capsys) -> None:
        mock_system.get_monthly_trading_savings.return_value = (
            MonthlyTradingSavings.from_dict({})
        )
        _run("monthly-trading")
        assert "—" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# impact
# ---------------------------------------------------------------------------


class TestCmdImpact:
    def test_prints_co2_figures(self, mock_system, capsys) -> None:
        mock_system.get_impact_overview.return_value = ImpactOverview.from_dict(
            make_impact_overview_data()
        )
        _run("impact")
        out = capsys.readouterr().out
        assert "1,234" in out
        assert "kg" in out
        assert "50,000" in out or "50000" in out


# ---------------------------------------------------------------------------
# trader
# ---------------------------------------------------------------------------


class TestCmdTrader:
    def test_prints_savings_and_status(self, mock_system, capsys) -> None:
        mock_system.get_energy_trader.return_value = EnergyTrader.from_dict(
            make_energy_trader_data()
        )
        _run("trader")
        out = capsys.readouterr().out
        assert "ACTIVE" in out
        assert "1,500.75" in out
        assert "125.40" in out


# ---------------------------------------------------------------------------
# ai-summary
# ---------------------------------------------------------------------------


class TestCmdAiSummary:
    def test_1m_prints_all_metrics(self, mock_system, capsys) -> None:
        mock_system.get_heartbeat_ai_summary.return_value = (
            HeartbeatAiSummary.from_dict("1M", make_heartbeat_ai_summary_data("1M"))
        )
        _run("ai-summary")
        out = capsys.readouterr().out
        assert "1M" in out
        assert "73.0%" in out
        assert "30.41" in out
        assert "210.5" in out
        assert "22.50" in out  # peak_price_avoided_eur
        assert "37.68" in out  # peak_battery_charging_cost_eur
        assert "60.18" in out  # peak_grid_charging_cost_eur

    def test_defaults_to_1m_resolution(self, mock_system) -> None:
        mock_system.get_heartbeat_ai_summary.return_value = (
            HeartbeatAiSummary.from_dict("1M", make_heartbeat_ai_summary_data("1M"))
        )
        _run("ai-summary")
        mock_system.get_heartbeat_ai_summary.assert_called_once_with(resolution="1M")

    def test_1w_skips_missing_metrics(self, mock_system, capsys) -> None:
        mock_system.get_heartbeat_ai_summary.return_value = (
            HeartbeatAiSummary.from_dict("1W", make_heartbeat_ai_summary_data("1W"))
        )
        _run("ai-summary", "--resolution", "1W")
        out = capsys.readouterr().out
        assert "1W" in out
        assert "Self-suff" not in out
        assert "Earned" not in out
        assert "210.5" in out  # co2 still there

    def test_invalid_resolution_rejected(self, mock_system) -> None:
        with pytest.raises(SystemExit):
            _run("ai-summary", "--resolution", "1D")


# ---------------------------------------------------------------------------
# heartbeat-prices
# ---------------------------------------------------------------------------


class TestCmdHeartbeatPrices:
    def test_prints_all_five_window_columns_and_key_prices(
        self, mock_system, capsys
    ) -> None:
        mock_system.get_heartbeat_prices.return_value = HeartbeatPrices.from_dict(
            make_heartbeat_prices_data()
        )
        _run("heartbeat-prices")
        out = capsys.readouterr().out
        # All five window column headers
        for col in ("day", "week", "month", "half-y", "year"):
            assert col in out
        # Key year-window prices (regression protection for price attribution)
        assert "0.1825" in out  # heartbeat_price
        assert "0.2740" in out  # comparison_tariff
        assert "0.0803" in out  # feed_in_tariff
        assert "0.2699" in out  # grid buy price
        # Row labels
        assert "PV produced" in out
        assert "Heartbeat price" in out
        assert "Comparison tariff" in out

    def test_prints_implausibility_warning_when_flagged(
        self, mock_system, capsys
    ) -> None:
        mock_system.get_heartbeat_prices.return_value = HeartbeatPrices.from_dict(
            make_heartbeat_prices_data()
        )
        _run("heartbeat-prices")
        out = capsys.readouterr().out
        assert "Implausible" in out
        assert "half-y" in out
        assert "year" in out

    def test_omits_warning_when_no_flags(self, mock_system, capsys) -> None:
        # Build a fixture where nothing is flagged
        data = make_heartbeat_prices_data()
        for w in data.values():
            w["shouldReportImplausiblePvAndFeedIn"] = False
        mock_system.get_heartbeat_prices.return_value = HeartbeatPrices.from_dict(data)
        _run("heartbeat-prices")
        assert "Implausible" not in capsys.readouterr().out

    def test_prints_enwg14a_section_when_populated(self, mock_system, capsys) -> None:
        # Fixture: Modul 1 is set on `day`, Modul 3 on `month`.
        mock_system.get_heartbeat_prices.return_value = HeartbeatPrices.from_dict(
            make_heartbeat_prices_data()
        )
        _run("heartbeat-prices")
        out = capsys.readouterr().out
        assert "§14a EnWG" in out
        assert "Modul 1 total savings" in out
        assert "Modul 3 total savings" in out
        assert "§14a combined savings" in out
        assert "Comparison grid fee" in out
        assert "2.66" in out  # month module3_total_savings_eur
        assert "12.60" in out  # month enwg14a_total_savings_eur
        assert "0.0989" in out  # month comparison_grid_fee_eur_per_kwh

    def test_omits_enwg14a_section_for_non_participating_account(
        self, mock_system, capsys
    ) -> None:
        # Strip every §14a-related field so no window has a figure.
        data = make_heartbeat_prices_data()
        enwg_keys = (
            "module1ProvisioningDate",
            "module1ActiveDaysCount",
            "grossModule1SavingsPerYear",
            "grossModule1TotalSavings",
            "comparisonGridFee",
            "comparisonGridFeesTotal",
            "variableGridFee",
            "variableGridFeesTotal",
            "module3SavingsTotal",
            "enwg14aTotalSavings",
        )
        for w in data.values():
            for key in enwg_keys:
                w[key] = None
        mock_system.get_heartbeat_prices.return_value = HeartbeatPrices.from_dict(data)
        _run("heartbeat-prices")
        assert "§14a EnWG" not in capsys.readouterr().out


# ---------------------------------------------------------------------------
# details
# ---------------------------------------------------------------------------


class TestCmdDetails:
    def test_prints_key_fields(self, mock_system, capsys) -> None:
        mock_system.get_details.return_value = SystemDetails.from_dict(
            make_system_details_data()
        )
        _run("details")
        out = capsys.readouterr().out
        assert FAKE_SYSTEM_ID in out
        assert "My Home System" in out
        assert "GRIDX" in out
        assert "John Doe" in out
        assert "Musterstraße 1" in out
        assert "Example Installer" in out


# ---------------------------------------------------------------------------
# assets
# ---------------------------------------------------------------------------


class TestCmdAssets:
    def test_lists_all_asset_types(self, mock_system, capsys) -> None:
        mock_system.get_status_and_assets.return_value = SiteStatus.from_dict(
            make_status_and_assets_data()
        )
        _run("assets")
        out = capsys.readouterr().out
        for asset_type in ("HYBRID", "HEAT_PUMP", "METER", "EV_CHARGER"):
            assert asset_type in out
        assert "Sungrow" in out
        assert "192.0.2." in out  # network address

    def test_prints_no_assets_when_empty(self, mock_system, capsys) -> None:
        mock_system.get_status_and_assets.return_value = SiteStatus.from_dict(
            {"status": "CONNECTED", "assets": []}
        )
        _run("assets")
        assert "No assets" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# system-info
# ---------------------------------------------------------------------------


class TestCmdSystemInfo:
    def test_prints_availability_and_module(self, mock_system, capsys) -> None:
        mock_system.get_system_info.return_value = SiteSystemInfo.from_dict(
            make_system_info_data(
                availability="READY",
                enwg14a_module_value="module-1",
                enwg14a_module_valid_from="2025-09-19",
            )
        )
        _run("system-info")
        out = capsys.readouterr().out
        assert "READY" in out
        assert "module-1" in out
        assert "2025-09-19" in out

    def test_prints_em_dash_when_module_absent(self, mock_system, capsys) -> None:
        mock_system.get_system_info.return_value = SiteSystemInfo.from_dict(
            make_system_info_data(availability="READY")
        )
        _run("system-info")
        out = capsys.readouterr().out
        assert "READY" in out
        assert "§14a module:     —" in out


# ---------------------------------------------------------------------------
# features
# ---------------------------------------------------------------------------


class TestCmdFeatures:
    def test_uses_explicit_customer_id(self, mock_system, capsys) -> None:
        mock_system.get_active_features.return_value = [
            "DYNAMIC_TARIFF",
            "SMART_CHARGING",
        ]
        _run("features", "--customer-id", "cust-explicit")
        mock_system.get_active_features.assert_called_once_with("cust-explicit")
        out = capsys.readouterr().out
        assert "DYNAMIC_TARIFF" in out
        assert "SMART_CHARGING" in out

    def test_falls_back_to_details_customer_id(self, mock_system) -> None:
        details = MagicMock()
        details.customer_id = "cust-from-details"
        mock_system.get_details.return_value = details
        mock_system.get_active_features.return_value = make_active_features_data()[
            "features"
        ]
        _run("features")
        mock_system.get_active_features.assert_called_once_with("cust-from-details")

    def test_exits_when_no_customer_id_available(self, mock_system) -> None:
        details = MagicMock()
        details.customer_id = None
        mock_system.get_details.return_value = details
        with pytest.raises(SystemExit):
            _run("features")

    def test_prints_no_features_when_empty(self, mock_system, capsys) -> None:
        mock_system.get_active_features.return_value = []
        _run("features", "--customer-id", "cust-1")
        assert "No active features" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# weather
# ---------------------------------------------------------------------------


class TestCmdWeather:
    def test_prints_today_and_tomorrow(self, mock_system, capsys) -> None:
        mock_system.get_weather.return_value = WeatherData.from_dict(
            make_weather_data()
        )
        _run("weather")
        out = capsys.readouterr().out
        assert "Heute" in out
        assert "Morgen" in out
        assert "Heiter" in out  # symbol 2

    def test_forecasts_flag_prints_slots(self, mock_system, capsys) -> None:
        mock_system.get_weather.return_value = WeatherData.from_dict(
            make_weather_data()
        )
        _run("weather", "--forecasts")
        out = capsys.readouterr().out
        assert "Zeit" in out
        assert "2026-06-01 09:00" in out


# ---------------------------------------------------------------------------
# energy-today
# ---------------------------------------------------------------------------


class TestCmdEnergyToday:
    def test_prints_totals_and_timeseries(self, mock_system, capsys) -> None:
        mock_system.get_energy_today.return_value = EnergyData.from_dict(
            make_energy_data()
        )
        _run("energy-today")
        out = capsys.readouterr().out
        assert "30.76" in out  # PV produced kWh
        assert "6.48" in out  # savings EUR
        assert "2026-03-08T12:00Z" in out
        mock_system.get_energy_today.assert_called_once_with(resolution="1h")

    def test_passes_resolution_flag(self, mock_system) -> None:
        mock_system.get_energy_today.return_value = EnergyData.from_dict(
            make_energy_data()
        )
        _run("energy-today", "--resolution", "15m")
        mock_system.get_energy_today.assert_called_once_with(resolution="15m")


# ---------------------------------------------------------------------------
# energy-historical
# ---------------------------------------------------------------------------


class TestCmdEnergyHistorical:
    def test_passes_parsed_dates(self, mock_system) -> None:
        mock_system.get_energy_historical.return_value = EnergyData.from_dict(
            make_energy_data()
        )
        _run("energy-historical", "--from", "2026-03-08", "--to", "2026-03-08")
        mock_system.get_energy_historical.assert_called_once_with(
            from_date=datetime.date(2026, 3, 8),
            to_date=datetime.date(2026, 3, 8),
            resolution="1h",
        )

    def test_invalid_date_rejected(self, mock_system) -> None:
        with pytest.raises(SystemExit):
            _run("energy-historical", "--from", "not-a-date", "--to", "2026-03-08")


# ---------------------------------------------------------------------------
# optimizations
# ---------------------------------------------------------------------------


class TestCmdOptimizations:
    def test_default_range_is_today(self, mock_system, capsys) -> None:
        mock_system.get_optimizations.return_value = OptimizationEvents.from_dict(
            make_optimizations_data()
        )
        _run("optimizations")
        assert mock_system.get_optimizations.call_count == 1
        start, end = mock_system.get_optimizations.call_args.kwargs.values()
        assert start.hour == 0 and start.minute == 0
        assert end.hour == 23 and end.minute == 59
        assert start.date() == end.date()
        assert "Events:" in capsys.readouterr().out

    def test_prints_event_rows(self, mock_system, capsys) -> None:
        mock_system.get_optimizations.return_value = OptimizationEvents.from_dict(
            make_optimizations_data()
        )
        _run("optimizations", "--from", "2026-06-01", "--to", "2026-06-01")
        out = capsys.readouterr().out
        assert "BATTERY_CHARGE_FROM_GRID" in out
        assert "BATTERY_NO_DISCHARGE" in out

    def test_invalid_date_rejected(self, mock_system) -> None:
        with pytest.raises(SystemExit):
            _run("optimizations", "--from", "not-a-date")


# ---------------------------------------------------------------------------
# ai-decisions
# ---------------------------------------------------------------------------


class TestCmdAiDecisions:
    def test_prints_events(self, mock_system, capsys) -> None:
        mock_system.get_self_sufficiency_events.return_value = (
            SelfSufficiencyEvents.from_dict(make_self_sufficiency_events_data())
        )
        _run("ai-decisions")
        out = capsys.readouterr().out
        assert "BATTERY_DISCHARGE" in out
        assert "56%" in out

    def test_invalid_date_rejected(self, mock_system) -> None:
        with pytest.raises(SystemExit):
            _run("ai-decisions", "--from", "not-a-date")


# ---------------------------------------------------------------------------
# site-details
# ---------------------------------------------------------------------------


class TestCmdSiteDetails:
    def test_prints_ems_and_bidding_zone(self, mock_system, capsys) -> None:
        mock_system.get_site_details.return_value = SiteDetails.from_dict(
            make_site_details_data()
        )
        _run("site-details")
        out = capsys.readouterr().out
        assert "DE_LU" in out
        assert "TOU" in out
        assert "OPERATIONAL" in out
        assert "Hamburg" in out

    def test_prints_v0_1_41_and_v0_1_42_fields(self, mock_system, capsys) -> None:
        """Regression: fields mapped in v0.1.41 (customer, earliest_measurement,
        energy_trader_active, electricity_contract_active, impacted_by_enwg,
        emp_reference_id) and v0.1.42 (grid_connection_point_phases,
        max_current_per_phase_ampere) must all appear in the CLI output."""
        mock_system.get_site_details.return_value = SiteDetails.from_dict(
            make_site_details_data()
        )
        _run("site-details")
        out = capsys.readouterr().out
        # v0.1.41 fields
        assert "John Doe" in out  # embedded customer
        assert "2025-01-24" in out  # earliest_measurement
        assert "Energy trading:" in out
        assert "Electricity ctr" in out
        assert "§14a EnWG" in out
        assert "emp-ref-0001" in out
        # v0.1.42 fields
        assert "Grid phases:" in out
        assert "3" in out
        assert "63 A" in out


# ---------------------------------------------------------------------------
# customer
# ---------------------------------------------------------------------------


class TestCmdCustomer:
    def test_uses_explicit_customer_id_and_prints_fields(
        self, mock_system, capsys
    ) -> None:
        mock_system.get_customer.return_value = Customer.from_dict(make_customer_data())
        _run("customer", "--customer-id", "cust-0001")
        mock_system.get_customer.assert_called_once_with("cust-0001")
        out = capsys.readouterr().out
        assert "John Doe" in out
        assert "user@example.com" in out
        assert "1KOMMA5° Example" in out

    def test_falls_back_via_shared_helper(self, mock_system) -> None:
        details = MagicMock()
        details.customer_id = "cust-from-details"
        mock_system.get_details.return_value = details
        mock_system.get_customer.return_value = Customer.from_dict(make_customer_data())
        _run("customer")
        mock_system.get_customer.assert_called_once_with("cust-from-details")


# ---------------------------------------------------------------------------
# subscriptions
# ---------------------------------------------------------------------------


class TestCmdSubscriptions:
    def test_prints_all_types_and_total_monthly(self, mock_system, capsys) -> None:
        mock_system.get_subscriptions.return_value = SubscriptionsList.from_dict(
            make_subscriptions_data()
        )
        _run("subscriptions", "--customer-id", "cust-0001")
        out = capsys.readouterr().out
        for t in ("DYNAMIC_PULSE", "SMART_METER", "HEARTBEAT", "ENERGY_TRADER"):
            assert t in out
        assert "14.99" in out
        assert "Total monthly" in out

    def test_uses_explicit_customer_id(self, mock_system) -> None:
        mock_system.get_subscriptions.return_value = SubscriptionsList.from_dict(
            make_subscriptions_data()
        )
        _run("subscriptions", "--customer-id", "cust-explicit")
        mock_system.get_subscriptions.assert_called_once_with("cust-explicit")

    def test_falls_back_via_shared_helper(self, mock_system) -> None:
        details = MagicMock()
        details.customer_id = "cust-from-details"
        mock_system.get_details.return_value = details
        mock_system.get_subscriptions.return_value = SubscriptionsList.from_dict(
            make_subscriptions_data()
        )
        _run("subscriptions")
        mock_system.get_subscriptions.assert_called_once_with("cust-from-details")

    def test_prints_dash_for_null_price(self, mock_system, capsys) -> None:
        mock_system.get_subscriptions.return_value = SubscriptionsList.from_dict(
            make_subscriptions_data()
        )
        _run("subscriptions", "--customer-id", "cust-0001")
        out = capsys.readouterr().out
        # SMART_METER row has null price — must render as em-dash, not 0.00 €
        smart_meter_line = next(
            line for line in out.splitlines() if "SMART_METER" in line
        )
        assert "—" in smart_meter_line
        assert "0.00" not in smart_meter_line

    def test_prints_price_guarantee_line_for_dynamic_pulse(
        self, mock_system, capsys
    ) -> None:
        mock_system.get_subscriptions.return_value = SubscriptionsList.from_dict(
            make_subscriptions_data()
        )
        _run("subscriptions", "--customer-id", "cust-0001")
        out = capsys.readouterr().out
        assert "12 ct/kWh" in out
        assert "DE_PRICE_GUARANTEE_V2" in out

    def test_prints_current_agreed_terms(self, mock_system, capsys) -> None:
        mock_system.get_subscriptions.return_value = SubscriptionsList.from_dict(
            make_subscriptions_data()
        )
        _run("subscriptions", "--customer-id", "cust-0001")
        out = capsys.readouterr().out
        line = next(
            ln
            for ln in out.splitlines()
            if ln.strip().startswith("DYNAMIC_PULSE") and "rev 1" in ln
        )
        assert "0.00 EUR" in line
        assert "since 2025-01-23" in line


# ---------------------------------------------------------------------------
# notifications
# ---------------------------------------------------------------------------


class TestCmdNotifications:
    def test_prints_title_and_body(self, mock_system, capsys) -> None:
        mock_system.get_notifications.return_value = NotificationsList.from_dict(
            make_notifications_data()
        )
        _run("notifications")
        out = capsys.readouterr().out
        assert "ENERGY_MARKET_UPPER_TARGET_REACHED" in out
        assert "Energiepreise steigen" in out

    def test_prints_count_when_empty(self, mock_system, capsys) -> None:
        mock_system.get_notifications.return_value = NotificationsList.from_dict(
            {"data": []}
        )
        _run("notifications")
        assert "Count:   0" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# notification-settings
# ---------------------------------------------------------------------------


class TestCmdNotificationSettings:
    def test_prints_categories_and_channels(self, mock_system, capsys) -> None:
        mock_system.get_notification_settings.return_value = (
            NotificationSettings.from_dict(make_notification_settings_data())
        )
        _run("notification-settings")
        out = capsys.readouterr().out
        assert "CO2_IMPACT" in out
        assert "not subscribed" in out
        assert "BROADCAST_NEW_ELECTRICITY_PRICES" in out
        assert "app" in out


# ---------------------------------------------------------------------------
# versions
# ---------------------------------------------------------------------------


class TestCmdVersions:
    def test_prints_both_channels(self, capsys) -> None:
        client = MagicMock()
        client.get_supported_versions.return_value = SupportedVersions.from_dict(
            make_supported_versions_data()
        )
        with patch("onekommafive.cli._client", return_value=client):
            _run("versions")
        out = capsys.readouterr().out
        assert "b2b" in out
        assert "b2c" in out
        assert "1.10.0" in out
        assert "1.73.0" in out


# ---------------------------------------------------------------------------
# me
# ---------------------------------------------------------------------------


class TestCmdMe:
    def test_prints_profile_and_connected_systems(self, capsys) -> None:
        client = MagicMock()
        client.get_user.return_value = User.from_dict(make_user_data())
        with patch("onekommafive.cli._client", return_value=client):
            _run("me")
        out = capsys.readouterr().out
        # Profile fields
        assert FAKE_USER_ID in out
        assert "John Doe" in out
        assert "user@example.com" in out
        assert "ACTIVE" in out
        assert "auth0|abcdef1234567890" in out
        # Connected systems (2 entries in fixture)
        assert "Connected systems (2)" in out
        assert "My Home System" in out
        assert "Musterstraße 1" in out  # via _format_address
        assert "Demo System" in out
        assert "Trogen" in out

    def test_omits_phone_when_null(self, capsys) -> None:
        client = MagicMock()
        client.get_user.return_value = User.from_dict(make_user_data())
        with patch("onekommafive.cli._client", return_value=client):
            _run("me")
        assert "Phone:" not in capsys.readouterr().out


# ---------------------------------------------------------------------------
# Missing credentials
# ---------------------------------------------------------------------------


class TestMissingCredentials:
    def test_exits_when_env_vars_absent(self, monkeypatch) -> None:
        monkeypatch.delenv("ONEKOMMAFIVE_USERNAME", raising=False)
        monkeypatch.delenv("ONEKOMMAFIVE_PASSWORD", raising=False)
        with pytest.raises(SystemExit):
            _run("live")
