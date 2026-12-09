"""Bilingual Arabic (Egyptian + Gulf) & English Cart Recovery and COD Negotiation Agent.

Generates personalized 3-step WhatsApp sequences strictly guarded by the
MarginPricingEngine profit floor so recovery incentives NEVER erode unit economics.
"""

from __future__ import annotations

import hashlib
from typing import Dict, List, Optional

from .margin_pricing_engine import MarginPricingEngine
from .models import CountryProfile, UnitEconomicsInput, get_country_profile


class CartRecoveryAgent:
    """Margin-guarded WhatsApp Cart Recovery & COD Confirmation sequence generator."""

    def __init__(self, pricing_engine: Optional[MarginPricingEngine] = None) -> None:
        self.pricing_engine = pricing_engine or MarginPricingEngine()

    def generate_sequence(self, payload: dict) -> Dict[str, object]:
        """Generate a 3-step WhatsApp recovery or COD confirmation sequence."""
        country_code = str(payload.get("country") or payload.get("currency") or "EG")
        profile = get_country_profile(country_code)

        dialect = str(payload.get("dialect") or profile.default_dialect).strip().lower()
        if dialect in ("sa", "ae", "saudi", "khaleeji", "gcc", "ar-sa", "ar-ae"):
            dialect = "gulf"
        elif dialect in ("eg", "egypt", "egyptian", "ar-eg", "masri"):
            dialect = "eg"
        elif dialect in ("en", "english"):
            dialect = "en"
        else:
            dialect = profile.default_dialect

        scenario = str(payload.get("scenario") or "ABANDONED_CART").strip().upper()
        customer_name = str(payload.get("customer_name") or "").strip() or (
            "العميل الكريم" if dialect != "en" else "Valued Customer"
        )
        first_name = customer_name.split()[0]
        product_name = str(payload.get("product_name") or "طلبك المختار").strip()
        store_name = str(payload.get("store_name") or "متجرنا").strip()
        city = str(payload.get("city") or (profile.name_ar if dialect != "en" else profile.name_en)).strip()
        checkout_url = str(payload.get("checkout_url") or "https://store.example.com/checkout/resume").strip()
        payment_link = str(payload.get("payment_link") or "https://store.example.com/pay/fast").strip()
        order_id = str(payload.get("order_id") or "ORD-4821").strip()
        otp_code = str(payload.get("verification_otp") or self._derive_otp(order_id, customer_name))

        selling_price = float(payload.get("cart_value") or payload.get("selling_price") or profile.avg_order_value)
        cogs = float(payload.get("cogs") if payload.get("cogs") is not None else round(selling_price * 0.38, 2))
        ad_cpa = float(payload.get("ad_cpa") if payload.get("ad_cpa") is not None else round(selling_price * 0.14, 2))
        expected_return_rate = float(payload.get("expected_return_rate", 0.22))
        min_margin_floor = float(payload.get("min_net_margin_floor_pct", 8.0))
        requested_discount_pct = max(0.0, min(40.0, float(payload.get("requested_discount_pct", 10.0))))

        econ_input = UnitEconomicsInput(
            country=profile.code,
            selling_price=selling_price,
            cogs=cogs,
            ad_cpa=ad_cpa,
            expected_return_rate=expected_return_rate,
            payment_method="PREPAID" if scenario == "PREPAID_CONVERSION" else "COD",
            min_net_margin_floor_pct=min_margin_floor,
            sku_name=product_name,
        )
        econ_report = self.pricing_engine.analyze(econ_input)
        max_safe_discount = float(econ_report["guardrails"]["max_safe_discount_pct"])

        # Enforce strict margin guardrail: never grant discount above max_safe_discount!
        approved_discount_pct = round(min(requested_discount_pct, max_safe_discount), 1)
        discount_clamped = approved_discount_pct < requested_discount_pct

        # If headroom is < 3%, forbid % discount and switch to a zero-erosion perk
        use_non_discount_perk = approved_discount_pct < 3.0
        if use_non_discount_perk:
            approved_discount_pct = 0.0
            discount_clamped = requested_discount_pct > 0.0

        # Verify unit economics AFTER applying the approved incentive
        post_econ = self.pricing_engine.analyze(
            UnitEconomicsInput(
                **{
                    **econ_input.__dict__,
                    "discount_pct": approved_discount_pct,
                }
            )
        )
        projected_net_profit = float(post_econ["unit_economics"]["net_profit_per_placed_order"])
        projected_net_margin_pct = float(post_econ["unit_economics"]["net_margin_pct"])

        coupon_seed = hashlib.sha1(f"{order_id}:{product_name}".encode("utf-8")).hexdigest()[:4].upper()
        coupon_code = (
            f"SAVE{int(round(approved_discount_pct))}-{coupon_seed}"
            if approved_discount_pct >= 3.0
            else f"VIPSHIP-{coupon_seed}"
        )

        price_fmt = f"{selling_price:,.0f} {profile.currency_symbol if dialect != 'en' else profile.currency}"
        final_price = round(selling_price * (1.0 - approved_discount_pct / 100.0), 2)
        final_price_fmt = f"{final_price:,.0f} {profile.currency_symbol if dialect != 'en' else profile.currency}"
        installments = " / ".join(profile.installment_providers[:3])

        if scenario in ("COD_CONFIRMATION", "PREPAID_CONVERSION"):
            steps = self._build_cod_confirmation_steps(
                dialect=dialect,
                profile=profile,
                first_name=first_name,
                product_name=product_name,
                store_name=store_name,
                city=city,
                order_id=order_id,
                otp_code=otp_code,
                price_fmt=price_fmt,
                final_price_fmt=final_price_fmt,
                payment_link=payment_link,
                approved_discount_pct=approved_discount_pct,
                use_non_discount_perk=use_non_discount_perk,
                installments=installments,
            )
        else:
            steps = self._build_abandoned_cart_steps(
                dialect=dialect,
                profile=profile,
                first_name=first_name,
                product_name=product_name,
                store_name=store_name,
                city=city,
                checkout_url=checkout_url,
                price_fmt=price_fmt,
                final_price_fmt=final_price_fmt,
                approved_discount_pct=approved_discount_pct,
                use_non_discount_perk=use_non_discount_perk,
                coupon_code=coupon_code,
                installments=installments,
            )

        margin_audit = {
            "requested_discount_pct": requested_discount_pct,
            "max_safe_discount_pct": max_safe_discount,
            "approved_discount_pct": approved_discount_pct,
            "discount_clamped": discount_clamped,
            "incentive_mode": "ZERO_EROSION_PERK" if use_non_discount_perk else "MARGIN_SAFE_COUPON",
            "coupon_code": coupon_code,
            "min_net_margin_floor_pct": min_margin_floor,
            "projected_net_profit_after_incentive": projected_net_profit,
            "projected_net_margin_pct_after_incentive": projected_net_margin_pct,
            "margin_protected": projected_net_profit >= 0 and projected_net_margin_pct >= min_margin_floor - 0.15
            if max_safe_discount > 0
            else approved_discount_pct == 0.0,
            "explanation_en": self._guardrail_reason_en(
                requested_discount_pct, approved_discount_pct, max_safe_discount, use_non_discount_perk, min_margin_floor
            ),
            "explanation_ar": self._guardrail_reason_ar(
                requested_discount_pct, approved_discount_pct, max_safe_discount, use_non_discount_perk, min_margin_floor
            ),
        }

        # Ready-to-send Meta WhatsApp Cloud API payload for Step 1
        whatsapp_api_payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": payload.get("phone") or f"{profile.dial_code}XXXXXXXXX",
            "type": "text",
            "text": {
                "preview_url": True,
                "body": steps[0]["message_primary"],
            },
        }

        return {
            "scenario": scenario,
            "country": profile.code,
            "currency": profile.currency,
            "dialect": dialect,
            "order_id": order_id,
            "margin_guardrail": margin_audit,
            "steps": steps,
            "whatsapp_cloud_api_preview": whatsapp_api_payload,
        }

    def _build_abandoned_cart_steps(
        self,
        dialect: str,
        profile: CountryProfile,
        first_name: str,
        product_name: str,
        store_name: str,
        city: str,
        checkout_url: str,
        price_fmt: str,
        final_price_fmt: str,
        approved_discount_pct: float,
        use_non_discount_perk: bool,
        coupon_code: str,
        installments: str,
    ) -> List[Dict[str, object]]:
        if dialect == "eg":
            step1_msg = (
                f"أهلاً يا {first_name} 👋\n"
                f"لاحظنا إنك سيبت *{product_name}* في السلة على {store_name} بسعر {price_fmt}.\n"
                f"القطعة لسه محجوزة باسمك دلوقتي قبل ما المخزون يخلص في {city} ⚡\n"
                f"كمّل طلبك في ثواني من هنا: {checkout_url}\n"
                f"لو عندك أي سؤال عن المقاس أو الشحن رد علينا هنا فوراً!"
            )
            step2_msg = (
                f"مساء الخير يا {first_name} 🌟\n"
                f"ناس كتير قبل ما تطلب *{product_name}* بتسأل عن الضمان والاستبدال — "
                f"اطمن تماماً: المنتج أصلي 100% ومعاه استبدال سهل + متاح الدفع عند الاستلام أو التقسيط عبر ({installments}).\n"
                f"تحب نأكدلك الشحن السريع لـ {city}؟\n"
                f"رابط إتمام الطلب: {checkout_url}"
            )
            if use_non_discount_perk:
                step3_msg = (
                    f"عرض خاص ليك يا {first_name} لمدة 12 ساعة بس 🎁\n"
                    f"عشان هامش السعر عندنا مضبوط بدون زيادة، جهزنالك *أولوية شحن سريع + تغليف هدية مجاني* "
                    f"على طلبك (*{product_name}*) بنفس السعر {price_fmt}!\n"
                    f"استخدم الكود *{coupon_code}* أو رد بكلمة (تأكيد) وهنجهز الأوردر فوراً:\n{checkout_url}"
                )
            else:
                step3_msg = (
                    f"هدية خاصة ليك يا {first_name} عشان تكمّل طلبك النهارده 🎁\n"
                    f"فعّلنالك خصم حصري *{approved_discount_pct:.0f}%* على *{product_name}* "
                    f"(السعر بعد الخصم: {final_price_fmt} بدل {price_fmt}).\n"
                    f"استخدم كود الخصم: *{coupon_code}* (صالح 12 ساعة فقط)\n"
                    f"كمّل طلبك الآن: {checkout_url}"
                )
        elif dialect == "gulf":
            step1_msg = (
                f"حياك الله أستاذ/ة {first_name} 👋\n"
                f"لاحظنا إن منتج *{product_name}* ما زال في سلتك لدى {store_name} بقيمة {price_fmt}.\n"
                f"حجزنا لك الكمية مؤقتاً لتوصيل سريع إلى {city} 🚚\n"
                f"تقدر تكمل طلبك بثواني من الرابط: {checkout_url}\n"
                f"أبشر لو عندك أي استفسار قبل التأكيد، فريقنا معك هنا مباشرة."
            )
            step2_msg = (
                f"مساك الله بالخير {first_name} ✨\n"
                f"بخصوص *{product_name}* — حابين نطمنك إن المنتج أصلي 100% بشهادة ضمان معتمدة، "
                f"ومتوفر الدفع عبر ({installments}) أو الدفع عند الاستلام مع استبدال مرن.\n"
                f"هل تود مساعدتك في إتمام الطلب وتجهيزه للشحن اليوم؟\n{checkout_url}"
            )
            if use_non_discount_perk:
                step3_msg = (
                    f"ميزة حصرية لك يا {first_name} خلال الـ 12 ساعة القادمة 🎁\n"
                    f"نقدم لك *أولوية شحن مستعجل + إلغاء رسوم الدفع عند الاستلام عند الدفع أونلاين* "
                    f"على طلبك (*{product_name}* — {price_fmt}).\n"
                    f"أدخل الرمز *{coupon_code}* عند الدفع: {checkout_url}"
                )
            else:
                step3_msg = (
                    f"عرض خاص لك أستاذ/ة {first_name} لإتمام طلبك اليوم 🎁\n"
                    f"فعّلنا لك خصم فوري *{approved_discount_pct:.0f}%* على *{product_name}* "
                    f"ليصبح الإجمالي {final_price_fmt} (بدلاً من {price_fmt}).\n"
                    f"كود الخصم: *{coupon_code}* — متاح لمدة 12 ساعة فقط.\n"
                    f"أتمم الطلب الآن: {checkout_url}"
                )
        else:
            step1_msg = (
                f"Hi {first_name} 👋\n"
                f"You left *{product_name}* ({price_fmt}) in your cart at {store_name}.\n"
                f"We reserved stock for express delivery to {city}. Resume checkout in 1 tap: {checkout_url}"
            )
            step2_msg = (
                f"Quick check-in, {first_name} ✨\n"
                f"Have questions about *{product_name}*? It comes with authentic warranty, hassle-free returns, "
                f"and flexible checkout via {installments} or COD.\n"
                f"Reply here anytime or complete your order: {checkout_url}"
            )
            if use_non_discount_perk:
                step3_msg = (
                    f"Exclusive 12h VIP perk for you, {first_name} 🎁\n"
                    f"Complete your order for *{product_name}* ({price_fmt}) today and unlock "
                    f"*Priority Express Dispatch + Zero COD Fee* using code *{coupon_code}*:\n{checkout_url}"
                )
            else:
                step3_msg = (
                    f"Special 12h offer to complete your order, {first_name} 🎁\n"
                    f"Enjoy *{approved_discount_pct:.0f}% OFF* *{product_name}* — now {final_price_fmt} "
                    f"(was {price_fmt}). Use code *{coupon_code}* at checkout:\n{checkout_url}"
                )

        return [
            {
                "step": 1,
                "delay": "15m",
                "delay_label_en": "+15 Minutes — Friction-Free Reminder (No Discount)",
                "delay_label_ar": "+15 دقيقة — تذكير سريع بدون خصم (لحماية الهامش)",
                "objective": "Recover impulsive drop-offs without training coupon-hunting behavior.",
                "message_primary": step1_msg,
                "quick_replies": ["أكمل الطلب ✅", "عندي سؤال 💬"] if dialect != "en" else ["Complete Order ✅", "Ask a Question 💬"],
            },
            {
                "step": 2,
                "delay": "4h",
                "delay_label_en": "+4 Hours — Trust, Warranty & Payment Objection Handler",
                "delay_label_ar": "+4 ساعات — معالجة الاعتراضات (الضمان، الاستبدال، التقسيط)",
                "objective": "Overcome top MENA buyer trust & delivery hesitation.",
                "message_primary": step2_msg,
                "quick_replies": ["تأكيد الشحن 🚚", "خيارات التقسيط 💳"] if dialect != "en" else ["Confirm Delivery 🚚", "Installment Options 💳"],
            },
            {
                "step": 3,
                "delay": "24h",
                "delay_label_en": (
                    "+24 Hours — Zero-Erosion VIP Perk (Margin Protected)"
                    if use_non_discount_perk
                    else f"+24 Hours — Margin-Safe {approved_discount_pct:.0f}% Micro-Incentive"
                ),
                "delay_label_ar": (
                    "+24 ساعة — ميزة VIP بدون حرق هامش الربح"
                    if use_non_discount_perk
                    else f"+24 ساعة — خصم آمن ربحياً ({approved_discount_pct:.0f}%)"
                ),
                "objective": "Close hesitant shoppers while mathematically respecting the profit floor.",
                "incentive_code": coupon_code,
                "discount_pct": approved_discount_pct,
                "message_primary": step3_msg,
                "quick_replies": ["تطبيق العرض الآن 🎁", "إلغاء التذكير"] if dialect != "en" else ["Claim Offer Now 🎁", "Not Now"],
            },
        ]

    def _build_cod_confirmation_steps(
        self,
        dialect: str,
        profile: CountryProfile,
        first_name: str,
        product_name: str,
        store_name: str,
        city: str,
        order_id: str,
        otp_code: str,
        price_fmt: str,
        final_price_fmt: str,
        payment_link: str,
        approved_discount_pct: float,
        use_non_discount_perk: bool,
        installments: str,
    ) -> List[Dict[str, object]]:
        if dialect == "eg":
            step1_msg = (
                f"أهلاً يا {first_name} 👋 شكراً لطلبك من {store_name}!\n"
                f"رقم الطلب: *#{order_id}*\n"
                f"المنتج: *{product_name}* | الإجمالي: *{price_fmt}* (دفع عند الاستلام)\n"
                f"المدينة: {city}\n\n"
                f"لتجهيز الشحن فوراً ومنع أي تأخير، رد برقم *1* أو بكود التأكيد *{otp_code}* ✅\n"
                f"أو رد برقم *2* لتعديل العنوان/الموعد."
            )
            perk_line = (
                f"وفر *خصم {approved_discount_pct:.0f}%* ({final_price_fmt} بدل {price_fmt}) + إلغاء رسوم التحصيل"
                if not use_non_discount_perk
                else "الغِ رسوم الدفع عند الاستلام + احصل على أولوية شحن فوري"
            )
            step2_msg = (
                f"عرض ذكي لطلبك *#{order_id}* يا {first_name} 💳\n"
                f"لو حابب تحوّل الدفع أونلاين ({installments}) دلوقتي: {perk_line}!\n"
                f"رابط الدفع الآمن: {payment_link}"
            )
            step3_msg = (
                f"تنبيه أخير بخصوص طلبك *#{order_id}* يا {first_name} ⏳\n"
                f"الطلب متوقف مؤقتاً على تأكيد العنوان. لو لم يتم التأكيد خلال 6 ساعات سيتم إلغاء الحجز تلقائياً.\n"
                f"رد بـ *1* للتأكيد السريع."
            )
        elif dialect == "gulf":
            step1_msg = (
                f"حياك الله أستاذ/ة {first_name} 👋 نشكرك على طلبك من {store_name}.\n"
                f"رقم الطلب: *#{order_id}* | الإجمالي: *{price_fmt}* (الدفع عند الاستلام)\n"
                f"المنتج: *{product_name}* | المدينة: {city}\n\n"
                f"لتسريع تسليم الشحنة للمندوب، يرجى الرد برقم *1* أو برمز التأكيد *{otp_code}* ✅\n"
                f"ولمشاركة اللوكيشن أو تعديل العنوان الوطني أرسل *2*."
            )
            perk_line = (
                f"احصل على خصم فوري *{approved_discount_pct:.0f}%* ({final_price_fmt}) + إعفاء من رسوم COD"
                if not use_non_discount_perk
                else "إعفاء كامل من رسوم الدفع عند الاستلام + أولوية شحن اليوم"
            )
            step2_msg = (
                f"ميزة سريعة لطلبك *#{order_id}* ✨\n"
                f"حوّل الدفع الآن عبر ({installments}) واحصل على: {perk_line}!\n"
                f"رابط السداد الآمن: {payment_link}"
            )
            step3_msg = (
                f"تذكير أخير لطلبك *#{order_id}* ⏳\n"
                f"ننتظر تأكيدك لإصدار بوليصة الشحن. في حال عدم الرد خلال 6 ساعات سيتم إلغاء الطلب تلقائياً.\n"
                f"رد بـ *1* لتأكيد الشحن."
            )
        else:
            step1_msg = (
                f"Hi {first_name} 👋 Thanks for your order *#{order_id}* at {store_name}!\n"
                f"Item: *{product_name}* | Total: *{price_fmt}* (COD) | City: {city}\n"
                f"Reply *1* or OTP *{otp_code}* to confirm immediate dispatch ✅, or *2* to update your address."
            )
            perk_line = (
                f"get *{approved_discount_pct:.0f}% OFF* ({final_price_fmt}) + zero COD fee"
                if not use_non_discount_perk
                else "waive the COD fee + unlock priority dispatch"
            )
            step2_msg = (
                f"Upgrade order *#{order_id}* to instant prepaid ({installments}) & {perk_line}! 💳\n"
                f"Secure checkout link: {payment_link}"
            )
            step3_msg = (
                f"Final hold notice for order *#{order_id}* ⏳\n"
                f"Please reply *1* within 6 hours to confirm dispatch before automatic cancellation."
            )

        return [
            {
                "step": 1,
                "delay": "0m",
                "delay_label_en": "Immediate — Automated WhatsApp OTP & Address Confirmation",
                "delay_label_ar": "فوراً — تأكيد الطلب والعنوان عبر واتساب قبل إصدار البوليصة",
                "objective": "Eliminate fake & unreachable COD orders BEFORE paying outbound courier cost.",
                "otp_code": otp_code,
                "message_primary": step1_msg,
                "quick_replies": ["1 - تأكيد الطلب ✅", "2 - تعديل العنوان 📍"] if dialect != "en" else ["1 - Confirm Order ✅", "2 - Edit Address 📍"],
            },
            {
                "step": 2,
                "delay": "2h",
                "delay_label_en": "+2 Hours — Margin-Safe COD-to-Prepaid Conversion Offer",
                "delay_label_ar": "+2 ساعة — تحويل الدفع عند الاستلام إلى دفع إلكتروني مضمون",
                "objective": "Convert risky COD buyers into guaranteed prepaid revenue.",
                "discount_pct": approved_discount_pct,
                "message_primary": step2_msg,
                "quick_replies": ["الدفع أونلاين الآن 💳", "الاستمرار COD"] if dialect != "en" else ["Pay Online Now 💳", "Keep COD"],
            },
            {
                "step": 3,
                "delay": "12h",
                "delay_label_en": "+12 Hours — Auto-Cancel Warning (Prevent Wasted Courier Dispatch)",
                "delay_label_ar": "+12 ساعة — تنبيه أخير قبل الإلغاء التلقائي لحماية تكلفة الشحن",
                "objective": "Auto-quarantine ghost orders so zero shipping budget is burned.",
                "message_primary": step3_msg,
                "quick_replies": ["1 - تأكيد الآن ✅", "إلغاء الطلب ❌"] if dialect != "en" else ["1 - Confirm Now ✅", "Cancel Order ❌"],
            },
        ]

    @staticmethod
    def _derive_otp(order_id: str, customer_name: str) -> str:
        digest = hashlib.sha256(f"{order_id}:{customer_name}".encode("utf-8")).hexdigest()[:8]
        return str(int(digest, 16) % 9000 + 1000)

    @staticmethod
    def _guardrail_reason_en(
        requested: float, approved: float, max_safe: float, perk_only: bool, floor: float
    ) -> str:
        if perk_only:
            return (
                f"Profit Guardrail Triggered: Max safe discount is only {max_safe:.1f}% to preserve "
                f"the {floor:.1f}% net margin floor. Requested {requested:.1f}% discount was replaced "
                "with a zero-margin-erosion VIP perk."
            )
        if approved < requested:
            return (
                f"Profit Guardrail Clamped Discount: Requested {requested:.1f}% exceeded margin-safe "
                f"ceiling ({max_safe:.1f}%). Auto-capped to {approved:.1f}% to keep net margin >= {floor:.1f}%."
            )
        return (
            f"Approved {approved:.1f}% recovery incentive (within {max_safe:.1f}% max safe ceiling; "
            f"protects {floor:.1f}% net margin floor)."
        )

    @staticmethod
    def _guardrail_reason_ar(
        requested: float, approved: float, max_safe: float, perk_only: bool, floor: float
    ) -> str:
        if perk_only:
            return (
                f"حماية هامش الربح: الحد الأقصى الآمن للخصم هو {max_safe:.1f}% فقط للحفاظ على "
                f"حد الربحية ({floor:.1f}%). تم استبدال خصم {requested:.1f}% بميزة VIP مجانية بدون حرق أرباح."
            )
        if approved < requested:
            return (
                f"ضبط تلقائي للخصم: الخصم المطلوب ({requested:.1f}%) يتجاوز السقف الآمن ({max_safe:.1f}%). "
                f"تم تخفيضه تلقائياً إلى {approved:.1f}% لحماية صافي الهامش فوق {floor:.1f}%."
            )
        return (
            f"تم اعتماد خصم {approved:.1f}% بأمان كامل (ضمن السقف المسموح {max_safe:.1f}% "
            f"مع الحفاظ على حد الربحية {floor:.1f}%)."
        )
