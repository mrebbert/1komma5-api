"""Market price models (``/api/v5/systems/{id}/charts/market-prices``)."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PriceCustomizations:
    """User-configured energy prices for a system.

    Returned by :meth:`~onekommafive.System.get_price_customizations`
    (``GET /api/v2/systems/{id}/price-customizations``).
    """

    grid_energy_price_eur_per_kwh: float | None
    """User-configured grid electricity price in EUR/kWh (e.g. ``0.3039``)."""

    comparison_energy_price_eur_per_kwh: float | None
    """User-configured grid-supplier comparison price in EUR/kWh."""

    monthly_base_price_eur: float | None
    """Monthly base fee in EUR (e.g. ``13.90``)."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PriceCustomizations":
        def _amount(node: dict[str, Any] | None) -> float | None:
            if not node:
                return None
            price = node.get("price") if "price" in node else node
            amt = price.get("amount") if price else None
            return float(amt) if amt is not None else None

        return cls(
            grid_energy_price_eur_per_kwh=_amount(data.get("gridEnergyPrice")),
            comparison_energy_price_eur_per_kwh=_amount(
                data.get("comparisonEnergyPrice")
            ),
            monthly_base_price_eur=_amount(data.get("monthlyBasePrice")),
            raw=data,
        )


@dataclass
class ComparisonPrice:
    """Site's grid-supplier comparison price (single value).

    Returned by :meth:`~onekommafive.System.get_comparison_price`
    (``GET /api/v2/comparison-price?siteId={id}``). Basis for
    "savings vs. grid supplier" calculations.
    """

    price_eur_per_kwh: float | None
    """Comparison price in EUR/kWh (e.g. ``0.274``)."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ComparisonPrice":
        cp = data.get("comparisonPrice") or {}
        price = cp.get("price") or {}
        amt = price.get("amount")
        return cls(
            price_eur_per_kwh=float(amt) if amt is not None else None,
            raw=data,
        )


@dataclass
class PriceGuarantee:
    """Contractual electricity-price guarantee.

    Returned by :meth:`~onekommafive.System.get_price_guarantee`. The BFF
    route serves short keys (``value``/``unit``/``version``); the direct
    route on the ``customer-identity`` host keeps the legacy
    ``priceGuarantee*`` keys. Both are accepted.
    """

    value: float | None
    """Guaranteed price value (e.g. ``12`` — see :attr:`unit` for units)."""

    unit: str | None
    """Unit of the guarantee, e.g. ``"ct/kWh"``."""

    version: str | None
    """Guarantee scheme identifier, e.g. ``"DE_PRICE_GUARANTEE_V2"``."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PriceGuarantee":
        val = data.get("value", data.get("priceGuaranteeValue"))
        return cls(
            value=float(val) if val is not None else None,
            unit=data.get("unit", data.get("priceGuaranteeUnit")),
            version=data.get("version", data.get("priceGuaranteeVersion")),
            raw=data,
        )


def _amount(node: dict[str, Any] | None) -> float | None:
    """Extract ``amount`` as float from a ``{amount, currency}`` node."""
    if not node:
        return None
    a = node.get("amount")
    return float(a) if a is not None else None


@dataclass
class DayCostBreakdown:
    """Cost or earnings totals for the queried day, broken down by what
    is included in the figure.

    Returned nested under :attr:`MarketPrices.day_supply_cost_total` and
    :attr:`MarketPrices.day_feed_in_earnings_total` since the 2026-12
    rollout. All values are in **EUR** (not EUR/kWh); ``None`` when the
    API omits the variant.
    """

    without_vat: float | None
    """Total net cost / earnings for the day, in EUR."""

    with_vat: float | None
    """Total gross cost / earnings for the day, in EUR."""

    with_grid_cost: float | None
    """Total net cost / earnings including grid-cost components, in EUR."""

    with_grid_cost_and_vat: float | None
    """Total gross cost / earnings including grid-cost components, in EUR."""

    with_grid_fees: float | None = None
    """Total net cost / earnings including grid fees (supply only; feed-in
    does not carry this variant)."""

    with_levies: float | None = None
    """Total net cost / earnings including levies (supply only; feed-in
    does not carry this variant)."""

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "DayCostBreakdown":
        """Build a :class:`DayCostBreakdown` from the nested ``dayTotals.*`` dict."""
        if not data:
            return cls(
                without_vat=None,
                with_vat=None,
                with_grid_cost=None,
                with_grid_cost_and_vat=None,
            )
        return cls(
            without_vat=_amount(data.get("withoutVat")),
            with_vat=_amount(data.get("withVat")),
            with_grid_cost=_amount(data.get("withGridCost")),
            with_grid_cost_and_vat=_amount(data.get("withGridCostAndVat")),
            with_grid_fees=_amount(data.get("withGridFees")),
            with_levies=_amount(data.get("withLevies")),
        )


@dataclass
class MarketPrices:
    """Electricity market price data for a time range.

    Returned by :meth:`~onekommafive.System.get_prices`.  All price values are
    in **EUR/kWh** as provided by the API (v5).

    The summary fields ``*_with_grid_costs`` and ``*_all_in`` are set to
    ``float("nan")`` when the API does not deliver the corresponding block
    (``energyMarketWithGridCosts`` / ``energyMarketWithGridCostsAndVat``).
    Use ``math.isnan(value)`` to check for missing summaries.
    """

    # ------------------------------------------------------------------
    # Spot-only summary (energyMarket)
    # ------------------------------------------------------------------

    average_price: float
    """Average raw spot price over the requested period, in EUR/kWh."""

    highest_price: float
    """Highest hourly raw spot price in the period, in EUR/kWh."""

    lowest_price: float
    """Lowest hourly raw spot price in the period, in EUR/kWh."""

    # ------------------------------------------------------------------
    # Spot + grid costs summary (energyMarketWithGridCosts)
    # ------------------------------------------------------------------

    average_price_with_grid_costs: float
    """Average spot + grid cost price over the period, in EUR/kWh."""

    highest_price_with_grid_costs: float
    """Highest spot + grid cost price in the period, in EUR/kWh."""

    lowest_price_with_grid_costs: float
    """Lowest spot + grid cost price in the period, in EUR/kWh."""

    # ------------------------------------------------------------------
    # All-in summary incl. VAT (energyMarketWithGridCostsAndVat)
    # ------------------------------------------------------------------

    average_price_all_in: float
    """Average all-in price (spot + grid + VAT) over the period, in EUR/kWh."""

    highest_price_all_in: float
    """Highest all-in price (spot + grid + VAT) in the period, in EUR/kWh."""

    lowest_price_all_in: float
    """Lowest all-in price (spot + grid + VAT) in the period, in EUR/kWh."""

    # ------------------------------------------------------------------
    # Per-slot timeseries
    # ------------------------------------------------------------------

    prices: dict[str, float]
    """Raw spot prices keyed by ISO-8601 timestamp, in EUR/kWh."""

    prices_with_vat: dict[str, float]
    """Spot prices including VAT keyed by ISO-8601 timestamp, in EUR/kWh."""

    prices_with_grid_costs: dict[str, float]
    """Spot + grid cost prices keyed by ISO-8601 timestamp, in EUR/kWh."""

    prices_with_grid_costs_and_vat: dict[str, float]
    """All-in prices (spot + grid + VAT) keyed by ISO-8601 timestamp, in EUR/kWh."""

    grid_consumption: dict[str, float]
    """Actual grid energy consumed per slot, keyed by ISO-8601 timestamp, in kWh."""

    grid_feed_in: dict[str, float]
    """Actual grid energy fed in per slot, keyed by ISO-8601 timestamp, in kWh."""

    enwg14a_grid_fee: dict[str, float]
    """§14a-EnWG-Modul-3-Netzentgelt pro 15-Min-Slot als Dict
    ``{slot_end_iso: eur_per_kwh}`` (netto), slot-aligned zu ``prices``.
    Leer bei Sites, die noch kein Modul 3 beziehen (Modul 1 oder nicht
    provisioniert). Modul 1 ist eine jährliche Pauschale und hat keine
    per-slot-Komponente. Introduced in API v5."""

    enwg14a_grid_fee_with_vat: dict[str, float]
    """§14a-EnWG-Modul-3-Netzentgelt pro 15-Min-Slot als Dict
    ``{slot_end_iso: eur_per_kwh}`` (brutto), slot-aligned zu ``prices``.
    Leer bei Sites, die noch kein Modul 3 beziehen (Modul 1 oder nicht
    provisioniert). Modul 1 ist eine jährliche Pauschale und hat keine
    per-slot-Komponente. Introduced in API v5."""

    # ------------------------------------------------------------------
    # Grid cost constants
    # ------------------------------------------------------------------

    grid_costs_total: float
    """Total grid costs including VAT (constant component), in EUR/kWh."""

    vat: float
    """VAT multiplier applied to prices (e.g. ``0.19`` for 19 %)."""

    uses_fallback_grid_costs: bool
    """``True`` when the API fell back to default grid cost values."""

    grid_cost_energy_tax: float | None
    """Energy tax component of grid costs, in EUR/kWh (excl. VAT)."""

    grid_cost_purchasing: float | None
    """Purchasing cost component of grid costs, in EUR/kWh (excl. VAT)."""

    grid_cost_fixed_tariff: float | None
    """Fixed tariff component of grid costs, in EUR/kWh (excl. VAT)."""

    grid_cost_dynamic_markup: float | None
    """Dynamic markup component of grid costs, in EUR/kWh (excl. VAT)."""

    grid_cost_feed_in_remuneration_adj: float | None
    """Feed-in remuneration adjustment component of grid costs, in EUR/kWh (excl. VAT)."""

    day_supply_cost_total: DayCostBreakdown
    """Day-level supply-cost totals, broken down by what the figure
    includes. Added in the 2026-12 rollout. See
    :class:`DayCostBreakdown`."""

    day_feed_in_earnings_total: DayCostBreakdown
    """Day-level feed-in earnings totals, broken down by what the figure
    includes. Added in the 2026-12 rollout."""

    raw: dict[str, Any] = field(repr=False)
    """The complete raw API response."""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MarketPrices":
        """Construct a :class:`MarketPrices` from a raw API response dictionary."""
        em = data["energyMarket"]
        emg = data.get("energyMarketWithGridCosts", {})
        emgv = data.get("energyMarketWithGridCostsAndVat", {})
        ts = data["timeseries"]
        gc = data.get("gridCostsComponents", {})

        def _price(node: dict[str, Any], key: str) -> float:
            return float(node[key]["price"]["amount"])

        def _component(node: dict[str, Any], key: str) -> float | None:
            entry = node.get(key)
            return float(entry["price"]["amount"]) if entry else None

        def _ts_field(key: str) -> dict[str, float]:
            return {
                t: float(v[key])
                for t, v in ts.items()
                if key in v and v[key] is not None
            }

        return cls(
            average_price=_price(em, "averagePrice"),
            highest_price=_price(em, "highestPrice"),
            lowest_price=_price(em, "lowestPrice"),
            average_price_with_grid_costs=_price(emg, "averagePrice")
            if emg
            else float("nan"),
            highest_price_with_grid_costs=_price(emg, "highestPrice")
            if emg
            else float("nan"),
            lowest_price_with_grid_costs=_price(emg, "lowestPrice")
            if emg
            else float("nan"),
            average_price_all_in=_price(emgv, "averagePrice") if emgv else float("nan"),
            highest_price_all_in=_price(emgv, "highestPrice") if emgv else float("nan"),
            lowest_price_all_in=_price(emgv, "lowestPrice") if emgv else float("nan"),
            prices=_ts_field("marketPrice"),
            prices_with_vat=_ts_field("marketPriceWithVat"),
            prices_with_grid_costs=_ts_field("marketPriceWithGridCost"),
            prices_with_grid_costs_and_vat=_ts_field("marketPriceWithGridCostAndVat"),
            grid_consumption=_ts_field("gridConsumption"),
            grid_feed_in=_ts_field("gridFeedIn"),
            enwg14a_grid_fee=_ts_field("enwg14aGridFee"),
            enwg14a_grid_fee_with_vat=_ts_field("enwg14aGridFeeWithVat"),
            grid_costs_total=float(data["gridCostsTotal"]["price"]["amount"]),
            vat=float(data["vat"]),
            uses_fallback_grid_costs=bool(data["usesFallbackGridCosts"]),
            grid_cost_energy_tax=_component(gc, "energyTax"),
            grid_cost_purchasing=_component(gc, "purchasingCost"),
            grid_cost_fixed_tariff=_component(gc, "fixedTariff"),
            grid_cost_dynamic_markup=_component(gc, "dynamicMarkup"),
            grid_cost_feed_in_remuneration_adj=_component(
                gc, "feedInRemunerationAdjustment"
            ),
            day_supply_cost_total=DayCostBreakdown.from_dict(
                (data.get("dayTotals") or {}).get("supplyCostTotal")
            ),
            day_feed_in_earnings_total=DayCostBreakdown.from_dict(
                (data.get("dayTotals") or {}).get("feedInEarningsTotal")
            ),
            raw=data,
        )
