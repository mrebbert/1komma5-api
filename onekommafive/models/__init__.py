"""Typed data models returned by the 1KOMMA5° API.

This package re-exports all model classes so existing
``from onekommafive.models import X`` imports continue to work after the
domain-based split introduced in this refactor.
"""

from .analytics import (
    EnergyTrader,
    HeartbeatAiSummary,
    HeartbeatPrices,
    HeartbeatPriceWindow,
    ImpactOverview,
    MonthlyTradingSavings,
)
from .customer import Customer
from .ems import EmsManualDevice, EmsSettings
from .energy import EnergyData, EnergySlot, HeartbeatSavings
from .ev import (
    ActiveChargingSession,
    ChargingMode,
    ChargingSessionsForMonth,
    CompletedChargingSession,
    EvChargingHistory,
    MonthlyChargingSummary,
    Wallbox,
)
from .live import LiveEvCharger, LiveHeatPump, LiveOverview
from .meta import SupportedVersions, VersionInfo
from .notifications import (
    Notification,
    NotificationChannelSettings,
    NotificationSettings,
    NotificationsList,
)
from .optimizations import OptimizationEvent, OptimizationEvents, SelfSufficiencyEvents
from .prices import (
    ComparisonPrice,
    DayCostBreakdown,
    MarketPrices,
    PriceCustomizations,
    PriceGuarantee,
)
from .sites import (
    Asset,
    Enwg14aModule,
    SiteDetails,
    SiteStatus,
    SiteSystemInfo,
    SmartMeter,
)
from .subscriptions import (
    AgreedTerm,
    Subscription,
    SubscriptionEligibility,
    SubscriptionEligibilityList,
    SubscriptionsList,
)
from .system import DeviceGateway, SystemCustomer, SystemDetails, SystemInfo
from .user import ConnectedSystem, User
from .weather import WEATHER_SYMBOLS, WeatherData, WeatherDay, WeatherSlot

__all__ = [
    "WEATHER_SYMBOLS",
    "ActiveChargingSession",
    "Asset",
    "ChargingMode",
    "ChargingSessionsForMonth",
    "ComparisonPrice",
    "CompletedChargingSession",
    "ConnectedSystem",
    "Customer",
    "DayCostBreakdown",
    "DeviceGateway",
    "EmsManualDevice",
    "EmsSettings",
    "EnergyData",
    "EnergySlot",
    "EnergyTrader",
    "Enwg14aModule",
    "EvChargingHistory",
    "HeartbeatAiSummary",
    "HeartbeatPrices",
    "HeartbeatPriceWindow",
    "HeartbeatSavings",
    "ImpactOverview",
    "LiveEvCharger",
    "LiveHeatPump",
    "LiveOverview",
    "MarketPrices",
    "MonthlyChargingSummary",
    "MonthlyTradingSavings",
    "Notification",
    "NotificationChannelSettings",
    "NotificationSettings",
    "NotificationsList",
    "OptimizationEvent",
    "OptimizationEvents",
    "PriceCustomizations",
    "PriceGuarantee",
    "SelfSufficiencyEvents",
    "SiteDetails",
    "SiteStatus",
    "SiteSystemInfo",
    "SmartMeter",
    "AgreedTerm",
    "Subscription",
    "SubscriptionEligibilityList",
    "SubscriptionEligibility",
    "SubscriptionsList",
    "SupportedVersions",
    "SystemCustomer",
    "SystemDetails",
    "SystemInfo",
    "User",
    "VersionInfo",
    "Wallbox",
    "WeatherData",
    "WeatherDay",
    "WeatherSlot",
]
