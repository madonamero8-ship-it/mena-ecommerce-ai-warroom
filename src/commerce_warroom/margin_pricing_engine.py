"""Multi-Currency MENA Unit Economics, Tax (ZATCA/EG/AE VAT) & Dynamic Pricing Engine.

Models true delivered-order profitability across Egypt (EGP 14% VAT),
Saudi Arabia (SAR 15% ZATCA VAT), and UAE (AED 5% FTA VAT), accounting for
Cash-on-Delivery (COD) return-to-origin (RTO) drag, ad CPA waste, courier fees,
break-even ROAS, margin-safe discount ceilings, and bundle uplift.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from .models import (
    CountryProfile,
    UnitEconomicsInput,
    convert_currency,
    get_country_profile,
)


class MarginPricingEngine:
    """CFO-grade unit economics and dynamic pricing optimizer for MENA commerce."""

    def analyze(self, params: UnitEconomicsInput | dict) -> Dict[str, object]:
        """Compute full unit economics, break-even ROAS, discount floor, and optimization."""
        if isinstance(params, dict):
            params = UnitEconomicsInput.from_dict(params)

        profile = get_country_profile(params.country)
        metrics = self._compute_core_metrics(params, profile, discount_override=params.discount_pct)

        # Solve exact margin-safe maximum discount percentage
        max_safe_discount_pct = self._solve_max_safe_discount_pct(params, profile)
        break_even_discount_pct = self._solve_max_safe_discount_pct(
            params, profile, floor_pct_override=0.0
        )

        # Solve recommended selling price to hit target net margin
        recommended_price = self._solve_price_for_target_margin(params, profile)

        # Simulate AI COD Defense impact (40% relative RTO reduction, bounded realistically)
        defended_rto = max(0.06, round(params.expected_return_rate * 0.60, 4))
        defended_params = UnitEconomicsInput(
            **{
                **params.__dict__,
                "expected_return_rate": defended_rto,
            }
        )
        defended_metrics = self._compute_core_metrics(
            defended_params, profile, discount_override=params.discount_pct
        )
        monthly_profit_current = round(metrics["net_profit_per_placed_order"] * params.monthly_orders, 2)
        monthly_profit_defended = round(
            defended_metrics["net_profit_per_placed_order"] * params.monthly_orders, 2
        )
        monthly_profit_uplift = round(monthly_profit_defended - monthly_profit_current, 2)

        # Dynamic 2-unit & 3-unit bundle economics (spreading fixed shipping/COD/CPA)
        bundles = self._simulate_bundles(params, profile)

        # Return-rate sensitivity curve for executive chart visualization
        rto_sensitivity = self._build_rto_sensitivity_curve(params, profile)

        # Health status & bilingual CFO recommendations
        health_status, recommendations_en, recommendations_ar = self._diagnose_health(
            metrics=metrics,
            params=params,
            profile=profile,
            recommended_price=recommended_price,
            monthly_profit_uplift=monthly_profit_uplift,
            max_safe_discount_pct=max_safe_discount_pct,
        )

        # Cross-market FX equivalents
        fx_summary = {
            "EGP": convert_currency(metrics["net_profit_per_placed_order"], profile.currency, "EGP"),
            "SAR": convert_currency(metrics["net_profit_per_placed_order"], profile.currency, "SAR"),
            "AED": convert_currency(metrics["net_profit_per_placed_order"], profile.currency, "AED"),
        }

        return {
            "sku_name": params.sku_name,
            "country": profile.code,
            "country_name_en": profile.name_en,
            "country_name_ar": profile.name_ar,
            "currency": profile.currency,
            "currency_symbol": profile.currency_symbol,
            "vat_rate": profile.vat_rate,
            "vat_label_en": profile.vat_label_en,
            "vat_label_ar": profile.vat_label_ar,
            "payment_method": params.payment_method,
            "inputs_resolved": {
                "list_price": round(params.selling_price, 2),
                "discount_pct": round(params.discount_pct, 2),
                "effective_gross_price": metrics["effective_gross_price"],
                "cogs": round(params.cogs, 2),
                "ad_cpa": round(params.ad_cpa, 2),
                "expected_return_rate": round(params.expected_return_rate, 4),
                "shipping_cost": metrics["shipping_cost_used"],
                "return_shipping_cost": metrics["return_shipping_cost_used"],
                "cod_fee_fixed": metrics["cod_fee_fixed_used"],
                "cod_fee_pct": metrics["cod_fee_pct_used"],
                "packaging_cost": metrics["packaging_cost_used"],
                "monthly_orders": params.monthly_orders,
            },
            "unit_economics": metrics,
            "guardrails": {
                "min_net_margin_floor_pct": params.min_net_margin_floor_pct,
                "max_safe_discount_pct": max_safe_discount_pct,
                "break_even_discount_pct": break_even_discount_pct,
                "max_affordable_cpa": metrics["max_affordable_cpa"],
                "break_even_roas": metrics["break_even_roas"],
            },
            "pricing_optimization": {
                "target_net_margin_pct": params.target_net_margin_pct,
                "recommended_selling_price": recommended_price,
                "price_delta": (
                    round(recommended_price - params.selling_price, 2)
                    if recommended_price is not None
                    else None
                ),
                "bundles": bundles,
            },
            "monthly_projection": {
                "monthly_orders": params.monthly_orders,
                "expected_delivered_orders": round(
                    params.monthly_orders * (1.0 - params.expected_return_rate)
                ),
                "expected_returned_orders": round(
                    params.monthly_orders * params.expected_return_rate
                ),
                "monthly_net_revenue_ex_vat": round(
                    metrics["expected_net_revenue_ex_vat"] * params.monthly_orders, 2
                ),
                "monthly_ad_spend": round(params.ad_cpa * params.monthly_orders, 2),
                "monthly_rto_waste": round(metrics["rto_total_drag_per_order"] * params.monthly_orders, 2),
                "monthly_net_profit": monthly_profit_current,
                "ai_cod_defense_simulated_rto": defended_rto,
                "monthly_profit_with_ai_defense": monthly_profit_defended,
                "monthly_profit_uplift_with_ai": monthly_profit_uplift,
            },
            "rto_sensitivity_curve": rto_sensitivity,
            "net_profit_per_order_fx": fx_summary,
            "health_status": health_status,
            "recommendations_en": recommendations_en,
            "recommendations_ar": recommendations_ar,
        }

    def _compute_core_metrics(
        self,
        params: UnitEconomicsInput,
        profile: CountryProfile,
        discount_override: float = 0.0,
        units: int = 1,
    ) -> Dict[str, float | Optional[float]]:
        r = max(0.0, min(0.90, params.expected_return_rate))
        delivery_rate = 1.0 - r
        vat = profile.vat_rate
        disc = max(0.0, min(0.85, discount_override / 100.0))

        base_price = max(0.0, params.selling_price * units)
        effective_price = base_price * (1.0 - disc)

        if params.price_includes_vat:
            gross_price = effective_price
            net_revenue_delivered = gross_price / (1.0 + vat)
            vat_per_delivered = gross_price - net_revenue_delivered
            ship_charge_net = params.customer_shipping_charge / (1.0 + vat)
        else:
            net_revenue_delivered = effective_price
            vat_per_delivered = net_revenue_delivered * vat
            gross_price = net_revenue_delivered + vat_per_delivered
            ship_charge_net = params.customer_shipping_charge

        shipping_cost = (
            params.shipping_cost
            if params.shipping_cost is not None
            else profile.default_shipping_cost
        )
        return_shipping_cost = (
            params.return_shipping_cost
            if params.return_shipping_cost is not None
            else profile.default_return_shipping_cost
        )
        packaging_cost = (
            params.packaging_cost
            if params.packaging_cost is not None
            else profile.default_packaging_cost
        ) * (1.0 + 0.25 * (units - 1))

        is_cod = params.payment_method.upper() in ("COD", "CASH", "CASH_ON_DELIVERY")
        cod_fee_fixed = (
            params.cod_fee_fixed
            if params.cod_fee_fixed is not None
            else (profile.default_cod_fee_fixed if is_cod else 0.0)
        )
        cod_fee_pct = (
            params.cod_fee_pct
            if params.cod_fee_pct is not None
            else (profile.default_cod_fee_pct if is_cod else profile.default_payment_gateway_pct)
        )

        # Expected per-placed-order economics
        expected_net_rev = delivery_rate * (net_revenue_delivered + ship_charge_net)
        expected_vat_collected = delivery_rate * vat_per_delivered

        unit_cogs = params.cogs * units
        expected_cogs = delivery_rate * unit_cogs + r * unit_cogs * max(0.0, min(1.0, params.rto_damage_rate))

        # Forward shipping & packaging are paid on 100% of dispatched orders; return shipping on r%
        expected_shipping_total = shipping_cost + r * return_shipping_cost

        # Payment / COD fee: COD fee paid on delivered COD orders; prepaid gateway fee paid on placed gross
        if is_cod:
            expected_payment_fee = delivery_rate * (cod_fee_fixed + gross_price * cod_fee_pct)
        else:
            expected_payment_fee = cod_fee_fixed + gross_price * cod_fee_pct

        cm2_before_ads = (
            expected_net_rev
            - expected_cogs
            - packaging_cost
            - expected_shipping_total
            - expected_payment_fee
        )
        net_profit_placed = cm2_before_ads - params.ad_cpa
        net_profit_delivered = net_profit_placed / delivery_rate if delivery_rate > 0 else 0.0

        # Direct RTO drag = wasted shipping + return shipping + damaged inventory + wasted ad CPA on refused orders
        rto_total_drag = r * (
            shipping_cost
            + return_shipping_cost
            + packaging_cost
            + unit_cogs * params.rto_damage_rate
            + params.ad_cpa
        )

        net_margin_pct = (net_profit_placed / expected_net_rev * 100.0) if expected_net_rev > 0 else -100.0
        gross_margin_pct = (
            (expected_net_rev - expected_cogs) / expected_net_rev * 100.0
            if expected_net_rev > 0
            else 0.0
        )

        reported_roas = (gross_price / params.ad_cpa) if params.ad_cpa > 0 else None
        realized_delivered_roas = (expected_net_rev / params.ad_cpa) if params.ad_cpa > 0 else None
        break_even_roas = (gross_price / cm2_before_ads) if cm2_before_ads > 0 else None
        max_affordable_cpa = max(0.0, cm2_before_ads)

        return {
            "effective_gross_price": round(gross_price, 2),
            "net_revenue_per_delivered_ex_vat": round(net_revenue_delivered, 2),
            "vat_payable_per_delivered": round(vat_per_delivered, 2),
            "expected_net_revenue_ex_vat": round(expected_net_rev, 2),
            "expected_vat_payable": round(expected_vat_collected, 2),
            "expected_cogs": round(expected_cogs, 2),
            "expected_shipping_total": round(expected_shipping_total, 2),
            "expected_payment_cod_fee": round(expected_payment_fee, 2),
            "packaging_cost_used": round(packaging_cost, 2),
            "shipping_cost_used": round(shipping_cost, 2),
            "return_shipping_cost_used": round(return_shipping_cost, 2),
            "cod_fee_fixed_used": round(cod_fee_fixed, 2),
            "cod_fee_pct_used": round(cod_fee_pct, 4),
            "rto_total_drag_per_order": round(rto_total_drag, 2),
            "contribution_before_ads": round(cm2_before_ads, 2),
            "ad_cpa": round(params.ad_cpa, 2),
            "net_profit_per_placed_order": round(net_profit_placed, 2),
            "net_profit_per_delivered_order": round(net_profit_delivered, 2),
            "gross_margin_pct": round(gross_margin_pct, 2),
            "net_margin_pct": round(net_margin_pct, 2),
            "reported_platform_roas": round(reported_roas, 2) if reported_roas is not None else None,
            "realized_delivered_roas": (
                round(realized_delivered_roas, 2) if realized_delivered_roas is not None else None
            ),
            "break_even_roas": round(break_even_roas, 2) if break_even_roas is not None else None,
            "max_affordable_cpa": round(max_affordable_cpa, 2),
        }

    def _solve_max_safe_discount_pct(
        self,
        params: UnitEconomicsInput,
        profile: CountryProfile,
        floor_pct_override: Optional[float] = None,
    ) -> float:
        """Binary-search exact maximum discount % keeping net margin >= floor."""
        floor = (
            params.min_net_margin_floor_pct
            if floor_pct_override is None
            else floor_pct_override
        )
        baseline = self._compute_core_metrics(params, profile, discount_override=0.0)
        if baseline["net_margin_pct"] < floor:
            return 0.0

        lo, hi = 0.0, 50.0
        for _ in range(28):
            mid = (lo + hi) / 2.0
            m = self._compute_core_metrics(params, profile, discount_override=mid)
            if m["net_margin_pct"] >= floor and m["net_profit_per_placed_order"] >= 0:
                lo = mid
            else:
                hi = mid
        return round(lo, 1)

    def _solve_price_for_target_margin(
        self, params: UnitEconomicsInput, profile: CountryProfile
    ) -> Optional[float]:
        """Closed-form solution for selling price achieving target net margin %."""
        r = max(0.0, min(0.90, params.expected_return_rate))
        d = 1.0 - r
        vat = profile.vat_rate
        target = max(0.0, min(0.75, params.target_net_margin_pct / 100.0))

        shipping_cost = (
            params.shipping_cost
            if params.shipping_cost is not None
            else profile.default_shipping_cost
        )
        return_shipping_cost = (
            params.return_shipping_cost
            if params.return_shipping_cost is not None
            else profile.default_return_shipping_cost
        )
        packaging_cost = (
            params.packaging_cost
            if params.packaging_cost is not None
            else profile.default_packaging_cost
        )
        is_cod = params.payment_method.upper() in ("COD", "CASH", "CASH_ON_DELIVERY")
        cod_fee_fixed = (
            params.cod_fee_fixed
            if params.cod_fee_fixed is not None
            else (profile.default_cod_fee_fixed if is_cod else 0.0)
        )
        cod_fee_pct = (
            params.cod_fee_pct
            if params.cod_fee_pct is not None
            else (profile.default_cod_fee_pct if is_cod else profile.default_payment_gateway_pct)
        )

        ship_charge_net = (
            params.customer_shipping_charge / (1.0 + vat)
            if params.price_includes_vat
            else params.customer_shipping_charge
        )

        # Let P be effective selling price (after current discount factor k = 1 - disc).
        # Expected net rev = d * (rev_factor * P + ship_charge_net)
        # Payment fee = fixed_fee_exp + fee_price_factor * P
        # Required: (1 - target) * ExpectedNetRev - fee_price_factor * P = FixedCosts
        rev_factor = (1.0 / (1.0 + vat)) if params.price_includes_vat else 1.0
        gross_factor = 1.0 if params.price_includes_vat else (1.0 + vat)
        fee_price_factor = (d * cod_fee_pct * gross_factor) if is_cod else (cod_fee_pct * gross_factor)
        fixed_fee_exp = (d * cod_fee_fixed) if is_cod else cod_fee_fixed

        fixed_costs = (
            (d * params.cogs + r * params.cogs * params.rto_damage_rate)
            + packaging_cost
            + shipping_cost
            + r * return_shipping_cost
            + fixed_fee_exp
            + params.ad_cpa
            - (1.0 - target) * d * ship_charge_net
        )

        denom = (1.0 - target) * d * rev_factor - fee_price_factor
        if denom <= 0.01:
            return None

        disc_factor = max(0.15, 1.0 - max(0.0, min(0.85, params.discount_pct / 100.0)))
        required_effective_price = max(0.0, fixed_costs / denom)
        required_list_price = required_effective_price / disc_factor
        return round(required_list_price, 2)

    def _simulate_bundles(
        self, params: UnitEconomicsInput, profile: CountryProfile
    ) -> List[Dict[str, object]]:
        bundles = []
        configs = [
            ("2-Unit Duo Bundle (10% Off)", "باقة قطعتين (خصم 10%)", 2, 10.0),
            ("3-Unit Family/VIP Bundle (15% Off)", "باقة 3 قطع VIP (خصم 15%)", 3, 15.0),
        ]
        for label_en, label_ar, qty, disc_pct in configs:
            m = self._compute_core_metrics(params, profile, discount_override=disc_pct, units=qty)
            bundles.append(
                {
                    "label_en": label_en,
                    "label_ar": label_ar,
                    "units": qty,
                    "bundle_discount_pct": disc_pct,
                    "bundle_price": m["effective_gross_price"],
                    "net_profit_per_placed_order": m["net_profit_per_placed_order"],
                    "net_margin_pct": m["net_margin_pct"],
                    "break_even_roas": m["break_even_roas"],
                    "reported_platform_roas": m["reported_platform_roas"],
                }
            )
        return bundles

    def _build_rto_sensitivity_curve(
        self, params: UnitEconomicsInput, profile: CountryProfile
    ) -> List[Dict[str, float]]:
        points = []
        for pct in (10, 15, 20, 25, 30, 35, 40, 50):
            sim_params = UnitEconomicsInput(**{**params.__dict__, "expected_return_rate": pct / 100.0})
            m = self._compute_core_metrics(sim_params, profile, discount_override=params.discount_pct)
            points.append(
                {
                    "return_rate_pct": pct,
                    "net_profit_per_order": m["net_profit_per_placed_order"],
                    "net_margin_pct": m["net_margin_pct"],
                    "break_even_roas": m["break_even_roas"] or 0.0,
                }
            )
        return points

    def _diagnose_health(
        self,
        metrics: Dict[str, object],
        params: UnitEconomicsInput,
        profile: CountryProfile,
        recommended_price: Optional[float],
        monthly_profit_uplift: float,
        max_safe_discount_pct: float,
    ) -> tuple[str, List[str], List[str]]:
        cm2 = float(metrics["contribution_before_ads"])
        net_profit = float(metrics["net_profit_per_placed_order"])
        net_margin = float(metrics["net_margin_pct"])
        beroas = metrics["break_even_roas"]
        cur = profile.currency
        sym = profile.currency_symbol

        rec_en: List[str] = []
        rec_ar: List[str] = []

        if cm2 <= 0:
            status = "STRUCTURAL_LOSS"
            rec_en.append(
                f"CRITICAL: Order loses money even before ad spend (CM2 = {cm2:,.2f} {cur}). "
                "Raise retail price or reduce COGS/shipping immediately."
            )
            rec_ar.append(
                f"تحذير حرج: الطلب يحقق خسارة حتى قبل تكلفة الإعلانات ({cm2:,.2f} {sym}). "
                "ارفع السعر فوراً أو قلل تكلفة المنتج والشحن."
            )
        elif net_profit < 0:
            status = "UNPROFITABLE_STOP_ADS"
            rec_en.append(
                f"Ad CPA ({params.ad_cpa:,.2f} {cur}) exceeds max affordable CPA "
                f"({metrics['max_affordable_cpa']:,.2f} {cur}). Pause unprofitable ad sets or "
                f"reach Break-Even ROAS >= {beroas}x."
            )
            rec_ar.append(
                f"تكلفة الاستحواذ الإعلانية ({params.ad_cpa:,.2f} {sym}) أعلى من الحد الأقصى المربح "
                f"({metrics['max_affordable_cpa']:,.2f} {sym}). أوقف الحملات الخاسرة أو ارفع العائد ROAS فوق {beroas}x."
            )
        elif net_margin < 12.0:
            status = "THIN_MARGIN_OPTIMIZE"
            rec_en.append(
                f"Thin net margin ({net_margin:.1f}%). Do NOT run discounts above {max_safe_discount_pct:.1f}% — "
                "push 2-unit bundles to lift AOV and cut break-even ROAS."
            )
            rec_ar.append(
                f"هامش ربح ضيق ({net_margin:.1f}%). لا تمنح خصومات تتجاوز {max_safe_discount_pct:.1f}% — "
                "فعّل باقات القطعتين لرفع متوسط السلة وتخفيض نقطة التعادل."
            )
        else:
            status = "PROFITABLE_SCALE"
            rec_en.append(
                f"Healthy scalable economics ({net_margin:.1f}% net margin; Break-Even ROAS {beroas}x). "
                f"Safe to scale Meta/TikTok spend while keeping CPA <= {metrics['max_affordable_cpa']:,.2f} {cur}."
            )
            rec_ar.append(
                f"اقتصاديات وحدة قوية وقابلة للتوسع (صافي هامش {net_margin:.1f}% ونقطة تعادل ROAS {beroas}x). "
                f"يمكن مضاعفة ميزانية الإعلانات طالما بقيت تكلفة الطلب أقل من {metrics['max_affordable_cpa']:,.2f} {sym}."
            )

        if recommended_price is not None and recommended_price > params.selling_price * 1.02:
            rec_en.append(
                f"To hit {params.target_net_margin_pct:.0f}% target net margin at current RTO "
                f"({params.expected_return_rate*100:.0f}%), reprice SKU to {recommended_price:,.2f} {cur}."
            )
            rec_ar.append(
                f"لتحقيق هامش ربح مستهدف {params.target_net_margin_pct:.0f}% عند نسبة المرتجعات الحالية "
                f"({params.expected_return_rate*100:.0f}%)، يُنصح بتسعير المنتج عند {recommended_price:,.2f} {sym}."
            )

        if monthly_profit_uplift > 0 and params.expected_return_rate >= 0.15:
            rec_en.append(
                f"Enabling WhatsApp COD verification to trim RTO by 40% adds "
                f"+{monthly_profit_uplift:,.2f} {cur}/month in pure net profit."
            )
            rec_ar.append(
                f"تفعيل تأكيد طلبات واتساب لخفض المرتجعات بنسبة 40% يضيف "
                f"+{monthly_profit_uplift:,.2f} {sym} شهرياً مباشرة إلى صافي أرباحك."
            )

        return status, rec_en, rec_ar
