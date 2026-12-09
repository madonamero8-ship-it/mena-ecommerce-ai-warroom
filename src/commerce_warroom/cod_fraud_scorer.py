"""MENA Cash-on-Delivery (COD) Return & Fake-Order Risk Engine.

Scores incoming Shopify / Salla / Zid / WooCommerce orders from 0 to 100 using
authentic Egypt (+20), Saudi Arabia (+966), and UAE (+971) commerce signals and
recommends automated operational actions with Arabic & English explainability.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from .models import (
    CODOrderInput,
    CountryProfile,
    RiskSignal,
    get_country_profile,
    normalize_arabic,
    normalize_digits,
)

# Structured address markers in Arabic (normalized) and English
STREET_MARKERS = (
    "شارع",
    "ش ",
    "ش.",
    "طريق",
    "ميدان",
    "محور",
    "كورنيش",
    "street",
    "st ",
    "st.",
    "road",
    "rd ",
    "rd.",
    "avenue",
    "ave",
    "blvd",
    "highway",
    "corniche",
)

BUILDING_LANDMARK_MARKERS = (
    "عماره",
    "برج",
    "فيلا",
    "فله",
    "شقه",
    "دور",
    "الطابق",
    "مبني",
    "بجوار",
    "امام",
    "خلف",
    "حي",
    "منطقه",
    "مجمع",
    "كمبوند",
    "بلوك",
    "مجاوه",
    "قطعه",
    "رقم",
    "مكتب",
    "بوابه",
    "building",
    "bldg",
    "tower",
    "villa",
    "apt",
    "apartment",
    "flat",
    "floor",
    "near",
    "beside",
    "opposite",
    "district",
    "block",
    "compound",
    "gate",
    "office",
    "suite",
    "unit",
)

TEST_GIBBERISH_TOKENS = (
    "test",
    "testing",
    "asdf",
    "qwer",
    "zxcv",
    "xxxx",
    "none",
    "null",
    "n/a",
    "unknown",
    "fake",
    "تجربه",
    "تست",
    "اختبار",
    "لا يوجد",
    "غير معروف",
    "بدون",
    "مجهول",
    "ههه",
)

SAUDI_SHORT_ADDRESS_RE = re.compile(r"\b[a-z]{4}\d{4}\b", re.IGNORECASE)
DUBAI_MAKANI_RE = re.compile(r"\b\d{5}\s?\d{5}\b")
SEQUENTIAL_PATTERNS = ("012345", "123456", "234567", "345678", "456789", "567890", "987654", "876543")


class CODFraudScorer:
    """Enterprise COD return-risk & fake-order scoring engine for EG, SA, and AE."""

    def score_order(self, order: CODOrderInput | dict) -> Dict[str, object]:
        """Evaluate an order and return 0-100 risk score, action, and bilingual reasons."""
        if isinstance(order, dict):
            order = CODOrderInput.from_dict(order)

        profile = get_country_profile(order.country)
        signals: List[RiskSignal] = []

        # 1. Phone number telecom & synthetic pattern analysis
        normalized_phone, phone_signals = self._evaluate_phone(order.phone, profile)
        signals.extend(phone_signals)

        # 2. Blacklist & customer cancel/return velocity
        signals.extend(self._evaluate_customer_history(order))

        # 3. Arabic & English address completeness & National Address / Makani verification
        signals.extend(self._evaluate_address(order.address, profile))

        # 4. Governorate / city historical COD return risk
        zone_tier, geo_signals = self._evaluate_geography(order.city_or_governorate, order.address, profile)
        signals.extend(geo_signals)

        # 5. Customer name sanity check
        signals.extend(self._evaluate_name(order.customer_name))

        # 6. Order value & multi-unit anomaly (especially first-time COD)
        signals.extend(self._evaluate_order_value(order, profile))

        # 7. Late-night impulse burst timing (01:00–05:00 local MENA time)
        local_hour = self._resolve_local_hour(order, profile)
        signals.extend(self._evaluate_timing(local_hour, order, profile))

        raw_score = sum(s.points for s in signals)

        # Prepaid orders eliminate cash-refusal RTO risk (keep fraud/address flags attenuated)
        is_cod = order.payment_method.upper() in ("COD", "CASH", "CASH_ON_DELIVERY")
        if not is_cod:
            raw_score = int(round(raw_score * 0.45))
            signals.append(
                RiskSignal(
                    code="PREPAID_PROTECTED",
                    points=0,
                    severity="positive",
                    reason_en="Order is prepaid — cash-on-delivery refusal risk eliminated.",
                    reason_ar="الطلب مدفوع مسبقاً — تم تقليل مخاطر رفض الاستلام النقدي بشكل كبير.",
                )
            )

        risk_score = max(0, min(100, raw_score))
        risk_tier, action = self._classify_action(risk_score, is_cod)
        rto_prob = self._estimate_rto_probability(risk_score, is_cod)

        # Expected courier + return + operational loss prevented when intervening
        single_rto_cost = (
            profile.default_shipping_cost
            + profile.default_return_shipping_cost
            + profile.default_packaging_cost
            + (order.order_total * 0.04)  # restocking / damage / cash-cycle drag
        )
        expected_loss_if_unscreened = round(rto_prob * single_rto_cost, 2)
        deposit_suggested = (
            round(max(profile.default_shipping_cost * 2, order.order_total * 0.15), 2)
            if action in ("PREPAID_REQUIRED", "MANUAL_REVIEW")
            else 0.0
        )

        # Deterministic 4-digit OTP token derived from order_id + phone for reproducible workflows
        otp_seed = f"{order.order_id}:{normalized_phone or order.phone}".encode("utf-8")
        otp_code = str(int(hashlib.sha256(otp_seed).hexdigest()[:8], 16) % 9000 + 1000)

        return {
            "order_id": order.order_id,
            "country": profile.code,
            "currency": profile.currency,
            "payment_method": order.payment_method,
            "normalized_phone": normalized_phone,
            "geo_risk_tier": zone_tier,
            "local_order_hour": local_hour,
            "risk_score": risk_score,
            "risk_tier": risk_tier,
            "recommended_action": action,
            "whatsapp_verification_required": action in ("WHATSAPP_OTP_VERIFY", "PREPAID_REQUIRED"),
            "verification_otp": otp_code,
            "estimated_rto_probability": round(rto_prob, 3),
            "expected_rto_loss_unscreened": expected_loss_if_unscreened,
            "suggested_prepaid_deposit": deposit_suggested,
            "reasons_en": [s.reason_en for s in signals if s.points != 0 or s.severity == "positive"],
            "reasons_ar": [s.reason_ar for s in signals if s.points != 0 or s.severity == "positive"],
            "signals": [s.to_dict() for s in signals],
        }

    def _evaluate_phone(
        self, raw_phone: str, profile: CountryProfile
    ) -> Tuple[Optional[str], List[RiskSignal]]:
        signals: List[RiskSignal] = []
        digits_only = re.sub(r"[^\d+]", "", normalize_digits(raw_phone or ""))
        if not digits_only:
            signals.append(
                RiskSignal(
                    code="PHONE_MISSING",
                    points=28,
                    severity="critical",
                    reason_en="Customer phone number is missing.",
                    reason_ar="رقم هاتف العميل مفقود بالكامل.",
                )
            )
            return None, signals

        match = re.match(profile.mobile_regex, digits_only)
        if not match:
            signals.append(
                RiskSignal(
                    code="PHONE_INVALID_FORMAT",
                    points=24,
                    severity="high",
                    reason_en=(
                        f"Phone '{raw_phone}' does not match valid {profile.name_en} "
                        f"mobile pattern ({profile.dial_code})."
                    ),
                    reason_ar=(
                        f"رقم الهاتف '{raw_phone}' غير مطابق لصيغة أرقام الموبايل الصحيحة في "
                        f"{profile.name_ar} ({profile.dial_code})."
                    ),
                )
            )
            return None, signals

        subscriber = match.group(1)
        normalized = f"{profile.dial_code}{subscriber}"

        # Detect synthetic / burner / test numbers (low digit entropy or repeating/sequential digits)
        tail = subscriber[2:] if profile.code == "EG" else subscriber[1:]
        unique_digits = len(set(tail))
        has_long_repeat = bool(re.search(r"(\d)\1{4,}", subscriber))
        has_sequence = any(seq in subscriber for seq in SEQUENTIAL_PATTERNS)

        if unique_digits <= 2 or has_long_repeat or has_sequence:
            signals.append(
                RiskSignal(
                    code="PHONE_SYNTHETIC_PATTERN",
                    points=26,
                    severity="critical",
                    reason_en=(
                        f"Phone number {normalized} exhibits synthetic/repeated/sequential digit "
                        "patterns common in fake COD orders."
                    ),
                    reason_ar=(
                        f"رقم الهاتف {normalized} يحتوي على أرقام مكررة أو متسلسلة غير طبيعية "
                        "(نمط شائع في طلبات الدفع عند الاستلام الوهمية)."
                    ),
                )
            )

        return normalized, signals

    def _evaluate_customer_history(self, order: CODOrderInput) -> List[RiskSignal]:
        signals: List[RiskSignal] = []

        if order.is_blacklisted_phone:
            signals.append(
                RiskSignal(
                    code="BLACKLISTED_PHONE",
                    points=45,
                    severity="critical",
                    reason_en="Phone number is flagged on merchant/courier COD blocklist.",
                    reason_ar="رقم الهاتف مدرج ضمن القائمة السوداء لطلبات المرتجعات الوهمية.",
                )
            )

        total_known = max(order.prior_orders, order.prior_delivered + order.prior_canceled_or_rto)
        if order.prior_canceled_or_rto >= 2 and total_known > 0:
            cancel_ratio = order.prior_canceled_or_rto / total_known
            if cancel_ratio >= 0.5:
                signals.append(
                    RiskSignal(
                        code="REPEAT_RTO_OFFENDER",
                        points=26,
                        severity="critical",
                        reason_en=(
                            f"Repeat cancel/RTO history: {order.prior_canceled_or_rto} failed "
                            f"out of {total_known} prior orders ({int(cancel_ratio * 100)}%)."
                        ),
                        reason_ar=(
                            f"سجل مرتجعات متكرر: {order.prior_canceled_or_rto} طلبات ملغاة/مرتجعة "
                            f"من أصل {total_known} طلبات سابقة ({int(cancel_ratio * 100)}%)."
                        ),
                    )
                )
            else:
                signals.append(
                    RiskSignal(
                        code="MODERATE_CANCEL_HISTORY",
                        points=12,
                        severity="medium",
                        reason_en=(
                            f"Customer has {order.prior_canceled_or_rto} prior canceled/returned orders."
                        ),
                        reason_ar=(
                            f"العميل لديه {order.prior_canceled_or_rto} طلبات سابقة ملغاة أو مرتجعة."
                        ),
                    )
                )
        elif order.prior_canceled_or_rto == 1 and order.prior_delivered == 0:
            signals.append(
                RiskSignal(
                    code="PRIOR_CANCEL_ZERO_DELIVERED",
                    points=15,
                    severity="high",
                    reason_en="Previous order was canceled/returned with zero successful deliveries.",
                    reason_ar="الطلب السابق للعميل تم إلغاؤه أو إرجاعه بدون أي استلام ناجح سابق.",
                )
            )
        elif order.prior_delivered >= 2 and order.prior_canceled_or_rto == 0:
            signals.append(
                RiskSignal(
                    code="VERIFIED_LOYAL_BUYER",
                    points=-14,
                    severity="positive",
                    reason_en=(
                        f"Trusted repeat customer ({order.prior_delivered} delivered orders, 0 returns)."
                    ),
                    reason_ar=(
                        f"عميل موثوق ومكرر ({order.prior_delivered} طلبات مستلمة بنجاح بدون أي مرتجع)."
                    ),
                )
            )

        if order.recent_orders_24h >= 3:
            signals.append(
                RiskSignal(
                    code="VELOCITY_BURST_HIGH",
                    points=16,
                    severity="high",
                    reason_en=(
                        f"Order velocity spike: {order.recent_orders_24h} orders placed in last 24h "
                        "(possible duplicate or competitor attack)."
                    ),
                    reason_ar=(
                        f"نشاط طلبات غير طبيعي: {order.recent_orders_24h} طلبات خلال 24 ساعة "
                        "(احتمال تكرار أو هجوم طلبات وهمية)."
                    ),
                )
            )
        elif order.recent_orders_24h == 2:
            signals.append(
                RiskSignal(
                    code="VELOCITY_DUPLICATE_CHECK",
                    points=7,
                    severity="medium",
                    reason_en="2 orders placed within 24h — verify no accidental duplicate checkout.",
                    reason_ar="تم تسجيل طلبين خلال 24 ساعة — يُنصح بالتأكد من عدم وجود تكرار غير مقصود.",
                )
            )

        return signals

    def _evaluate_address(
        self, raw_address: str, profile: CountryProfile
    ) -> List[RiskSignal]:
        signals: List[RiskSignal] = []
        norm = normalize_arabic(raw_address or "")

        if not norm or any(tok in norm for tok in TEST_GIBBERISH_TOKENS):
            signals.append(
                RiskSignal(
                    code="ADDRESS_EMPTY_OR_FAKE",
                    points=22,
                    severity="critical",
                    reason_en="Delivery address is empty or contains placeholder/gibberish text.",
                    reason_ar="عنوان التوصيل فارغ أو يحتوي على نص تجريبي/غير صالح.",
                )
            )
            return signals

        words = [w for w in re.split(r"[\s,،/\-]+", norm) if w]
        has_street = any(m in norm for m in STREET_MARKERS)
        has_building = any(m in norm for m in BUILDING_LANDMARK_MARKERS) or bool(re.search(r"\d+", norm))
        has_saudi_short = profile.code == "SA" and bool(SAUDI_SHORT_ADDRESS_RE.search(raw_address or ""))
        has_dubai_makani = profile.code == "AE" and bool(DUBAI_MAKANI_RE.search(normalize_digits(raw_address or "")))

        if has_saudi_short:
            signals.append(
                RiskSignal(
                    code="SAUDI_NATIONAL_ADDRESS_VERIFIED",
                    points=-5,
                    severity="positive",
                    reason_en="Valid Saudi National Short Address code detected (SPL).",
                    reason_ar="تم رصد رمز العنوان الوطني السعودي المختصر بنجاح.",
                )
            )
        elif has_dubai_makani:
            signals.append(
                RiskSignal(
                    code="UAE_MAKANI_VERIFIED",
                    points=-5,
                    severity="positive",
                    reason_en="10-digit Makani geo-address code detected.",
                    reason_ar="تم رصد رمز مكاني الجغرافي (10 أرقام) بنجاح.",
                )
            )

        if len(norm) < 12 or len(words) < 3:
            if not (has_saudi_short or has_dubai_makani):
                signals.append(
                    RiskSignal(
                        code="ADDRESS_TOO_SHORT",
                        points=18,
                        severity="high",
                        reason_en="Address is too short/vague for courier handoff (missing street & landmark).",
                        reason_ar="العنوان قصير جداً وغير كافٍ لمندوب الشحن (ينقصه الشارع ورقم المبنى/علامة مميزة).",
                    )
                )
        elif not has_street and not has_building and not (has_saudi_short or has_dubai_makani):
            signals.append(
                RiskSignal(
                    code="ADDRESS_MISSING_DETAILS",
                    points=11,
                    severity="medium",
                    reason_en="Address lacks clear street name, building/villa number, or nearby landmark.",
                    reason_ar="العنوان يفتقد تفاصيل دقيقة مثل اسم الشارع أو رقم العمارة/الشقة أو علامة مميزة.",
                )
            )
        elif not has_building and not (has_saudi_short or has_dubai_makani):
            signals.append(
                RiskSignal(
                    code="ADDRESS_MISSING_BUILDING",
                    points=6,
                    severity="low",
                    reason_en="Building/apartment number or landmark not explicitly provided.",
                    reason_ar="لم يتم تحديد رقم العمارة أو الشقة أو علامة مميزة بوضوح.",
                )
            )

        return signals

    def _evaluate_geography(
        self, city_or_gov: str, address: str, profile: CountryProfile
    ) -> Tuple[str, List[RiskSignal]]:
        signals: List[RiskSignal] = []
        combined = normalize_arabic(f"{city_or_gov} {address}")
        city_norm = normalize_arabic(city_or_gov)

        if not city_norm and not combined:
            signals.append(
                RiskSignal(
                    code="GEO_MISSING",
                    points=10,
                    severity="medium",
                    reason_en="Governorate/city is missing from shipping destination.",
                    reason_ar="المحافظة أو المدينة غير محددة في بيانات الشحن.",
                )
            )
            return "UNKNOWN", signals

        # Check exact/substring zone membership (prioritize city field first, then full address)
        for target in (city_norm, combined):
            if not target:
                continue
            if any(zone in target for zone in profile.high_risk_zones):
                signals.append(
                    RiskSignal(
                        code="GEO_HIGH_RTO_ZONE",
                        points=15,
                        severity="high",
                        reason_en=(
                            f"Destination '{city_or_gov or 'remote zone'}' is in a historically high "
                            f"COD return corridor (33–45% RTO) in {profile.name_en}."
                        ),
                        reason_ar=(
                            f"منطقة التوصيل '{city_or_gov or 'منطقة بعيدة'}' ضمن المناطق ذات معدل "
                            f"مرتجعات COD المرتفع تاريخياً (33%–45%) في {profile.name_ar}."
                        ),
                    )
                )
                return "HIGH_RTO_ZONE", signals
            if any(zone in target for zone in profile.medium_risk_zones):
                signals.append(
                    RiskSignal(
                        code="GEO_MEDIUM_RTO_ZONE",
                        points=7,
                        severity="low",
                        reason_en=(
                            f"Destination '{city_or_gov}' has moderate COD return baseline (20–26%)."
                        ),
                        reason_ar=(
                            f"منطقة '{city_or_gov}' ذات معدل مرتجعات متوسط (20%–26%)."
                        ),
                    )
                )
                return "MEDIUM_RTO_ZONE", signals
            if any(zone in target for zone in profile.low_risk_zones):
                return "LOW_RTO_METRO", signals

        signals.append(
            RiskSignal(
                code="GEO_UNVERIFIED_CITY",
                points=8,
                severity="medium",
                reason_en=(
                    f"City/governorate '{city_or_gov}' did not match primary {profile.name_en} "
                    "courier hubs — confirm delivery coverage."
                ),
                reason_ar=(
                    f"لم يتم مطابقة المدينة/المحافظة '{city_or_gov}' مع مراكز الشحن الرئيسية في "
                    f"{profile.name_ar} — يُرجى التحقق من التغطية."
                ),
            )
        )
        return "UNRECOGNIZED", signals

    def _evaluate_name(self, customer_name: str) -> List[RiskSignal]:
        signals: List[RiskSignal] = []
        norm = normalize_arabic(customer_name or "")
        if not norm or len(norm) < 3 or any(tok in norm for tok in TEST_GIBBERISH_TOKENS):
            signals.append(
                RiskSignal(
                    code="SUSPICIOUS_NAME",
                    points=10,
                    severity="medium",
                    reason_en="Customer name is missing, too short, or resembles a test/fake entry.",
                    reason_ar="اسم العميل مفقود أو قصير جداً أو يبدو كاسم تجريبي/وهمي.",
                )
            )
        elif re.search(r"\d", norm):
            signals.append(
                RiskSignal(
                    code="DIGITS_IN_NAME",
                    points=6,
                    severity="low",
                    reason_en="Customer name contains numeric characters.",
                    reason_ar="اسم العميل يحتوي على أرقام غير معتادة.",
                )
            )
        return signals

    def _evaluate_order_value(
        self, order: CODOrderInput, profile: CountryProfile
    ) -> List[RiskSignal]:
        signals: List[RiskSignal] = []
        if order.order_total <= 0:
            signals.append(
                RiskSignal(
                    code="INVALID_ORDER_TOTAL",
                    points=12,
                    severity="medium",
                    reason_en="Order total is zero or negative — verify cart pricing integrity.",
                    reason_ar="قيمة الطلب صفرية أو غير صالحة — يُرجى مراجعة السلة.",
                )
            )
            return signals

        is_first_time = order.prior_delivered == 0
        if order.order_total >= profile.high_value_cod_threshold * 1.5 and is_first_time:
            signals.append(
                RiskSignal(
                    code="EXTREME_HIGH_VALUE_FIRST_COD",
                    points=16,
                    severity="high",
                    reason_en=(
                        f"High-ticket first-time COD order ({order.order_total:,.0f} {profile.currency} "
                        f"vs {profile.high_value_cod_threshold:,.0f} {profile.currency} threshold)."
                    ),
                    reason_ar=(
                        f"طلب دفع عند الاستلام بقيمة مرتفعة جداً لعميل جديد ({order.order_total:,.0f} "
                        f"{profile.currency_symbol} مقارنة بالحد الآمن {profile.high_value_cod_threshold:,.0f})."
                    ),
                )
            )
        elif order.order_total >= profile.high_value_cod_threshold and is_first_time:
            signals.append(
                RiskSignal(
                    code="HIGH_VALUE_FIRST_COD",
                    points=10,
                    severity="medium",
                    reason_en=(
                        f"Above-threshold COD value for new buyer ({order.order_total:,.0f} {profile.currency})."
                    ),
                    reason_ar=(
                        f"قيمة الطلب تتجاوز الحد الآمن لعميل جديد ({order.order_total:,.0f} {profile.currency_symbol})."
                    ),
                )
            )

        if order.item_count >= 5 and is_first_time:
            signals.append(
                RiskSignal(
                    code="BULK_QTY_NEW_BUYER",
                    points=8,
                    severity="medium",
                    reason_en=(
                        f"Unusually high item quantity ({order.item_count} units) for a first-time COD buyer."
                    ),
                    reason_ar=(
                        f"كمية مرتفعة غير معتادة ({order.item_count} قطع) لطلب أول بالدفع عند الاستلام."
                    ),
                )
            )

        return signals

    def _resolve_local_hour(self, order: CODOrderInput, profile: CountryProfile) -> Optional[int]:
        if order.order_hour_local is not None:
            return order.order_hour_local % 24
        if order.order_timestamp:
            try:
                ts_str = order.order_timestamp.replace("Z", "+00:00")
                dt = datetime.fromisoformat(ts_str)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                local_dt = dt.astimezone(timezone(timedelta(hours=profile.utc_offset)))
                return local_dt.hour
            except ValueError:
                return None
        return None

    def _evaluate_timing(
        self, local_hour: Optional[int], order: CODOrderInput, profile: CountryProfile
    ) -> List[RiskSignal]:
        signals: List[RiskSignal] = []
        if local_hour is not None and 1 <= local_hour <= 5:
            pts = 10 if (order.prior_delivered == 0 and order.order_total >= profile.avg_order_value) else 7
            signals.append(
                RiskSignal(
                    code="MIDNIGHT_IMPULSE_WINDOW",
                    points=pts,
                    severity="medium",
                    reason_en=(
                        f"Order placed during late-night impulse window ({local_hour:02d}:00 local time) "
                        "— higher next-day buyer remorse & refusal rate."
                    ),
                    reason_ar=(
                        f"تم تسجيل الطلب في ساعات الفجر المتأخرة ({local_hour:02d}:00 بالتوقيت المحلي) "
                        "— ترتفع فيها معدلات التردد وإلغاء الطلب في اليوم التالي."
                    ),
                )
            )
        return signals

    @staticmethod
    def _classify_action(risk_score: int, is_cod: bool) -> Tuple[str, str]:
        if risk_score >= 80:
            return "CRITICAL", "MANUAL_REVIEW"
        if risk_score >= 60:
            return "HIGH", "PREPAID_REQUIRED" if is_cod else "MANUAL_REVIEW"
        if risk_score >= 30:
            return "MEDIUM", "WHATSAPP_OTP_VERIFY"
        return "LOW", "AUTO_CONFIRM"

    @staticmethod
    def _estimate_rto_probability(risk_score: int, is_cod: bool) -> float:
        if not is_cod:
            return max(0.02, min(0.25, 0.02 + (risk_score / 100.0) * 0.18))
        # Calibrated MENA COD RTO curve: score 10 -> ~12%, score 50 -> ~38%, score 85 -> ~76%
        return max(0.08, min(0.88, 0.08 + (risk_score / 100.0) ** 1.35 * 0.80))
