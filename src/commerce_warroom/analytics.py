"""Executive War-Room Portfolio Telemetry & Live Operations Aggregator.

Computes real-time dashboard summaries by running genuine MENA benchmark orders
plus any live orders scored in the current server session through CODFraudScorer
and MarginPricingEngine.
"""

from __future__ import annotations

from collections import deque
from threading import Lock
from typing import Deque, Dict, List

from .cod_fraud_scorer import CODFraudScorer
from .margin_pricing_engine import MarginPricingEngine
from .models import CODOrderInput, UnitEconomicsInput, get_country_profile


BENCHMARK_ORDERS: Dict[str, List[dict]] = {
    "EG": [
        {
            "order_id": "EG-9041",
            "country": "EG",
            "customer_name": "أحمد محمود حسن",
            "phone": "+201023489120",
            "address": "14 شارع التسعين الشمالي، التجمع الخامس، عمارة 8 شقة 12",
            "city_or_governorate": "القاهرة",
            "order_total": 1450,
            "item_count": 1,
            "payment_method": "COD",
            "prior_orders": 4,
            "prior_delivered": 4,
            "prior_canceled_or_rto": 0,
            "order_hour_local": 15,
            "platform": "shopify",
            "product_summary": "خلاط كهربائي ELARABY Tornado 1000W",
        },
        {
            "order_id": "EG-9042",
            "country": "EG",
            "customer_name": "سارة خالد",
            "phone": "01148920311",
            "address": "طنطا شارع البحر",
            "city_or_governorate": "الغربية",
            "order_total": 1890,
            "item_count": 2,
            "payment_method": "COD",
            "prior_orders": 1,
            "prior_delivered": 0,
            "prior_canceled_or_rto": 1,
            "order_hour_local": 2,
            "platform": "woocommerce",
            "product_summary": "مكواة بخار عمودية",
        },
        {
            "order_id": "EG-9043",
            "country": "EG",
            "customer_name": "test عميل",
            "phone": "01000000001",
            "address": "اسوان",
            "city_or_governorate": "أسوان",
            "order_total": 5600,
            "item_count": 6,
            "payment_method": "COD",
            "prior_orders": 3,
            "prior_delivered": 0,
            "prior_canceled_or_rto": 3,
            "recent_orders_24h": 4,
            "order_hour_local": 3,
            "platform": "shopify",
            "product_summary": "سماعة لاسلكية Pro x6",
        },
        {
            "order_id": "EG-9044",
            "country": "EG",
            "customer_name": "نورهان طارق علي",
            "phone": "01228765439",
            "address": "22 شارع سوريا المهندسين برج النخيل الدور الخامس",
            "city_or_governorate": "الجيزة",
            "order_total": 4200,
            "item_count": 2,
            "payment_method": "COD",
            "prior_orders": 0,
            "prior_delivered": 0,
            "prior_canceled_or_rto": 0,
            "recent_orders_24h": 2,
            "order_hour_local": 2,
            "platform": "shopify",
            "product_summary": "قلاية هوائية ديجيتال 7 لتر",
        },
    ],
    "SA": [
        {
            "order_id": "SA-7101",
            "country": "SA",
            "customer_name": "عبدالله فهد العتيبي",
            "phone": "+966554328910",
            "address": "حي الياسمين، شارع أنس بن مالك، فيلا 18، RRRD2929",
            "city_or_governorate": "الرياض",
            "order_total": 349,
            "item_count": 1,
            "payment_method": "COD",
            "prior_orders": 5,
            "prior_delivered": 5,
            "prior_canceled_or_rto": 0,
            "order_hour_local": 19,
            "platform": "salla",
            "product_summary": "ماكينة قهوة مختصة",
        },
        {
            "order_id": "SA-7102",
            "country": "SA",
            "customer_name": "فيصل الشمري",
            "phone": "0508823419",
            "address": "حي النهضة تبوك",
            "city_or_governorate": "تبوك",
            "order_total": 1150,
            "item_count": 2,
            "payment_method": "COD",
            "prior_orders": 1,
            "prior_delivered": 0,
            "prior_canceled_or_rto": 1,
            "order_hour_local": 3,
            "platform": "zid",
            "product_summary": "مبخرة ذكية فاخرة + طقم عود",
        },
        {
            "order_id": "SA-7103",
            "country": "SA",
            "customer_name": "تجربة 123",
            "phone": "0555555555",
            "address": "جازان",
            "city_or_governorate": "جازان",
            "order_total": 1850,
            "item_count": 5,
            "payment_method": "COD",
            "prior_orders": 2,
            "prior_delivered": 0,
            "prior_canceled_or_rto": 2,
            "recent_orders_24h": 3,
            "order_hour_local": 4,
            "platform": "salla",
            "product_summary": "ساعة ذكية Ultra x5",
        },
        {
            "order_id": "SA-7104",
            "country": "SA",
            "customer_name": "نورة السبيعي",
            "phone": "0542198374",
            "address": "حي الشاطئ طريق الكورنيش عمارة 7",
            "city_or_governorate": "جدة",
            "order_total": 520,
            "item_count": 2,
            "payment_method": "COD",
            "prior_orders": 0,
            "prior_delivered": 0,
            "prior_canceled_or_rto": 0,
            "order_hour_local": 2,
            "platform": "salla",
            "product_summary": "جهاز عناية بالبشرة LED",
        },
    ],
    "AE": [
        {
            "order_id": "AE-5501",
            "country": "AE",
            "customer_name": "Rashid Al Maktoum",
            "phone": "+971507843912",
            "address": "Dubai Marina, Marina Gate Tower 2, Apt 2104, 12345 67890",
            "city_or_governorate": "Dubai",
            "order_total": 420,
            "item_count": 1,
            "payment_method": "COD",
            "prior_orders": 3,
            "prior_delivered": 3,
            "prior_canceled_or_rto": 0,
            "order_hour_local": 16,
            "platform": "shopify",
            "product_summary": "Smart Aroma Diffuser Pro",
        },
        {
            "order_id": "AE-5502",
            "country": "AE",
            "customer_name": "Mariam Al Suwaidi",
            "phone": "0529481723",
            "address": "Al Majaz Sharjah",
            "city_or_governorate": "Sharjah",
            "order_total": 1290,
            "item_count": 2,
            "payment_method": "COD",
            "prior_orders": 1,
            "prior_delivered": 0,
            "prior_canceled_or_rto": 1,
            "order_hour_local": 2,
            "platform": "shopify",
            "product_summary": "Luxury Oud Gift Set",
        },
        {
            "order_id": "AE-5503",
            "country": "AE",
            "customer_name": "xxxx",
            "phone": "0501234567",
            "address": "Fujairah",
            "city_or_governorate": "Fujairah",
            "order_total": 2400,
            "item_count": 6,
            "payment_method": "COD",
            "prior_orders": 3,
            "prior_delivered": 0,
            "prior_canceled_or_rto": 3,
            "recent_orders_24h": 4,
            "order_hour_local": 3,
            "platform": "woocommerce",
            "product_summary": "Wireless Earbuds Bundle x6",
        },
    ],
}

BENCHMARK_ECONOMICS: Dict[str, dict] = {
    "EG": {
        "country": "EG",
        "sku_name": "ELARABY Digital Air Fryer 7L",
        "selling_price": 1490.0,
        "cogs": 560.0,
        "ad_cpa": 210.0,
        "expected_return_rate": 0.28,
        "monthly_orders": 1500,
    },
    "SA": {
        "country": "SA",
        "sku_name": "Specialty Espresso Maker Pro",
        "selling_price": 389.0,
        "cogs": 125.0,
        "ad_cpa": 58.0,
        "expected_return_rate": 0.24,
        "monthly_orders": 1200,
    },
    "AE": {
        "country": "AE",
        "sku_name": "Smart Oud Diffuser Luxury Edition",
        "selling_price": 420.0,
        "cogs": 130.0,
        "ad_cpa": 65.0,
        "expected_return_rate": 0.20,
        "monthly_orders": 1000,
    },
}


class WarRoomAnalytics:
    """Thread-safe portfolio telemetry tracker combining benchmark + live scored orders."""

    def __init__(
        self,
        scorer: CODFraudScorer | None = None,
        pricing_engine: MarginPricingEngine | None = None,
    ) -> None:
        self.scorer = scorer or CODFraudScorer()
        self.pricing_engine = pricing_engine or MarginPricingEngine()
        self._lock = Lock()
        self._live_history: Dict[str, Deque[dict]] = {
            "EG": deque(maxlen=50),
            "SA": deque(maxlen=50),
            "AE": deque(maxlen=50),
        }

    def record_scored_order(self, order_input: dict, scored_result: dict) -> None:
        country = str(scored_result.get("country") or "EG")
        if country not in self._live_history:
            return
        entry = {
            "order_id": scored_result["order_id"],
            "customer_name": order_input.get("customer_name") or "Live Customer",
            "city": order_input.get("city_or_governorate") or order_input.get("city") or "",
            "order_total": float(order_input.get("order_total", 0.0) or 0.0),
            "platform": order_input.get("platform") or "api",
            "risk_score": scored_result["risk_score"],
            "risk_tier": scored_result["risk_tier"],
            "recommended_action": scored_result["recommended_action"],
            "expected_rto_loss_unscreened": scored_result["expected_rto_loss_unscreened"],
            "source": "live",
        }
        with self._lock:
            self._live_history[country].appendleft(entry)

    def build_dashboard_summary(self, country: str = "EG") -> Dict[str, object]:
        profile = get_country_profile(country)

        # Score benchmark orders fresh via real engine
        feed: List[dict] = []
        with self._lock:
            feed.extend(list(self._live_history[profile.code]))

        for raw in BENCHMARK_ORDERS[profile.code]:
            scored = self.scorer.score_order(CODOrderInput.from_dict(raw))
            feed.append(
                {
                    "order_id": scored["order_id"],
                    "customer_name": raw["customer_name"],
                    "city": raw["city_or_governorate"],
                    "order_total": raw["order_total"],
                    "platform": raw["platform"],
                    "risk_score": scored["risk_score"],
                    "risk_tier": scored["risk_tier"],
                    "recommended_action": scored["recommended_action"],
                    "expected_rto_loss_unscreened": scored["expected_rto_loss_unscreened"],
                    "source": "benchmark",
                }
            )

        action_counts = {
            "AUTO_CONFIRM": 0,
            "WHATSAPP_OTP_VERIFY": 0,
            "PREPAID_REQUIRED": 0,
            "MANUAL_REVIEW": 0,
        }
        for item in feed:
            act = item["recommended_action"]
            if act in action_counts:
                action_counts[act] += 1

        total_orders = max(1, len(feed))
        avg_risk_score = round(sum(item["risk_score"] for item in feed) / total_orders, 1)
        flagged_count = total_orders - action_counts["AUTO_CONFIRM"]
        flagged_pct = round(flagged_count / total_orders * 100.0, 1)

        econ = self.pricing_engine.analyze(UnitEconomicsInput.from_dict(BENCHMARK_ECONOMICS[profile.code]))

        return {
            "country": profile.code,
            "country_name_en": profile.name_en,
            "country_name_ar": profile.name_ar,
            "currency": profile.currency,
            "currency_symbol": profile.currency_symbol,
            "vat_rate": profile.vat_rate,
            "vat_label_en": profile.vat_label_en,
            "vat_label_ar": profile.vat_label_ar,
            "cod_defense_kpis": {
                "orders_evaluated": len(feed),
                "average_risk_score": avg_risk_score,
                "flagged_for_intervention_pct": flagged_pct,
                "action_breakdown": action_counts,
                "estimated_batch_rto_exposure": round(
                    sum(float(item["expected_rto_loss_unscreened"]) for item in feed), 2
                ),
            },
            "benchmark_unit_economics": {
                "sku_name": econ["sku_name"],
                "net_profit_per_placed_order": econ["unit_economics"]["net_profit_per_placed_order"],
                "net_margin_pct": econ["unit_economics"]["net_margin_pct"],
                "reported_platform_roas": econ["unit_economics"]["reported_platform_roas"],
                "break_even_roas": econ["unit_economics"]["break_even_roas"],
                "max_safe_discount_pct": econ["guardrails"]["max_safe_discount_pct"],
                "monthly_profit_current": econ["monthly_projection"]["monthly_net_profit"],
                "monthly_profit_uplift_with_ai": econ["monthly_projection"]["monthly_profit_uplift_with_ai"],
            },
            "recent_orders_feed": feed[:12],
        }
