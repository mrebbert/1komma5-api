"""Customer subscription / contract models (``/api/v4/customers/{cid}/subscriptions``)."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgreedTerm:
    """One revision of the commercial terms agreed for a subscription.

    Element of :attr:`Subscription.agreed_terms`. Observed from
    2026-11-05 on ``GET /api/v4/customers/{cid}/subscriptions``: each
    contract carries a list of such revisions, the current one has
    ``effective_until=None``.
    """

    id: str
    """Terms revision UUID."""

    product_subscription_id: str | None
    """UUID of the subscription these terms belong to."""

    revision: int | None
    """Revision counter, increasing per change of terms."""

    reason: str | None
    """Reason for this revision (enum string as sent by the API)."""

    price_amount_minor: int | None
    """Price in minor currency units (cent)."""

    price_currency: str | None
    """Currency code of the price."""

    billing_frequency: str | None
    """Billing frequency, e.g. ``"MONTHLY"``."""

    renewal: str | None
    """Renewal mode, e.g. ``"AUTOMATIC"``."""

    notice_period_interval: str | None
    """Notice-period unit, e.g. ``"MONTHS"``."""

    notice_period_number: int | None
    """Notice-period value."""

    effective_from: str | None
    """ISO-8601 start of validity."""

    effective_until: str | None
    """ISO-8601 end of validity; ``None`` for the current revision."""

    terms_and_conditions: list[dict[str, str]]
    """Documents of this revision as ``{"name", "link", "documentVersion"}``."""

    raw: dict[str, Any] = field(repr=False)
    """The complete raw terms dictionary (incl. ``planId``, ``planRevision``,
    ``productTerms``, ``entitlements``, timestamps)."""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AgreedTerm":
        return cls(
            id=data["id"],
            product_subscription_id=data.get("productSubscriptionId"),
            revision=data.get("revision"),
            reason=data.get("reason"),
            price_amount_minor=data.get("priceAmountMinor"),
            price_currency=data.get("priceCurrency"),
            billing_frequency=data.get("billingFrequency"),
            renewal=data.get("renewal"),
            notice_period_interval=data.get("noticePeriodInterval"),
            notice_period_number=data.get("noticePeriodNumber"),
            effective_from=data.get("effectiveFrom"),
            effective_until=data.get("effectiveUntil"),
            terms_and_conditions=list(data.get("termsAndConditions") or []),
            raw=data,
        )


@dataclass
class Subscription:
    """One customer contract — a subscription to a 1KOMMA5° service.

    Returned as part of :class:`SubscriptionsList` by
    :meth:`~onekommafive.System.get_subscriptions`.

    **Scope note**: this wrapper maps only the universal contract
    metadata that's useful for dashboards and monitoring (type, status,
    price, dates, notice period, terms link) plus a small set of
    non-PII DYNAMIC_PULSE contract-identity fields.

    The raw response also carries the payment IBAN, delivery / billing
    addresses, CRM identifiers (Zoho / Lumenaza), an embedded
    ``metadata.payload`` block with the full Zoho booking record, and a
    ``statusHistory`` list — **all sensitive PII**. Those fields are
    deliberately not mapped to attributes and stay accessible via
    :attr:`raw` for callers who genuinely need them.

    Observed subscription types (extensible):

    - ``DYNAMIC_PULSE`` — electricity contract (variable price)
    - ``SMART_METER`` — metering-service contract (24-month notice period)
    - ``HEARTBEAT`` — platform-access contract (0 EUR)
    - ``ENERGY_TRADER`` — trading service (typ. 14.99 EUR / month)
    """

    id: str
    """Subscription UUID."""

    type: str
    """Contract type, see class docstring for observed values."""

    status: str
    """Contract status, e.g. ``"ACTIVE"``."""

    site_id: str | None
    """UUID of the site this contract applies to."""

    customer_id: str | None
    """UUID of the owning customer."""

    price_eur: float | None
    """Monthly price in EUR. ``0`` for platform contracts, ``None`` for
    SMART_METER (billed differently)."""

    currency: str | None
    """Currency code — ``"EURO"`` observed."""

    billing_frequency: str | None
    """Billing frequency, e.g. ``"MONTHLY"``."""

    start_date: str | None
    """Contract start (ISO-8601 or ``None`` for SMART_METER)."""

    end_date: str | None
    """Contract end (``None`` when open-ended)."""

    signed_date: str | None
    """Signature date (ISO-8601)."""

    created_at: str | None
    updated_at: str | None

    notice_period_interval: str | None
    """Notice-period unit, e.g. ``"MONTHS"``."""

    notice_period_number: int | None
    """Notice-period value (e.g. ``1`` or ``24``)."""

    renewal: str | None
    """Renewal mode, e.g. ``"AUTOMATIC"`` / ``"MANUAL"``."""

    payment_method: str | None
    """Payment method enum, e.g. ``"DIRECT_DEBIT"`` / ``"NO_PAYMENT"``.
    **Only the method enum is mapped — the actual IBAN and payment
    contact are kept in :attr:`raw` (PII).**"""

    country_code: str | None
    """ISO country code, e.g. ``"DE"``."""

    # DYNAMIC_PULSE-only contract-identity fields.
    # Removed from the response with the v4 migration on 2027-01-01;
    # still listed here so source-level callers do not see a break.
    # Slated for removal in the next major version.
    electricity_contract_number: str | None
    """Electricity contract number (DYNAMIC_PULSE only).

    Not present in ``/api/v4/customers/{cid}/subscriptions``; kept for
    source compatibility and always ``None`` on v4+ responses.
    """

    market_location_id: str | None
    """German market location ID (MaLo) — DYNAMIC_PULSE only.

    Not present in ``/api/v4/customers/{cid}/subscriptions``; kept for
    source compatibility and always ``None`` on v4+ responses.
    """

    # v3/v4 contract identity — the Lumenaza plan/product pair for
    # DYNAMIC_PULSE contracts, ``None`` elsewhere.
    plan_id: str | None
    """Plan UUID (Lumenaza plan identifier)."""

    plan_key: str | None
    """Plan key (human-readable Lumenaza identifier, e.g. ``"dynamic-pulse"``)."""

    product_id: str | None
    """Product UUID."""

    product_key: str | None
    """Product key (human-readable product identifier)."""

    price_guarantee_value: float | None
    """Guaranteed price value (DYNAMIC_PULSE only)."""

    price_guarantee_unit: str | None
    """Unit for the guaranteed price, e.g. ``"ct/kWh"``."""

    price_guarantee_version: str | None
    """Guarantee scheme identifier, e.g. ``"DE_PRICE_GUARANTEE_V2"``."""

    terms_and_conditions_url: str | None
    """User-facing terms-and-conditions URL for this contract."""

    raw: dict[str, Any] = field(repr=False)
    """The full raw contract record, including all PII-heavy fields
    (paymentIban, addresses, CRM IDs, metadata.payload, statusHistory)."""

    agreed_terms: list[AgreedTerm] = field(default_factory=list)
    """Revisions of the agreed commercial terms (price, notice period,
    terms documents). Empty on responses that predate the field."""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Subscription":
        return cls(
            id=data["id"],
            type=data.get("type", ""),
            status=data.get("status", ""),
            site_id=data.get("siteId"),
            customer_id=data.get("customerId"),
            price_eur=data.get("price"),
            currency=data.get("currency"),
            billing_frequency=data.get("billingFrequency"),
            start_date=data.get("startDate"),
            end_date=data.get("endDate"),
            signed_date=data.get("signedDate"),
            created_at=data.get("createdAt"),
            updated_at=data.get("updatedAt"),
            notice_period_interval=data.get("noticePeriodInterval"),
            notice_period_number=data.get("noticePeriodNumber"),
            renewal=data.get("renewal"),
            payment_method=data.get("paymentMethod"),
            country_code=data.get("countryCode"),
            electricity_contract_number=data.get("electricityContractNumber"),
            market_location_id=data.get("marketLocationId"),
            plan_id=data.get("planId"),
            plan_key=data.get("planKey"),
            product_id=data.get("productId"),
            product_key=data.get("productKey"),
            price_guarantee_value=data.get("priceGuaranteeValue"),
            price_guarantee_unit=data.get("priceGuaranteeUnit"),
            price_guarantee_version=data.get("priceGuaranteeVersion"),
            terms_and_conditions_url=data.get("termsAndConditionsLink"),
            raw=data,
            agreed_terms=[
                AgreedTerm.from_dict(t) for t in data.get("agreedTerms") or []
            ],
        )


@dataclass
class SubscriptionsList:
    """All customer subscriptions with pagination metadata.

    Returned by :meth:`~onekommafive.System.get_subscriptions`
    (``GET /api/v4/customers/{cid}/subscriptions`` on the
    ``customer-identity`` host).
    """

    subscriptions: list[Subscription]
    """Individual contracts (usually one per service type)."""

    total_items: int
    """Total contracts available; ``0`` on responses that omit pagination."""

    page_index: int
    page_size: int
    total_pages: int

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SubscriptionsList":
        return cls(
            subscriptions=[Subscription.from_dict(s) for s in data.get("data") or []],
            total_items=int(data.get("totalItems", 0)),
            page_index=int(data.get("pageIndex", 0)),
            page_size=int(data.get("pageSize", 0)),
            total_pages=int(data.get("totalPages", 0)),
            raw=data,
        )


@dataclass
class SubscriptionEligibility:
    """Whether the account qualifies for one 1KOMMA5°Care add-on subscription.

    One entry per upsell product offered by the backend. Eligibility is
    gated by a per-sales-order ``eligibility1K5Care`` tag maintained in
    1KOMMA5°'s CRM; the ``reason`` carries the backend's explanation
    when ``eligible`` is ``False``.
    """

    type: str
    """Add-on product identifier. Observed values: ``PV_SERVICE``,
    ``MAINTENANCE_HEAT_PUMP``, ``HEARTBEAT_AI``. New types may appear
    as 1KOMMA5° ships more add-ons; the field is a free-form string."""

    eligible: bool
    """``True`` when the account may purchase this add-on."""

    reason: str | None
    """Backend-provided explanation. Typically only populated when
    ``eligible`` is ``False`` (a CRM-side gating condition)."""

    plan: str | None
    """Variant selector within ``type``. Added in the v2 rollout alongside
    the ``HEARTBEAT_AI`` type so the response can list more than one
    plan per product (e.g. ``HEARTBEAT_AI_DE_FEED_IN_TARIFF`` vs
    ``HEARTBEAT_AI_DE_DIRECT_MARKETING``). ``None`` for the long-standing
    ``PV_SERVICE`` / ``MAINTENANCE_HEAT_PUMP`` entries."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SubscriptionEligibility":
        return cls(
            type=data.get("type", ""),
            eligible=bool(data.get("eligible", False)),
            reason=data.get("reason"),
            plan=data.get("plan"),
            raw=data,
        )


@dataclass
class SubscriptionEligibilityList:
    """Add-on-subscription eligibility list for a site.

    Returned by :meth:`~onekommafive.System.get_subscription_eligibility`
    (``GET /api/v1/sites/{id}/subscription-eligibility``).
    """

    subscriptions: list[SubscriptionEligibility]
    """One entry per add-on product the backend currently offers."""

    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SubscriptionEligibilityList":
        return cls(
            subscriptions=[
                SubscriptionEligibility.from_dict(s)
                for s in data.get("subscriptions") or []
            ],
            raw=data,
        )

    def eligible_types(self) -> set[str]:
        """Return the ``type`` codes for which the account is eligible."""
        return {s.type for s in self.subscriptions if s.eligible}
