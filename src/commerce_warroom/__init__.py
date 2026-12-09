"""MENA E-Commerce AI War-Room — Egypt, Saudi Arabia & UAE Commerce Operations OS."""

from .analytics import WarRoomAnalytics
from .cart_recovery_agent import CartRecoveryAgent
from .catalog_seo_optimizer import CatalogSEOOptimizer
from .cod_fraud_scorer import CODFraudScorer
from .margin_pricing_engine import MarginPricingEngine
from .models import (
    COUNTRY_PROFILES,
    CatalogProductInput,
    CODOrderInput,
    CountryProfile,
    UnitEconomicsInput,
    convert_currency,
    get_country_profile,
)

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "COUNTRY_PROFILES",
    "CountryProfile",
    "CODOrderInput",
    "UnitEconomicsInput",
    "CatalogProductInput",
    "CODFraudScorer",
    "MarginPricingEngine",
    "CartRecoveryAgent",
    "CatalogSEOOptimizer",
    "WarRoomAnalytics",
    "get_country_profile",
    "convert_currency",
]
