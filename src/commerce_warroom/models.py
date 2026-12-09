"""Domain models, MENA country/tax/logistics profiles, and Arabic text utilities."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Optional, Tuple


ARABIC_INDIC_MAP = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

ARABIC_DIACRITICS_RE = re.compile(r"[\u0617-\u061A\u064B-\u0652\u0670\u0640]")


def normalize_digits(text: str) -> str:
    """Convert Arabic-Indic and Eastern Arabic digits to ASCII digits."""
    if not text:
        return ""
    return str(text).translate(ARABIC_INDIC_MAP)


def normalize_arabic(text: str) -> str:
    """Normalize Arabic orthography (alef, ta-marbuta, ya, diacritics) and digits."""
    if not text:
        return ""
    cleaned = normalize_digits(text).strip().lower()
    cleaned = ARABIC_DIACRITICS_RE.sub("", cleaned)
    cleaned = (
        cleaned.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
        .replace("ؤ", "و")
        .replace("ئ", "ي")
    )
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


@dataclass(frozen=True)
class CountryProfile:
    """Authoritative MENA country tax, currency, telecom, and COD logistics profile."""

    code: str
    name_en: str
    name_ar: str
    currency: str
    currency_symbol: str
    vat_rate: float
    vat_label_en: str
    vat_label_ar: str
    dial_code: str
    utc_offset: int
    default_dialect: str
    mobile_regex: str
    default_shipping_cost: float
    default_return_shipping_cost: float
    default_cod_fee_fixed: float
    default_cod_fee_pct: float
    default_payment_gateway_pct: float
    default_packaging_cost: float
    avg_order_value: float
    high_value_cod_threshold: float
    fx_per_usd: float
    low_risk_zones: FrozenSet[str]
    medium_risk_zones: FrozenSet[str]
    high_risk_zones: FrozenSet[str]
    installment_providers: Tuple[str, ...]


COUNTRY_PROFILES: Dict[str, CountryProfile] = {
    "EG": CountryProfile(
        code="EG",
        name_en="Egypt",
        name_ar="مصر",
        currency="EGP",
        currency_symbol="ج.م",
        vat_rate=0.14,
        vat_label_en="Egypt 14% VAT",
        vat_label_ar="ضريبة القيمة المضافة 14% (مصر)",
        dial_code="+20",
        utc_offset=2,
        default_dialect="eg",
        mobile_regex=r"^(?:0020|\+?20)?0?(1[0125]\d{8})$",
        default_shipping_cost=65.0,
        default_return_shipping_cost=55.0,
        default_cod_fee_fixed=15.0,
        default_cod_fee_pct=0.015,
        default_payment_gateway_pct=0.025,
        default_packaging_cost=18.0,
        avg_order_value=1250.0,
        high_value_cod_threshold=3500.0,
        fx_per_usd=50.0,
        low_risk_zones=frozenset(
            {
                "cairo",
                "giza",
                "alexandria",
                "new cairo",
                "maadi",
                "nasr city",
                "zamalek",
                "heliopolis",
                "sheikh zayed",
                "6th of october",
                "october",
                "dokki",
                "mohandessin",
                "القاهره",
                "الجيزه",
                "الاسكندريه",
                "اسكندريه",
                "المعادي",
                "التجمع",
                "القاهره الجديده",
                "مدينه نصر",
                "مصر الجديده",
                "الزمالك",
                "الشيخ زايد",
                "اكتوبر",
                "6 اكتوبر",
                "الدقي",
                "المهندسين",
            }
        ),
        medium_risk_zones=frozenset(
            {
                "tanta",
                "gharbia",
                "mansoura",
                "dakahlia",
                "sharqia",
                "zagazig",
                "monufia",
                "qalyubia",
                "banha",
                "ismailia",
                "suez",
                "port said",
                "damietta",
                "beheira",
                "damanhour",
                "kafr el sheikh",
                "fayoum",
                "beni suef",
                "طنطا",
                "الغربيه",
                "المنصوره",
                "الدقهليه",
                "الشرقيه",
                "الزقازيق",
                "المنوفيه",
                "القليوبيه",
                "بنها",
                "الاسماعيليه",
                "السويس",
                "بورسعيد",
                "دمياط",
                "البحيره",
                "دمنهور",
                "كفر الشيخ",
                "الفيوم",
                "بني سويف",
            }
        ),
        high_risk_zones=frozenset(
            {
                "aswan",
                "luxor",
                "sohag",
                "qena",
                "minya",
                "assiut",
                "asyut",
                "matrouh",
                "marsa matrouh",
                "red sea",
                "hurghada",
                "sinai",
                "north sinai",
                "south sinai",
                "sharm el sheikh",
                "arish",
                "new valley",
                "kharga",
                "اسوان",
                "الاقصر",
                "سوهاج",
                "قنا",
                "المنيا",
                "اسيوط",
                "مطروح",
                "مرسي مطروح",
                "البحر الاحمر",
                "الغردقه",
                "سيناء",
                "شمال سيناء",
                "جنوب سيناء",
                "شرم الشيخ",
                "العريش",
                "الوادي الجديد",
            }
        ),
        installment_providers=("ValU", "Sympl", "Souhoola", "InstaPay"),
    ),
    "SA": CountryProfile(
        code="SA",
        name_en="Saudi Arabia",
        name_ar="المملكة العربية السعودية",
        currency="SAR",
        currency_symbol="ر.س",
        vat_rate=0.15,
        vat_label_en="ZATCA 15% VAT",
        vat_label_ar="ضريبة القيمة المضافة 15% (هيئة الزكاة ZATCA)",
        dial_code="+966",
        utc_offset=3,
        default_dialect="gulf",
        mobile_regex=r"^(?:00966|\+?966)?0?(5[03456789]\d{7})$",
        default_shipping_cost=24.0,
        default_return_shipping_cost=18.0,
        default_cod_fee_fixed=12.0,
        default_cod_fee_pct=0.0,
        default_payment_gateway_pct=0.022,
        default_packaging_cost=4.5,
        avg_order_value=320.0,
        high_value_cod_threshold=900.0,
        fx_per_usd=3.75,
        low_risk_zones=frozenset(
            {
                "riyadh",
                "jeddah",
                "dammam",
                "khobar",
                "al khobar",
                "dhahran",
                "makkah",
                "mecca",
                "madinah",
                "medina",
                "الرياض",
                "جده",
                "الدمام",
                "الخبر",
                "الظهران",
                "مكه",
                "مكه المكرمه",
                "المدينه",
                "المدينه المنوره",
            }
        ),
        medium_risk_zones=frozenset(
            {
                "qassim",
                "buraydah",
                "buraidah",
                "unaizah",
                "taif",
                "abha",
                "khamis mushait",
                "hail",
                "jubail",
                "yanbu",
                "hofuf",
                "ahsa",
                "al ahsa",
                "kharj",
                "القصيم",
                "بريده",
                "عنيزه",
                "الطائف",
                "ابها",
                "خميس مشيط",
                "حائل",
                "الجبيل",
                "ينبع",
                "الهفوف",
                "الاحساء",
                "الخرج",
            }
        ),
        high_risk_zones=frozenset(
            {
                "jazan",
                "jizan",
                "najran",
                "tabuk",
                "al jouf",
                "jouf",
                "sakaka",
                "arar",
                "northern borders",
                "al baha",
                "baha",
                "hafar al batin",
                "hafr al batin",
                "qurayyat",
                "rafha",
                "جازان",
                "جيزان",
                "نجران",
                "تبوك",
                "الجوف",
                "سكاكا",
                "عرعر",
                "الحدود الشماليه",
                "الباحه",
                "حفر الباطن",
                "القريات",
                "رفحاء",
            }
        ),
        installment_providers=("Tamara", "Tabby", "Mada", "Apple Pay", "STC Pay"),
    ),
    "AE": CountryProfile(
        code="AE",
        name_en="United Arab Emirates",
        name_ar="الإمارات العربية المتحدة",
        currency="AED",
        currency_symbol="د.إ",
        vat_rate=0.05,
        vat_label_en="UAE 5% FTA VAT",
        vat_label_ar="ضريبة القيمة المضافة 5% (الإمارات)",
        dial_code="+971",
        utc_offset=4,
        default_dialect="gulf",
        mobile_regex=r"^(?:00971|\+?971)?0?(5[024568]\d{7})$",
        default_shipping_cost=18.0,
        default_return_shipping_cost=15.0,
        default_cod_fee_fixed=10.0,
        default_cod_fee_pct=0.0,
        default_payment_gateway_pct=0.026,
        default_packaging_cost=4.0,
        avg_order_value=360.0,
        high_value_cod_threshold=1100.0,
        fx_per_usd=3.6725,
        low_risk_zones=frozenset(
            {
                "dubai",
                "abu dhabi",
                "abudhabi",
                "دبي",
                "ابوظبي",
                "ابو ظبي",
            }
        ),
        medium_risk_zones=frozenset(
            {
                "sharjah",
                "ajman",
                "al ain",
                "الشارقه",
                "عجمان",
                "العين",
            }
        ),
        high_risk_zones=frozenset(
            {
                "fujairah",
                "ras al khaimah",
                "rak",
                "umm al quwain",
                "uaq",
                "hatta",
                "al dhafra",
                "western region",
                "الفجيره",
                "راس الخيمه",
                "ام القيوين",
                "حتا",
                "الظفره",
            }
        ),
        installment_providers=("Tabby", "Tamara", "Apple Pay", "Visa/Mastercard"),
    ),
}

CURRENCY_TO_COUNTRY: Dict[str, str] = {
    "EGP": "EG",
    "SAR": "SA",
    "AED": "AE",
}


def get_country_profile(country: str = "EG") -> CountryProfile:
    """Resolve country code (EG/SA/AE) or currency code (EGP/SAR/AED) to a profile."""
    key = (country or "EG").strip().upper()
    if key in COUNTRY_PROFILES:
        return COUNTRY_PROFILES[key]
    if key in CURRENCY_TO_COUNTRY:
        return COUNTRY_PROFILES[CURRENCY_TO_COUNTRY[key]]
    aliases = {
        "EGYPT": "EG",
        "KSA": "SA",
        "SAUDI": "SA",
        "SAUDI ARABIA": "SA",
        "UAE": "AE",
        "EMIRATES": "AE",
        "DUBAI": "AE",
    }
    if key in aliases:
        return COUNTRY_PROFILES[aliases[key]]
    raise ValueError(
        f"Unsupported country/currency '{country}'. Supported values: EG (EGP), SA (SAR), AE (AED)."
    )


def convert_currency(amount: float, from_currency: str, to_currency: str) -> float:
    """Convert amount between EGP, SAR, and AED using baseline reference pegs."""
    src = get_country_profile(from_currency)
    dst = get_country_profile(to_currency)
    if src.currency == dst.currency:
        return round(amount, 2)
    usd_value = amount / src.fx_per_usd
    return round(usd_value * dst.fx_per_usd, 2)


@dataclass
class CODOrderInput:
    """Structured order payload for COD return & fraud risk evaluation."""

    order_id: str = "ORD-1001"
    country: str = "EG"
    phone: str = ""
    customer_name: str = ""
    address: str = ""
    city_or_governorate: str = ""
    order_total: float = 0.0
    item_count: int = 1
    payment_method: str = "COD"
    prior_orders: int = 0
    prior_delivered: int = 0
    prior_canceled_or_rto: int = 0
    recent_orders_24h: int = 1
    order_hour_local: Optional[int] = None
    order_timestamp: Optional[str] = None
    is_blacklisted_phone: bool = False
    platform: str = "shopify"
    product_summary: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "CODOrderInput":
        return cls(
            order_id=str(data.get("order_id") or data.get("id") or "ORD-1001"),
            country=str(data.get("country") or data.get("currency") or "EG"),
            phone=str(data.get("phone") or ""),
            customer_name=str(data.get("customer_name") or data.get("name") or ""),
            address=str(data.get("address") or ""),
            city_or_governorate=str(
                data.get("city_or_governorate")
                or data.get("governorate")
                or data.get("city")
                or ""
            ),
            order_total=float(data.get("order_total", 0.0) or 0.0),
            item_count=max(1, int(data.get("item_count", 1) or 1)),
            payment_method=str(data.get("payment_method") or "COD").upper(),
            prior_orders=max(0, int(data.get("prior_orders", 0) or 0)),
            prior_delivered=max(0, int(data.get("prior_delivered", 0) or 0)),
            prior_canceled_or_rto=max(0, int(data.get("prior_canceled_or_rto", 0) or 0)),
            recent_orders_24h=max(1, int(data.get("recent_orders_24h", 1) or 1)),
            order_hour_local=(
                int(data["order_hour_local"])
                if data.get("order_hour_local") is not None and data.get("order_hour_local") != ""
                else None
            ),
            order_timestamp=data.get("order_timestamp"),
            is_blacklisted_phone=bool(data.get("is_blacklisted_phone", False)),
            platform=str(data.get("platform") or "shopify").lower(),
            product_summary=str(data.get("product_summary") or ""),
        )


@dataclass
class UnitEconomicsInput:
    """Structured SKU & marketing economics input for MENA margin computation."""

    country: str = "EG"
    selling_price: float = 1200.0
    cogs: float = 420.0
    ad_cpa: float = 180.0
    expected_return_rate: float = 0.25
    shipping_cost: Optional[float] = None
    return_shipping_cost: Optional[float] = None
    customer_shipping_charge: float = 0.0
    cod_fee_fixed: Optional[float] = None
    cod_fee_pct: Optional[float] = None
    packaging_cost: Optional[float] = None
    rto_damage_rate: float = 0.05
    payment_method: str = "COD"
    price_includes_vat: bool = True
    discount_pct: float = 0.0
    monthly_orders: int = 1000
    target_net_margin_pct: float = 20.0
    min_net_margin_floor_pct: float = 8.0
    sku_name: str = "Flagship SKU"

    @classmethod
    def from_dict(cls, data: dict) -> "UnitEconomicsInput":
        def _opt_float(key: str) -> Optional[float]:
            val = data.get(key)
            if val is None or val == "":
                return None
            return float(val)

        return cls(
            country=str(data.get("country") or data.get("currency") or "EG"),
            selling_price=float(data.get("selling_price", 1200.0)),
            cogs=float(data.get("cogs", 420.0)),
            ad_cpa=float(data.get("ad_cpa", 180.0)),
            expected_return_rate=float(data.get("expected_return_rate", 0.25)),
            shipping_cost=_opt_float("shipping_cost"),
            return_shipping_cost=_opt_float("return_shipping_cost"),
            customer_shipping_charge=float(data.get("customer_shipping_charge", 0.0) or 0.0),
            cod_fee_fixed=_opt_float("cod_fee_fixed"),
            cod_fee_pct=_opt_float("cod_fee_pct"),
            packaging_cost=_opt_float("packaging_cost"),
            rto_damage_rate=float(data.get("rto_damage_rate", 0.05)),
            payment_method=str(data.get("payment_method") or "COD").upper(),
            price_includes_vat=bool(data.get("price_includes_vat", True)),
            discount_pct=float(data.get("discount_pct", 0.0) or 0.0),
            monthly_orders=max(1, int(data.get("monthly_orders", 1000) or 1000)),
            target_net_margin_pct=float(data.get("target_net_margin_pct", 20.0)),
            min_net_margin_floor_pct=float(data.get("min_net_margin_floor_pct", 8.0)),
            sku_name=str(data.get("sku_name") or "Flagship SKU"),
        )


@dataclass
class RiskSignal:
    """Single explainable fraud/return risk factor with bilingual reasoning."""

    code: str
    points: int
    severity: str
    reason_en: str
    reason_ar: str

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "points": self.points,
            "severity": self.severity,
            "reason_en": self.reason_en,
            "reason_ar": self.reason_ar,
        }


@dataclass
class CatalogProductInput:
    """Product catalog metadata for Arabic/English SEO & GEO/AEO optimization."""

    title_ar: str
    title_en: str = ""
    brand: str = "ELARABY"
    category: str = "Electronics"
    price: float = 0.0
    country: str = "EG"
    sku: str = "SKU-001"
    features_ar: List[str] = field(default_factory=list)
    features_en: List[str] = field(default_factory=list)
    warranty_months: int = 12
    delivery_days: str = "1-3"
    in_stock: bool = True
    product_url: str = "https://store.example.com/products/flagship"
    image_url: str = "https://store.example.com/images/flagship.jpg"
    rating_value: Optional[float] = 4.8
    review_count: Optional[int] = 124

    @classmethod
    def from_dict(cls, data: dict) -> "CatalogProductInput":
        def _to_list(val) -> List[str]:
            if not val:
                return []
            if isinstance(val, list):
                return [str(x).strip() for x in val if str(x).strip()]
            return [line.strip(" -•*\t") for line in str(val).splitlines() if line.strip(" -•*\t")]

        return cls(
            title_ar=str(data.get("title_ar") or data.get("title") or "").strip(),
            title_en=str(data.get("title_en") or "").strip(),
            brand=str(data.get("brand") or "Merchant Brand").strip(),
            category=str(data.get("category") or "Consumer Goods").strip(),
            price=float(data.get("price", 0.0) or 0.0),
            country=str(data.get("country") or data.get("currency") or "EG"),
            sku=str(data.get("sku") or "SKU-001").strip(),
            features_ar=_to_list(data.get("features_ar") or data.get("features")),
            features_en=_to_list(data.get("features_en")),
            warranty_months=max(0, int(data.get("warranty_months", 12) or 0)),
            delivery_days=str(data.get("delivery_days") or "1-3"),
            in_stock=bool(data.get("in_stock", True)),
            product_url=str(data.get("product_url") or "https://store.example.com/products/item"),
            image_url=str(data.get("image_url") or "https://store.example.com/images/item.jpg"),
            rating_value=(
                float(data["rating_value"]) if data.get("rating_value") not in (None, "") else None
            ),
            review_count=(
                int(data["review_count"]) if data.get("review_count") not in (None, "") else None
            ),
        )
