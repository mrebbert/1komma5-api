"""Analytics / summary models — CO2, trading, and AI-summary endpoints."""

from dataclasses import dataclass, field
from typing import Any


def _val(node: dict[str, Any] | None) -> float | None:
    """Extract the ``value`` from a ``{value, unit}`` node."""
    return node.get("value") if node else None


def _amount(node: dict[str, Any] | None) -> float | None:
    """Extract the ``amount`` (as float) from a ``{amount, currency}`` node."""
    if not node:
        return None
    a = node.get("amount")
    return float(a) if a is not None else None


def _rate(node: dict[str, Any] | None) -> float | None:
    """Extract per-unit rate from ``{price: {amount, currency}, unit}``."""
    return _amount((node or {}).get("price"))


@dataclass
class ImpactOverview:
    """Lifetime CO2-savings figures for a site.

    Returned by :meth:`~onekommafive.System.get_impact_overview`
    (``GET /api/v2/systems/{id}/impact-overview``). The endpoint ignores
    any query parameters — values are always lifetime totals.
    """

    co2_savings_kg: float | None
    """CO2 saved by this site since installation, in kg."""

    co2_collective_savings_kg: float | None
    """Aggregated CO2 savings across the entire 1KOMMA5° customer base, in kg."""

    co2_global_savings_estimate_tons: float | None
    """Global renewable-energy CO2 savings estimate (marketing figure), in tons."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ImpactOverview":
        return cls(
            co2_savings_kg=_val(data.get("co2Savings")),
            co2_collective_savings_kg=_val(data.get("co2CollectiveSavings")),
            co2_global_savings_estimate_tons=_val(data.get("co2GlobalSavingsEstimate")),
            raw=data,
        )


@dataclass
class EnergyTrader:
    """Lifetime energy-trading statistics for a site.

    Returned by :meth:`~onekommafive.System.get_energy_trader`
    (``GET /api/v2/energy-trader?siteId={id}``). Values accumulate over
    the site's entire trading history; no date range is supported.
    """

    status: str | None
    """Trading status, e.g. ``"ACTIVE"``."""

    green_energy_savings_eur: float | None
    """Lifetime savings attributed to green-energy sourcing, in EUR."""

    energy_trader_savings_eur: float | None
    """Lifetime savings attributed to dynamic trading, in EUR."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EnergyTrader":
        et = data.get("energyTrader") or {}
        return cls(
            status=et.get("status"),
            green_energy_savings_eur=_amount(et.get("greenEnergySavings")),
            energy_trader_savings_eur=_amount(et.get("energyTraderSavings")),
            raw=data,
        )


@dataclass
class MonthlyTradingSavings:
    """Average monthly savings from Energy Trader activity.

    Returned by :meth:`~onekommafive.System.get_monthly_trading_savings`
    (``GET /api/v1/energy-trader-savings/{site_id}/month``).
    Complements :class:`EnergyTrader` (lifetime totals) with a monthly view.
    """

    average_past_variable_savings_eur: float | None
    """Average monthly savings from variable-pricing trading, in EUR."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MonthlyTradingSavings":
        node = data.get("averagePastVariableSavings") or {}
        val = node.get("value")
        return cls(
            average_past_variable_savings_eur=float(val) if val is not None else None,
            raw=data,
        )


@dataclass
class HeartbeatAiSummary:
    """Aggregated Heartbeat-AI performance metrics for a resolution window.

    Returned by :meth:`~onekommafive.System.get_heartbeat_ai_summary`
    (``GET /api/v2/heartbeat-ai/summary?siteId=…&resolution=…``).

    Only ``resolution="1M"`` returns all metrics; ``"1W"`` and ``"1Y"``
    return only ``co2_saved_kg`` + ``production_kwh`` + ``car_travel_emission_km``,
    with the self-sufficiency and earnings fields set to ``None``.
    """

    resolution: str
    """The resolution requested (``"1W"``, ``"1M"``, or ``"1Y"``)."""

    self_sufficiency_percent: float | None
    """Site self-sufficiency ratio for the window (0–1)."""

    self_sufficiency_by_solar_kwh: float | None
    """Consumption covered directly by PV in the window, in kWh."""

    self_sufficiency_by_battery_kwh: float | None
    """Consumption covered by battery discharge in the window, in kWh."""

    earned_amount_eur: float | None
    """Earnings from grid feed-in in the window, in EUR."""

    sold_energy_kwh: float | None
    """Energy fed into the grid in the window, in kWh."""

    feed_in_price_eur_per_kwh: float | None
    """Feed-in tariff, in EUR/kWh."""

    co2_saved_kg: float | None
    """CO2 saved in the window, in kg."""

    production_kwh: float | None
    """PV production in the window, in kWh."""

    car_travel_emission_km: float | None
    """Equivalent car travel distance the saved CO2 would have caused, in km."""

    heartbeat_price_eur_per_kwh: float | None
    """Effective average Heartbeat electricity price for the window, in EUR/kWh."""

    peak_price_avoided_eur: float | None
    """Savings from avoiding peak-price grid consumption via battery
    discharge in the window, in EUR (from ``peakPriceAvoided.priceAvoided``).
    Top-level ``priceAvoided`` field is empirically always ``null``; the
    populated value sits nested here."""

    peak_battery_charging_cost_eur: float | None
    """Cost incurred to charge the battery for the peak-price-avoidance
    strategy in the window, in EUR (from ``peakPriceAvoided.batteryChargingCost``)."""

    peak_grid_charging_cost_eur: float | None
    """Cost of the grid consumption that would have occurred without the
    strategy in the window, in EUR (from ``peakPriceAvoided.gridChargingCost``).
    Net saving = :attr:`peak_price_avoided_eur` = grid - battery."""

    comparison_price_eur_per_kwh: float | None
    """Reference tariff the backend compares the Heartbeat price against,
    in EUR/kWh. Mapped from the top-level ``comparisonPrice`` rate node
    added in the 2026-12 rollout. ``None`` when the API omits the field."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, resolution: str, data: dict[str, Any]) -> "HeartbeatAiSummary":
        ss = data.get("selfSufficiency") or {}
        ee = data.get("energyEarned") or {}
        co2 = data.get("co2Saved") or {}
        hbp = data.get("heartbeatPrice") or {}
        ppa = data.get("peakPriceAvoided") or {}
        feed_in_price = (ee.get("feedInPrice") or {}).get("price")

        return cls(
            resolution=resolution,
            self_sufficiency_percent=ss.get("percentage"),
            self_sufficiency_by_solar_kwh=_val(ss.get("bySolar")),
            self_sufficiency_by_battery_kwh=_val(ss.get("byBattery")),
            earned_amount_eur=_amount(ee.get("earnedAmount")),
            sold_energy_kwh=_val(ee.get("soldEnergy")),
            feed_in_price_eur_per_kwh=_amount(feed_in_price),
            co2_saved_kg=co2.get("co2Saved"),
            production_kwh=_val(co2.get("production")),
            car_travel_emission_km=_val(co2.get("carTravelEmission")),
            heartbeat_price_eur_per_kwh=_amount(hbp.get("price")),
            peak_price_avoided_eur=_amount(ppa.get("priceAvoided")),
            peak_battery_charging_cost_eur=_amount(ppa.get("batteryChargingCost")),
            comparison_price_eur_per_kwh=_rate(data.get("comparisonPrice")),
            peak_grid_charging_cost_eur=_amount(ppa.get("gridChargingCost")),
            raw=data,
        )


@dataclass
class HeartbeatPriceWindow:
    """Financial breakdown for one aggregation window.

    Part of :class:`HeartbeatPrices`. Fields are grouped into three blocks:
    PV production, grid feed-in, grid consumption — plus site totals and
    a comparison-tariff reference.

    **VAT convention**: prices in this response are presented as displayed
    in the 1KOMMA5° app — most likely **gross** (VAT-inclusive), matching
    the German consumer convention. The :attr:`vat` field (typically
    ``0.19``) is included but the API does not document whether it has
    been applied or is informational. :attr:`comparison_tariff_eur_per_kwh`
    at ~0.27 EUR/kWh matches a typical German utility **gross** tariff,
    which is consistent with the gross interpretation. If your application
    is sensitive to gross/net semantics, verify against your electricity
    invoice.

    **Three distinct price semantics** (do not confuse):

    - :attr:`pv_valuation_price_eur_per_kwh` is Heartbeat's **internal
      accounting valuation** of the site's own PV production
      (empirically constant at 0.05 EUR/kWh). **Not** a market price.
    - :attr:`grid_feed_in_tariff_eur_per_kwh` is the **contractual
      feed-in tariff** the grid operator pays for exported energy.
    - :attr:`grid_consumption_price_eur_per_kwh` is the **effective
      per-kWh grid-purchase price** averaged over the window.
    - :attr:`heartbeat_price_eur_per_kwh` is the site's **effective
      all-in per-kWh price** for consumed energy (mix of PV, battery
      and grid, minus feed-in earnings, plus fixed costs).
    - :attr:`comparison_tariff_eur_per_kwh` is the static
      grid-supplier reference used for savings comparisons.
    """

    # PV production
    pv_produced_kwh: float | None
    """PV energy produced in the window, in kWh."""

    pv_production_cost_eur: float | None
    """Internal valuation of PV production (= produced × valuation price), in EUR."""

    pv_valuation_price_eur_per_kwh: float | None
    """Heartbeat's internal per-kWh valuation of own PV production, in EUR/kWh.
    Empirically constant at 0.05 EUR/kWh. **Not a market price.**"""

    # Grid feed-in
    grid_feed_in_kwh: float | None
    """Energy fed into the grid in the window, in kWh."""

    grid_feed_in_compensation_eur: float | None
    """Feed-in compensation received in the window, in EUR."""

    grid_feed_in_tariff_eur_per_kwh: float | None
    """Contractual feed-in tariff, in EUR/kWh."""

    # Grid consumption
    grid_consumed_kwh: float | None
    """Energy drawn from the grid in the window, in kWh."""

    grid_consumption_cost_eur: float | None
    """Cost of grid consumption in the window, in EUR."""

    grid_consumption_price_eur_per_kwh: float | None
    """Effective per-kWh grid-purchase price averaged over the window, in EUR/kWh."""

    # Site totals
    total_consumption_kwh: float | None
    """Total household consumption in the window (all sources), in kWh."""

    total_energy_cost_eur: float | None
    """Net total energy cost for the window, in EUR."""

    heartbeat_price_eur_per_kwh: float | None
    """Site's effective per-kWh price for consumed energy, in EUR/kWh.
    All-in: reflects the PV / battery / grid mix minus feed-in earnings
    plus fixed costs. See class docstring for VAT semantics."""

    comparison_tariff_eur_per_kwh: float | None
    """Static grid-supplier reference tariff for savings comparisons, in EUR/kWh."""

    grid_electricity_cost_eur: float | None
    """Grid-supplier fixed cost component in the window, in EUR."""

    energy_tax_reduction_eur: float | None
    """Applied energy-tax reduction in the window, in EUR (0 for German consumers)."""

    fixed_costs_and_savings_eur: float | None
    """Aggregated fixed cost / savings component in the window, in EUR."""

    # Metadata and quality flags
    vat: float
    """VAT rate applied by the API (e.g. ``0.19`` for 19%). Role undocumented — see class docstring."""

    should_report_implausible_pv_and_feed_in: bool
    """API flag: values in this window may be implausible."""

    should_report_overridden_pv_cost: bool
    """API flag: PV cost was overridden by manual configuration."""

    uses_feed_in_earnings_as_hb_price: bool
    """API flag: whether the Heartbeat price calculation uses feed-in earnings
    instead of the internal PV valuation."""

    feed_in_discrepancy: float | None
    """Numeric discrepancy metric between measured and expected feed-in."""

    # Regional / feature-flagged blocks (structure unknown; passed through as raw)
    peak_shaving_savings_raw: dict[str, Any] | None
    """Raw ``peakShavingSavings`` block (usually ``None``; structure unknown when populated)."""

    swedish_costs_and_savings_raw: dict[str, Any] | None
    """Raw ``swedishCostsAndSavings`` block (usually ``None``; structure unknown when populated)."""

    # "Module 1" bundle. The API exposes four fields prefixed with
    # ``module1`` / ``grossModule1``. All four flip from ``null`` to a
    # concrete value the moment 1KOMMA5° provisions the bundle for the
    # account. The wrapper keeps the API's ``module1`` nomenclature.
    #
    # Working hypothesis (matches the first observed account, 2026-09-30):
    # this is the flat-rate grid-fee reduction under §14a EnWG "Modul 1"
    # per BNetzA BK6-22-300, granted automatically for accounts with an
    # iMSys plus a controllable consumption device (wallbox, heat pump,
    # PV battery) unless another module (2 or 3) was actively chosen.
    # The API value is the *net* amount; multiplying by 1.19 lands on
    # the gross figure the grid operator publishes for the tariff area
    # (author's account: API 121 EUR, published brutto 144 EUR).
    # Confirmation needs a second data point (different grid area).
    module1_provisioning_date: str | None
    """ISO date the ``module1`` bundle was provisioned. ``None`` until provisioning.

    Coincides with the iMSys installation date on the first observed account,
    matching §14a EnWG "Modul 1" (see class-level note)."""

    module1_active_days: int | None
    """Days ``module1`` was counted as active in the window. Currently mirrors
    the window length verbatim (1/7/30/180/365)."""

    module1_savings_per_year_eur: float | None
    """Annual net savings projected for ``module1``, in EUR. Constant across
    all five windows. Working hypothesis: net §14a Modul 1 flat-rate
    reduction; the tariff area's published brutto value is roughly 1.19×
    this figure."""

    module1_total_savings_eur: float | None
    """``module1`` savings accumulated over the window, in EUR.
    Computed by the API as ``module1_savings_per_year_eur × active_days / 365``."""

    # §14a EnWG "Modul 3" bundle (variable Netzentgelte HT/NT per
    # BK6-22-300). The backend started returning these fields in 2026-10
    # alongside Modul 1. All five flip from ``null`` to a concrete value
    # once Modul 3 is active for the site. The savings reflect how much
    # cheaper the variable grid-fee schedule (HT/NT) was in the window
    # compared to the flat ``comparisonGridFee`` tariff that would apply
    # without Modul 3.
    comparison_grid_fee_eur_per_kwh: float | None
    """Flat grid-fee reference tariff used as the Modul 3 comparison
    baseline, in EUR/kWh. ``None`` until the site opts into Modul 3."""

    comparison_grid_fees_total_eur: float | None
    """Grid fees the site would have paid in the window under the flat
    ``comparison_grid_fee`` tariff, in EUR. ``None`` until Modul 3."""

    variable_grid_fee_eur_per_kwh: float | None
    """Effective variable (HT/NT) grid-fee rate for the window, in
    EUR/kWh. Mapped from ``variableGridFee``; counterpart to
    ``comparison_grid_fee_eur_per_kwh``. ``None`` until Modul 3."""

    variable_grid_fees_total_eur: float | None
    """Grid fees actually incurred in the window under the variable
    (HT/NT) tariff of Modul 3, in EUR. ``None`` until Modul 3."""

    enwg14a_total_savings_eur: float | None
    """Combined §14a EnWG savings in the window (Modul 1 flat-rate
    reduction plus Modul 3 time-variable grid-fee savings), in EUR.
    ``None`` until the site participates in §14a."""

    module3_total_savings_eur: float | None
    """Modul 3 savings accumulated over the window, in EUR.
    Equals ``comparison_grid_fees_total_eur − variable_grid_fees_total_eur``
    when both are present. ``None`` until Modul 3."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HeartbeatPriceWindow":

        pv = data.get("pvProduction") or {}
        fi = data.get("gridFeedIn") or {}
        gc = data.get("gridConsumption") or {}
        return cls(
            pv_produced_kwh=_val(pv.get("energyProduced")),
            pv_production_cost_eur=_amount(pv.get("cost")),
            pv_valuation_price_eur_per_kwh=_rate(pv.get("price")),
            grid_feed_in_kwh=_val(fi.get("energyFedIn")),
            grid_feed_in_compensation_eur=_amount(fi.get("compensation")),
            grid_feed_in_tariff_eur_per_kwh=_rate(fi.get("price")),
            grid_consumed_kwh=_val(gc.get("energyConsumed")),
            grid_consumption_cost_eur=_amount(gc.get("cost")),
            grid_consumption_price_eur_per_kwh=_rate(gc.get("price")),
            total_consumption_kwh=_val(data.get("totalConsumption")),
            total_energy_cost_eur=_amount(data.get("totalEnergyCost")),
            heartbeat_price_eur_per_kwh=_rate(data.get("heartbeatPrice")),
            comparison_tariff_eur_per_kwh=_rate(data.get("comparisonTariff")),
            grid_electricity_cost_eur=_amount(data.get("gridElectricityCost")),
            energy_tax_reduction_eur=_amount(data.get("energyTaxReduction")),
            fixed_costs_and_savings_eur=_amount(data.get("fixedCostsAndSavings")),
            vat=float(data.get("vat", 0)),
            should_report_implausible_pv_and_feed_in=bool(
                data.get("shouldReportImplausiblePvAndFeedIn")
            ),
            should_report_overridden_pv_cost=bool(
                data.get("shouldReportOverriddenPvCost")
            ),
            uses_feed_in_earnings_as_hb_price=bool(
                data.get("usesFeedInEarningsAsHbPrice")
            ),
            feed_in_discrepancy=data.get("feedInDiscrepancy"),
            peak_shaving_savings_raw=data.get("peakShavingSavings"),
            swedish_costs_and_savings_raw=data.get("swedishCostsAndSavings"),
            module1_provisioning_date=data.get("module1ProvisioningDate"),
            module1_active_days=data.get("module1ActiveDaysCount"),
            module1_savings_per_year_eur=_amount(
                data.get("grossModule1SavingsPerYear")
            ),
            module1_total_savings_eur=_amount(data.get("grossModule1TotalSavings")),
            comparison_grid_fee_eur_per_kwh=_amount(data.get("comparisonGridFee")),
            comparison_grid_fees_total_eur=_amount(data.get("comparisonGridFeesTotal")),
            variable_grid_fee_eur_per_kwh=_amount(data.get("variableGridFee")),
            variable_grid_fees_total_eur=_amount(data.get("variableGridFeesTotal")),
            enwg14a_total_savings_eur=_amount(data.get("enwg14aTotalSavings")),
            module3_total_savings_eur=_amount(data.get("module3SavingsTotal")),
            raw=data,
        )


@dataclass
class HeartbeatPrices:
    """Financial breakdown across five aggregation windows.

    Returned by :meth:`~onekommafive.System.get_heartbeat_prices`
    (``GET /api/v3/heartbeat-prices?siteId={id}``). Each window carries
    PV production, grid feed-in, grid consumption, site totals and the
    effective Heartbeat per-kWh price for a trailing period ending "now".

    Windows: :attr:`day`, :attr:`week`, :attr:`month`, :attr:`half_year`,
    :attr:`year`. All have the identical :class:`HeartbeatPriceWindow`
    shape.

    See :class:`HeartbeatPriceWindow` for the VAT convention and the
    three distinct price semantics.
    """

    day: HeartbeatPriceWindow
    week: HeartbeatPriceWindow
    month: HeartbeatPriceWindow
    half_year: HeartbeatPriceWindow
    """Trailing 6-month window (API field: ``halfYear``)."""

    year: HeartbeatPriceWindow

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HeartbeatPrices":
        return cls(
            day=HeartbeatPriceWindow.from_dict(data.get("day") or {}),
            week=HeartbeatPriceWindow.from_dict(data.get("week") or {}),
            month=HeartbeatPriceWindow.from_dict(data.get("month") or {}),
            half_year=HeartbeatPriceWindow.from_dict(data.get("halfYear") or {}),
            year=HeartbeatPriceWindow.from_dict(data.get("year") or {}),
            raw=data,
        )

    def module3_savings(self, window: str = "month") -> float | None:
        """Return the §14a EnWG Modul 3 savings for ``window`` in EUR.

        Modul 3 switches the site's grid fees from the flat BK6-22-300
        reference tariff to the time-variable HT/NT schedule; the savings
        are how much lower the variable tariff was in the window.

        Args:
            window: One of ``"day"``, ``"week"``, ``"month"``,
                ``"half_year"`` or ``"year"``. Defaults to ``"month"``.

        Returns:
            The savings in EUR, or ``None`` when the site does not
            participate in Modul 3 (API field absent / null).

        Raises:
            ValueError: If ``window`` is not one of the five supported names.
        """
        try:
            win: HeartbeatPriceWindow = getattr(self, window)
        except AttributeError as exc:
            raise ValueError(
                f"Unknown window {window!r}; expected one of "
                "'day', 'week', 'month', 'half_year', 'year'"
            ) from exc
        if not isinstance(win, HeartbeatPriceWindow):
            raise ValueError(
                f"Unknown window {window!r}; expected one of "
                "'day', 'week', 'month', 'half_year', 'year'"
            )
        return win.module3_total_savings_eur
