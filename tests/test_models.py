"""Tests for :mod:`onekommafive.models` – data model construction and behaviour."""

from __future__ import annotations

import pytest

from onekommafive.models import (
    ChargingMode,
    EmsManualDevice,
    EmsSettings,
    LiveOverview,
    MarketPrices,
    SystemInfo,
    User,
)
from tests.fixtures import make_price_data, make_system_data


class TestChargingMode:
    def test_all_values_are_defined(self) -> None:
        assert ChargingMode("SMART_CHARGE") == ChargingMode.SMART_CHARGE
        assert ChargingMode("QUICK_CHARGE") == ChargingMode.QUICK_CHARGE
        assert ChargingMode("SOLAR_CHARGE") == ChargingMode.SOLAR_CHARGE
        assert ChargingMode("PROGRAM_CHARGE") == ChargingMode.PROGRAM_CHARGE

    def test_unknown_value_is_kept(self) -> None:
        assert ChargingMode("UNKNOWN_MODE").value == "UNKNOWN_MODE"

    def test_empty_value_raises(self) -> None:
        with pytest.raises(ValueError):
            ChargingMode("")


class TestUser:
    def test_from_dict_populates_fields(self) -> None:
        data = {"id": "u1", "email": "a@b.com", "extra": "value"}
        user = User.from_dict(data)
        assert user.id == "u1"
        assert user.email == "a@b.com"
        assert user.raw == data

    def test_from_dict_preserves_raw(self) -> None:
        data = {"id": "u1", "email": "x@y.com", "roles": ["admin"]}
        user = User.from_dict(data)
        assert user.raw["roles"] == ["admin"]


class TestMarketPrices:
    def test_from_dict_populates_summary_fields(self) -> None:
        mp = MarketPrices.from_dict(make_price_data())
        assert mp.average_price == pytest.approx(0.085)
        assert mp.highest_price == pytest.approx(0.13)
        assert mp.lowest_price == pytest.approx(0.015)
        assert mp.grid_costs_total == pytest.approx(0.1637)
        assert mp.vat == pytest.approx(0.19)
        assert mp.uses_fallback_grid_costs is False

    def test_from_dict_builds_prices_dict(self) -> None:
        mp = MarketPrices.from_dict(make_price_data())
        assert mp.prices["2024-06-01T00:00Z"] == pytest.approx(0.08)
        assert mp.prices["2024-06-01T01:00Z"] == pytest.approx(0.09)

    def test_from_dict_builds_prices_with_grid_costs_dict(self) -> None:
        mp = MarketPrices.from_dict(make_price_data())
        assert mp.prices_with_grid_costs["2024-06-01T00:00Z"] == pytest.approx(0.244)

    def test_from_dict_populates_grid_cost_summaries(self) -> None:
        mp = MarketPrices.from_dict(make_price_data())
        assert mp.average_price_with_grid_costs == pytest.approx(0.249)
        assert mp.highest_price_with_grid_costs == pytest.approx(0.294)
        assert mp.lowest_price_with_grid_costs == pytest.approx(0.178)

    def test_from_dict_populates_all_in_summaries(self) -> None:
        mp = MarketPrices.from_dict(make_price_data())
        assert mp.average_price_all_in == pytest.approx(0.29631)
        assert mp.highest_price_all_in == pytest.approx(0.34986)
        assert mp.lowest_price_all_in == pytest.approx(0.21182)

    def test_from_dict_builds_prices_with_vat_dict(self) -> None:
        mp = MarketPrices.from_dict(make_price_data())
        assert mp.prices_with_vat["2024-06-01T00:00Z"] == pytest.approx(0.0952)
        assert mp.prices_with_vat["2024-06-01T01:00Z"] == pytest.approx(0.1071)

    def test_from_dict_builds_all_in_prices_dict(self) -> None:
        mp = MarketPrices.from_dict(make_price_data())
        assert mp.prices_with_grid_costs_and_vat["2024-06-01T00:00Z"] == pytest.approx(
            0.29036
        )

    def test_from_dict_builds_grid_consumption_and_feed_in(self) -> None:
        mp = MarketPrices.from_dict(make_price_data())
        assert mp.grid_consumption["2024-06-01T00:00Z"] == pytest.approx(0.5)
        assert mp.grid_feed_in["2024-06-01T00:00Z"] == pytest.approx(0.1)
        assert mp.grid_consumption["2024-06-01T01:00Z"] == pytest.approx(0.8)
        assert mp.grid_feed_in["2024-06-01T01:00Z"] == pytest.approx(0.0)

    def test_from_dict_populates_grid_cost_components(self) -> None:
        mp = MarketPrices.from_dict(make_price_data())
        assert mp.grid_cost_energy_tax == pytest.approx(0.12776)
        assert mp.grid_cost_purchasing == pytest.approx(0.0)
        assert mp.grid_cost_fixed_tariff == pytest.approx(0.0)
        assert mp.grid_cost_dynamic_markup == pytest.approx(0.0)
        assert mp.grid_cost_feed_in_remuneration_adj == pytest.approx(0.0)

    def test_from_dict_handles_missing_grid_cost_components(self) -> None:
        data = make_price_data()
        del data["gridCostsComponents"]
        mp = MarketPrices.from_dict(data)
        assert mp.grid_cost_energy_tax is None
        assert mp.grid_cost_purchasing is None

    def test_from_dict_populates_enwg14a_grid_fee_when_present(self) -> None:
        mp = MarketPrices.from_dict(make_price_data())
        # First slot carries the §14a fields; second slot carries nulls
        # and must drop out of the mapping entirely.
        assert mp.enwg14a_grid_fee == {"2024-06-01T00:00Z": pytest.approx(0.019)}
        assert mp.enwg14a_grid_fee_with_vat == {
            "2024-06-01T00:00Z": pytest.approx(0.02261)
        }

    def test_from_dict_leaves_enwg14a_empty_when_not_provisioned(self) -> None:
        data = make_price_data()
        for slot in data["timeseries"].values():
            slot["enwg14aGridFee"] = None
            slot["enwg14aGridFeeWithVat"] = None
        mp = MarketPrices.from_dict(data)
        assert mp.enwg14a_grid_fee == {}
        assert mp.enwg14a_grid_fee_with_vat == {}

    def test_from_dict_tolerates_missing_enwg14a_keys(self) -> None:
        data = make_price_data()
        for slot in data["timeseries"].values():
            slot.pop("enwg14aGridFee", None)
            slot.pop("enwg14aGridFeeWithVat", None)
        mp = MarketPrices.from_dict(data)
        assert mp.enwg14a_grid_fee == {}
        assert mp.enwg14a_grid_fee_with_vat == {}

    def test_raw_is_preserved(self) -> None:
        data = make_price_data()
        mp = MarketPrices.from_dict(data)
        assert mp.raw is data


class TestHeartbeatAiSummaryComparisonPrice:
    """The 2026-12 rollout added a top-level comparisonPrice rate so the
    AI summary can show a reference tariff alongside the Heartbeat price."""

    def test_comparison_price_mapped(self) -> None:
        from onekommafive.models import HeartbeatAiSummary
        from tests.fixtures import make_heartbeat_ai_summary_data

        summary = HeartbeatAiSummary.from_dict(
            "1M", make_heartbeat_ai_summary_data("1M")
        )
        assert summary.comparison_price_eur_per_kwh == pytest.approx(0.37)

    def test_comparison_price_none_when_absent(self) -> None:
        from onekommafive.models import HeartbeatAiSummary
        from tests.fixtures import make_heartbeat_ai_summary_data

        payload = make_heartbeat_ai_summary_data("1M")
        payload.pop("comparisonPrice", None)
        summary = HeartbeatAiSummary.from_dict("1M", payload)
        assert summary.comparison_price_eur_per_kwh is None


class TestHeartbeatPricesModule1:
    """§14a EnWG Module 1 payout was previously only present in the ``day``
    and ``month`` fixtures, matching an older backend. The 2026-12 rollout
    emits grossModule1SavingsPerYear/TotalSavings and enwg14aTotalSavings
    in every window; the fixture now mirrors that so the reader coverage
    is explicit."""

    def test_module1_savings_populated_in_every_window(self) -> None:
        from onekommafive.models import HeartbeatPrices
        from tests.fixtures import make_heartbeat_prices_data

        hp = HeartbeatPrices.from_dict(make_heartbeat_prices_data())
        for window in (hp.day, hp.week, hp.month, hp.half_year, hp.year):
            assert window.module1_savings_per_year_eur == pytest.approx(121.0)
            assert window.module1_total_savings_eur is not None
            assert window.enwg14a_total_savings_eur is not None


class TestDayCostBreakdown:
    """Day-level supply/feed-in totals added to MarketPrices in the 2026-12 rollout."""

    def test_supply_cost_total_mapped_from_fixture(self) -> None:
        from onekommafive.models import MarketPrices
        from tests.fixtures import make_price_data

        mp = MarketPrices.from_dict(make_price_data())
        assert mp.day_supply_cost_total.without_vat == pytest.approx(4.24)
        assert mp.day_supply_cost_total.with_vat == pytest.approx(5.05)
        assert mp.day_supply_cost_total.with_grid_cost == pytest.approx(7.72)
        assert mp.day_supply_cost_total.with_grid_cost_and_vat == pytest.approx(9.19)
        assert mp.day_supply_cost_total.with_grid_fees == pytest.approx(6.05)
        assert mp.day_supply_cost_total.with_levies == pytest.approx(7.03)

    def test_feed_in_earnings_total_handles_nullable_variants(self) -> None:
        from onekommafive.models import MarketPrices
        from tests.fixtures import make_price_data

        mp = MarketPrices.from_dict(make_price_data())
        assert mp.day_feed_in_earnings_total.without_vat == pytest.approx(0.0)
        assert mp.day_feed_in_earnings_total.with_vat == pytest.approx(0.0)
        assert mp.day_feed_in_earnings_total.with_grid_cost is None
        assert mp.day_feed_in_earnings_total.with_grid_cost_and_vat is None

    def test_dayTotals_absent_yields_empty_breakdowns(self) -> None:
        from onekommafive.models import MarketPrices
        from tests.fixtures import make_price_data

        data = make_price_data()
        data.pop("dayTotals", None)
        mp = MarketPrices.from_dict(data)
        assert mp.day_supply_cost_total.without_vat is None
        assert mp.day_feed_in_earnings_total.with_grid_cost is None


class TestLiveOverview:
    def test_from_dict_maps_all_fields(self) -> None:
        # PV 3000 W, consumption 2000 W, grid export 500 W → battery = +500 W (charging)
        data = {
            "liveHeroView": {
                "production": {"value": 3000.0, "unit": "W"},
                "consumption": {"value": 2000.0, "unit": "W"},
                "gridConsumption": {"value": 0.0, "unit": "W"},
                "gridFeedIn": {"value": 500.0, "unit": "W"},
                "totalStateOfCharge": 0.8,
            }
        }
        overview = LiveOverview.from_dict(data)
        assert overview.pv_power == 3000.0
        assert overview.battery_power == 500.0
        assert overview.battery_soc == pytest.approx(80.0)
        assert overview.grid_power == pytest.approx(-500.0)
        assert overview.grid_consumption_power == pytest.approx(0.0)
        assert overview.grid_feed_in_power == pytest.approx(500.0)
        assert overview.consumption_power == 2000.0
        assert overview.raw is data

    def test_from_dict_allows_missing_optional_fields(self) -> None:
        overview = LiveOverview.from_dict(
            {"liveHeroView": {"production": {"value": 1500.0, "unit": "W"}}}
        )
        assert overview.pv_power == 1500.0
        assert overview.battery_power is None
        assert overview.battery_soc is None
        assert overview.grid_power is None
        assert overview.grid_consumption_power is None
        assert overview.grid_feed_in_power is None
        assert overview.consumption_power is None
        assert overview.timestamp is None
        assert overview.status is None
        assert overview.self_sufficiency is None
        assert overview.ev_chargers_power is None
        assert overview.heat_pumps_power is None
        assert overview.acs_power is None
        assert overview.household_power is None

    def test_from_dict_reads_timestamp_and_status(self) -> None:
        overview = LiveOverview.from_dict(
            {
                "timestamp": "2026-02-28T11:17:03Z",
                "status": "ONLINE",
                "liveHeroView": {},
            }
        )
        assert overview.timestamp == "2026-02-28T11:17:03Z"
        assert overview.status == "ONLINE"

    def test_from_dict_reads_smart_device_powers(self) -> None:
        data = {
            "liveHeroView": {
                "selfSufficiency": 0.75,
                "evChargersAggregated": {"power": {"value": 11000.0, "unit": "W"}},
                "heatPumpsAggregated": {
                    "power": {"value": 2000.0, "unit": "W"},
                    "powerExternal": None,
                },
                "acsAggregated": {"power": {"value": 1500.0, "unit": "W"}},
            },
            "summaryCards": {
                "household": {"power": {"value": 800.0, "unit": "W"}},
            },
        }
        overview = LiveOverview.from_dict(data)
        assert overview.self_sufficiency == pytest.approx(0.75)
        assert overview.ev_chargers_power == pytest.approx(11000.0)
        assert overview.heat_pumps_power == pytest.approx(2000.0)
        assert overview.acs_power == pytest.approx(1500.0)
        assert overview.household_power == pytest.approx(800.0)

    def test_battery_power_prefers_summary_cards(self) -> None:
        """summaryCards direct measurement takes precedence over derived power balance."""
        data = {
            "liveHeroView": {
                "production": {"value": 1000.0, "unit": "W"},
                "consumption": {"value": 1000.0, "unit": "W"},
                "gridConsumption": {"value": 0.0, "unit": "W"},
                "gridFeedIn": {"value": 0.0, "unit": "W"},
            },
            "summaryCards": {
                "battery": {
                    "power": {"value": -500.0, "unit": "W"}
                },  # negative = charging
            },
        }
        overview = LiveOverview.from_dict(data)
        # API sign flipped: -(-500) = +500 (positive = charging in our convention)
        assert overview.battery_power == pytest.approx(500.0)

    def test_grid_power_prefers_summary_cards(self) -> None:
        data = {
            "liveHeroView": {
                "gridConsumption": {"value": 0.0, "unit": "W"},
                "gridFeedIn": {"value": 0.0, "unit": "W"},
            },
            "summaryCards": {
                "grid": {"power": {"value": 3000.0, "unit": "W"}},
            },
        }
        overview = LiveOverview.from_dict(data)
        assert overview.grid_power == pytest.approx(3000.0)

    def test_grid_consumption_and_feed_in_are_separate(self) -> None:
        data = {
            "liveHeroView": {
                "gridConsumption": {"value": 1200.0, "unit": "W"},
                "gridFeedIn": {"value": 300.0, "unit": "W"},
            },
        }
        overview = LiveOverview.from_dict(data)
        assert overview.grid_consumption_power == pytest.approx(1200.0)
        assert overview.grid_feed_in_power == pytest.approx(300.0)
        # net: import − export
        assert overview.grid_power == pytest.approx(900.0)

    def test_from_dict_reads_2026_12_additions(self) -> None:
        """acsAggregated.powerDirect, heatPumpsAggregated.powerExternal,
        photovoltaic.productionExternal, per-ev cards and per-heat-pump cards."""
        from tests.fixtures import make_live_overview_data

        overview = LiveOverview.from_dict(make_live_overview_data())
        assert overview.acs_power_direct == pytest.approx(150.0)
        assert overview.heat_pumps_power_external is None
        assert overview.pv_production_external is None
        assert len(overview.ev_chargers) == 1
        ev = overview.ev_chargers[0]
        assert ev.appliance_id == "wb-0001-0000-0000-0000-000000000001"
        assert ev.power == pytest.approx(100.0)
        assert ev.current_soc == pytest.approx(0.63)
        assert ev.power_source == "PV"
        assert len(overview.heat_pumps) == 1
        hp = overview.heat_pumps[0]
        assert hp.appliance_id == "hp-0001-0000-0000-0000-000000000001"
        assert hp.power == pytest.approx(800.0)

    def test_from_dict_defaults_new_fields_to_none_or_empty(self) -> None:
        overview = LiveOverview.from_dict({"liveHeroView": {}, "summaryCards": {}})
        assert overview.acs_power_direct is None
        assert overview.heat_pumps_power_external is None
        assert overview.pv_production_external is None
        assert overview.ev_chargers == []
        assert overview.heat_pumps == []


class TestSystemInfo:
    def test_from_dict_populates_core_fields(self) -> None:
        si = SystemInfo.from_dict(make_system_data())
        assert si.id == "aaaaaaaa-0000-0000-0000-000000000001"
        assert si.name == "My Home System"
        assert si.status == "ACTIVE"

    def test_from_dict_populates_address(self) -> None:
        si = SystemInfo.from_dict(make_system_data())
        assert si.address_line1 == "Musterstraße 1"
        assert si.address_zip_code == "20095"
        assert si.address_city == "Hamburg"
        assert si.address_country == "DE"
        assert si.address_latitude == pytest.approx(53.5)
        assert si.address_longitude == pytest.approx(10.0)

    def test_from_dict_populates_flags(self) -> None:
        si = SystemInfo.from_dict(make_system_data())
        assert si.dynamic_pulse_compatible is True
        assert si.energy_trader_active is True
        assert si.electricity_contract_active is True

    def test_from_dict_populates_timestamps(self) -> None:
        si = SystemInfo.from_dict(make_system_data())
        assert si.created_at == "2025-01-23T08:09:40.042Z"
        assert si.updated_at == "2025-10-08T15:28:18.743Z"

    def test_optional_fields_default_to_none(self) -> None:
        si = SystemInfo.from_dict({"id": "x"})
        assert si.name is None
        assert si.address_line1 is None
        assert si.address_latitude is None
        assert si.dynamic_pulse_compatible is False

    def test_raw_is_preserved(self) -> None:
        data = make_system_data()
        assert SystemInfo.from_dict(data).raw is data


class TestSystemDetailsEnwgFlag:
    def test_impacted_by_enwg_populated_from_payload(self) -> None:
        from onekommafive.models import SystemDetails
        from tests.fixtures import make_system_details_data

        data = make_system_details_data()
        data["impactedByEnwg"] = True
        sd = SystemDetails.from_dict(data)
        assert sd.impacted_by_enwg is True

    def test_impacted_by_enwg_none_when_absent(self) -> None:
        from onekommafive.models import SystemDetails
        from tests.fixtures import make_system_details_data

        data = make_system_details_data()
        data.pop("impactedByEnwg", None)
        sd = SystemDetails.from_dict(data)
        assert sd.impacted_by_enwg is None


class TestSiteSystemInfoFeedInPayment:
    def test_feed_in_payment_passthrough(self) -> None:
        from onekommafive.models import SiteSystemInfo
        from tests.fixtures import make_system_info_data

        data = make_system_info_data()
        data["feedInPayment"] = {"status": "ACTIVE"}
        ssi = SiteSystemInfo.from_dict(data)
        assert ssi.feed_in_payment == {"status": "ACTIVE"}

    def test_feed_in_payment_none_when_null(self) -> None:
        from onekommafive.models import SiteSystemInfo
        from tests.fixtures import make_system_info_data

        ssi = SiteSystemInfo.from_dict(make_system_info_data())
        assert ssi.feed_in_payment is None


class TestNotificationSettingsCategories:
    """The 2026-12 rollout added 4 new notification categories; the
    settings dict passes them through structurally."""

    def test_new_categories_mapped(self) -> None:
        from onekommafive.models import NotificationSettings
        from tests.fixtures import make_notification_settings_data

        ns = NotificationSettings.from_dict(make_notification_settings_data())
        assert "ENERGY_MARKET_LOWER_TARGET_REACHED" in ns.settings
        assert "ENERGY_MARKET_UPPER_TARGET_REACHED" in ns.settings
        assert "EV_DYNAMIC_PULSE" in ns.settings
        assert "SYSTEM_DATA_COLLECTION_ENDED" in ns.settings
        lower = ns.settings["ENERGY_MARKET_LOWER_TARGET_REACHED"]
        assert len(lower) == 1
        assert lower[0].app is True
        assert lower[0].push is True
        assert lower[0].email is False

    def test_empty_subscription_list_preserved(self) -> None:
        from onekommafive.models import NotificationSettings
        from tests.fixtures import make_notification_settings_data

        ns = NotificationSettings.from_dict(make_notification_settings_data())
        assert ns.settings["EV_DYNAMIC_PULSE"] == []
        assert ns.settings["SYSTEM_DATA_COLLECTION_ENDED"] == []


class TestSiteDetailsRestructure:
    """Shape-level regressions after the 2026-12 rollout moved physical
    attributes into a nested dict and added the third-party-smart-meter
    block to /api/v3/sites/{id}/details."""

    def test_physical_attributes_nested_takes_precedence(self) -> None:
        from onekommafive.models import SiteDetails
        from tests.fixtures import make_site_details_data

        data = make_site_details_data()
        data["physicalAttributes"] = {
            "gridConnectionPointPhases": 1,
            "maxCurrentPerPhaseAmpere": 32.0,
        }
        sd = SiteDetails.from_dict(data)
        assert sd.grid_connection_point_phases == 1
        assert sd.max_current_per_phase_ampere == 32.0

    def test_legacy_top_level_fallback_still_works(self) -> None:
        from onekommafive.models import SiteDetails
        from tests.fixtures import make_site_details_data

        data = make_site_details_data()
        data["physicalAttributes"] = {}
        data["gridConnectionPointPhases"] = 2
        data["maxCurrentPerPhaseAmpere"] = 50.0
        sd = SiteDetails.from_dict(data)
        assert sd.grid_connection_point_phases == 2
        assert sd.max_current_per_phase_ampere == 50.0

    def test_third_party_smart_meter_block_mapped(self) -> None:
        from onekommafive.models import SiteDetails
        from tests.fixtures import make_site_details_data

        data = make_site_details_data()
        data["hasThirdPartySmartMeter"] = True
        data["thirdPartySmartMeterMeterId"] = "1LGZ0081623733"
        data["thirdPartySmartMeterDeletedAt"] = None
        data["thirdPartySmartMeterMarketLocationId"] = "50173666461"
        sd = SiteDetails.from_dict(data)
        assert sd.has_third_party_smart_meter is True
        assert sd.third_party_smart_meter_meter_id == "1LGZ0081623733"
        assert sd.third_party_smart_meter_deleted_at is None
        assert sd.third_party_smart_meter_market_location_id == "50173666461"

    def test_regional_identifier_and_source(self) -> None:
        from onekommafive.models import SiteDetails
        from tests.fixtures import make_site_details_data

        data = make_site_details_data()
        data["regionalIdentifier"] = "ri-0007"
        data["source"] = "ECOMM"
        sd = SiteDetails.from_dict(data)
        assert sd.regional_identifier == "ri-0007"
        assert sd.source == "ECOMM"

    def test_address_name_populated(self) -> None:
        from onekommafive.models import SiteDetails
        from tests.fixtures import make_site_details_data

        data = make_site_details_data()
        data["addressName"] = "1KOMMA5° Rheinland"
        sd = SiteDetails.from_dict(data)
        assert sd.address_name == "1KOMMA5° Rheinland"


class TestEmsSettings:
    def test_auto_mode_true_when_not_overriding(self) -> None:
        settings = EmsSettings.from_dict(
            {"overrideAutoSettings": False, "manualSettings": {}}
        )
        assert settings.auto_mode is True

    def test_auto_mode_false_when_overriding(self) -> None:
        settings = EmsSettings.from_dict(
            {"overrideAutoSettings": True, "manualSettings": {}}
        )
        assert settings.auto_mode is False

    def test_auto_mode_defaults_to_true_when_key_absent(self) -> None:
        """If the key is missing the EMS should be considered to be in auto mode."""
        settings = EmsSettings.from_dict({})
        assert settings.auto_mode is True

    def test_from_dict_populates_top_level_fields(self) -> None:
        from tests.fixtures import FAKE_SYSTEM_ID, make_ems_settings_data

        settings = EmsSettings.from_dict(make_ems_settings_data())
        assert settings.system_id == FAKE_SYSTEM_ID
        assert settings.created_at == "2025-01-23T08:09:40.508Z"
        assert settings.updated_at == "2026-02-21T18:28:27.452Z"
        assert settings.consent_given is True
        assert settings.time_of_use_enabled is True

    def test_from_dict_parses_ev_charger_device(self) -> None:
        from tests.fixtures import FAKE_EV_ID, make_ems_settings_data

        settings = EmsSettings.from_dict(make_ems_settings_data())
        ev = next(d for d in settings.manual_devices if d.type == "EV_CHARGER")
        assert isinstance(ev, EmsManualDevice)
        assert ev.charger_name == "Wallbox"
        assert ev.assigned_ev_id == FAKE_EV_ID
        assert ev.assigned_ev_name == "Id4"
        assert ev.active_charging_mode == "QUICK_CHARGE"

    def test_from_dict_parses_battery_device(self) -> None:
        from tests.fixtures import make_ems_settings_data

        settings = EmsSettings.from_dict(make_ems_settings_data())
        bat = next(d for d in settings.manual_devices if d.type == "BATTERY")
        assert bat.enable_forecast_charging is False

    def test_from_dict_parses_heat_pump_device(self) -> None:
        from tests.fixtures import make_ems_settings_data

        settings = EmsSettings.from_dict(make_ems_settings_data())
        hp = next(d for d in settings.manual_devices if d.type == "HEAT_PUMP")
        assert hp.use_solar_surplus is True
        assert hp.max_solar_surplus_usage_kw == pytest.approx(2.0)

    def test_from_dict_devices_ordered_by_index(self) -> None:
        from tests.fixtures import make_ems_settings_data

        settings = EmsSettings.from_dict(make_ems_settings_data())
        types = [d.type for d in settings.manual_devices]
        assert types == ["EV_CHARGER", "BATTERY", "HEAT_PUMP"]

    def test_from_dict_empty_manual_settings(self) -> None:
        settings = EmsSettings.from_dict({"manualSettings": {}})
        assert settings.manual_devices == []


class TestChargingSessionsModelsEdgeCases:
    """Null-safety and unit-normalisation corner cases."""

    def test_active_session_handles_missing_nested_blocks(self) -> None:
        from onekommafive.models import ActiveChargingSession, ChargingMode

        bare: dict[str, object] = {
            "sessionId": "s-1",
            "updatedAt": "2026-12-18T16:53:31.107Z",
            "chargingMode": "QUICK_CHARGE",
        }
        session = ActiveChargingSession.from_dict(bare)
        assert session.session_id == "s-1"
        assert session.charging_mode is ChargingMode.QUICK_CHARGE
        assert session.current_soc is None
        assert session.power_w is None
        assert session.energy_delivered_wh is None
        assert session.plug_state is None
        assert session.estimated_target_soc is None
        assert session.estimated_reach_at is None

    def test_completed_session_handles_missing_nested_blocks(self) -> None:
        from onekommafive.models import CompletedChargingSession

        session = CompletedChargingSession.from_dict({"sessionId": "s-2"})
        assert session.total_cost_eur is None
        assert session.cost_currency is None
        assert session.energy_delivered_wh is None
        assert session.start_soc is None
        assert session.data_quality_issues == []

    def test_active_session_accepts_power_already_in_watts(self) -> None:
        """Verify the SDK does not double-convert when the API ships ``W``."""
        from onekommafive.models import ActiveChargingSession

        session = ActiveChargingSession.from_dict(
            {
                "sessionId": "s-3",
                "updatedAt": "t",
                "chargingMode": "QUICK_CHARGE",
                "metrics": {"power": {"value": 7500, "unit": "W"}},
            }
        )
        assert session.power_w == pytest.approx(7500.0)

    def test_completed_session_accepts_energy_already_in_wh(self) -> None:
        from onekommafive.models import CompletedChargingSession

        session = CompletedChargingSession.from_dict(
            {
                "sessionId": "s-4",
                "summary": {"energyDelivered": {"value": 1500, "unit": "Wh"}},
            }
        )
        assert session.energy_delivered_wh == pytest.approx(1500.0)
