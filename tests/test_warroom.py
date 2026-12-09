"""Comprehensive automated unit & live HTTP integration tests for MENA E-Commerce AI War-Room."""

from __future__ import annotations

import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from commerce_warroom import (  # noqa: E402
    CartRecoveryAgent,
    CatalogSEOOptimizer,
    CODFraudScorer,
    MarginPricingEngine,
    UnitEconomicsInput,
    convert_currency,
)
from commerce_warroom.server import create_server  # noqa: E402


class TestCODFraudScorer(unittest.TestCase):
    """Tests for COD return & fake-order risk engine across EG, SA, and AE."""

    def setUp(self) -> None:
        self.scorer = CODFraudScorer()

    def test_low_risk_egypt_loyal_buyer_auto_confirm(self) -> None:
        result = self.scorer.score_order(
            {
                "order_id": "EG-SAFE-1",
                "country": "EG",
                "customer_name": "أحمد محمود حسن",
                "phone": "+201023489120",
                "address": "14 شارع التسعين الشمالي التجمع الخامس عمارة 8 شقة 12",
                "city_or_governorate": "القاهرة",
                "order_total": 1450,
                "prior_orders": 4,
                "prior_delivered": 4,
                "prior_canceled_or_rto": 0,
                "order_hour_local": 15,
            }
        )
        self.assertEqual(result["recommended_action"], "AUTO_CONFIRM")
        self.assertEqual(result["risk_tier"], "LOW")
        self.assertLess(result["risk_score"], 30)
        self.assertEqual(result["normalized_phone"], "+201023489120")

    def test_medium_risk_saudi_vague_address_whatsapp_otp(self) -> None:
        result = self.scorer.score_order(
            {
                "order_id": "SA-MED-1",
                "country": "SA",
                "customer_name": "نورة السبيعي",
                "phone": "0542198374",
                "address": "حي الصفراء بريدة",
                "city_or_governorate": "القصيم",
                "order_total": 490,
                "prior_delivered": 0,
                "prior_canceled_or_rto": 1,
                "order_hour_local": 2,
            }
        )
        self.assertEqual(result["recommended_action"], "WHATSAPP_OTP_VERIFY")
        self.assertEqual(result["risk_tier"], "MEDIUM")
        self.assertTrue(result["whatsapp_verification_required"])
        self.assertTrue(30 <= result["risk_score"] < 60)
        self.assertEqual(result["normalized_phone"], "+966542198374")

    def test_high_risk_uae_new_cod_requires_prepaid(self) -> None:
        result = self.scorer.score_order(
            {
                "order_id": "AE-HIGH-1",
                "country": "AE",
                "customer_name": "Omar Al Zaabi",
                "phone": "0553829104",
                "address": "Al Nakheel Area Fujairah",
                "city_or_governorate": "Fujairah",
                "order_total": 1850,
                "prior_delivered": 0,
                "prior_canceled_or_rto": 1,
                "recent_orders_24h": 2,
                "order_hour_local": 3,
            }
        )
        self.assertEqual(result["recommended_action"], "PREPAID_REQUIRED")
        self.assertEqual(result["risk_tier"], "HIGH")
        self.assertGreater(result["suggested_prepaid_deposit"], 0)
        self.assertEqual(result["normalized_phone"], "+971553829104")

    def test_critical_egypt_burner_phone_midnight_attack_manual_review(self) -> None:
        result = self.scorer.score_order(
            {
                "order_id": "EG-CRIT-1",
                "country": "EG",
                "customer_name": "test 123",
                "phone": "٠١٠٠٠٠٠٠٠٠١",  # Arabic-Indic digits + synthetic burner pattern
                "address": "اسوان",
                "city_or_governorate": "أسوان",
                "order_total": 5900,
                "item_count": 6,
                "prior_delivered": 0,
                "prior_canceled_or_rto": 3,
                "recent_orders_24h": 4,
                "order_hour_local": 3,
            }
        )
        self.assertEqual(result["recommended_action"], "MANUAL_REVIEW")
        self.assertEqual(result["risk_tier"], "CRITICAL")
        self.assertGreaterEqual(result["risk_score"], 80)
        self.assertTrue(len(result["reasons_ar"]) >= 4)
        self.assertTrue(len(result["reasons_en"]) >= 4)

    def test_saudi_national_address_bonus_and_blacklist_override(self) -> None:
        clean = self.scorer.score_order(
            {
                "country": "SA",
                "customer_name": "خالد الدوسري",
                "phone": "+966559182736",
                "address": "حي الملقا، الرياض، RRRD2929",
                "city_or_governorate": "الرياض",
                "order_total": 280,
                "order_hour_local": 14,
            }
        )
        codes = [s["code"] for s in clean["signals"]]
        self.assertIn("SAUDI_NATIONAL_ADDRESS_VERIFIED", codes)
        self.assertEqual(clean["recommended_action"], "AUTO_CONFIRM")

        blacklisted = self.scorer.score_order(
            {
                "country": "SA",
                "customer_name": "خالد الدوسري",
                "phone": "+966559182736",
                "address": "الرياض",
                "city_or_governorate": "الرياض",
                "order_total": 1200,
                "is_blacklisted_phone": True,
                "prior_canceled_or_rto": 2,
                "order_hour_local": 3,
            }
        )
        self.assertGreaterEqual(blacklisted["risk_score"], 80)
        self.assertEqual(blacklisted["recommended_action"], "MANUAL_REVIEW")


class TestMarginPricingEngine(unittest.TestCase):
    """Tests for EGP 14%, SAR 15% ZATCA, and AED 5% unit economics & optimization."""

    def setUp(self) -> None:
        self.engine = MarginPricingEngine()

    def test_egypt_14_pct_vat_and_roas_math(self) -> None:
        report = self.engine.analyze(
            {
                "country": "EG",
                "selling_price": 1140.0,  # Exact 1000 ex-VAT + 140 VAT
                "cogs": 350.0,
                "ad_cpa": 150.0,
                "expected_return_rate": 0.20,
                "shipping_cost": 65.0,
                "return_shipping_cost": 55.0,
                "cod_fee_fixed": 15.0,
                "cod_fee_pct": 0.0,
                "packaging_cost": 20.0,
                "rto_damage_rate": 0.0,
                "monthly_orders": 1000,
            }
        )
        ue = report["unit_economics"]
        self.assertAlmostEqual(ue["net_revenue_per_delivered_ex_vat"], 1000.0, places=2)
        self.assertAlmostEqual(ue["vat_payable_per_delivered"], 140.0, places=2)
        # Expected net rev = 0.8 * 1000 = 800; expected COGS = 0.8 * 350 = 280
        # Packaging = 20; shipping = 65 + 0.2 * 55 = 76; COD = 0.8 * 15 = 12
        # CM2 = 800 - 280 - 20 - 76 - 12 = 412; Net profit = 412 - 150 = 262
        self.assertAlmostEqual(ue["expected_net_revenue_ex_vat"], 800.0, places=2)
        self.assertAlmostEqual(ue["contribution_before_ads"], 412.0, places=2)
        self.assertAlmostEqual(ue["net_profit_per_placed_order"], 262.0, places=2)
        self.assertAlmostEqual(ue["break_even_roas"], round(1140.0 / 412.0, 2), places=2)
        self.assertEqual(report["health_status"], "PROFITABLE_SCALE")

    def test_saudi_15_pct_zatca_vat_and_rto_drag(self) -> None:
        low_rto = self.engine.analyze(
            {"country": "SA", "selling_price": 345.0, "cogs": 110.0, "ad_cpa": 55.0, "expected_return_rate": 0.12}
        )
        high_rto = self.engine.analyze(
            {"country": "SA", "selling_price": 345.0, "cogs": 110.0, "ad_cpa": 55.0, "expected_return_rate": 0.35}
        )
        self.assertEqual(low_rto["currency"], "SAR")
        self.assertAlmostEqual(low_rto["unit_economics"]["net_revenue_per_delivered_ex_vat"], 300.0, places=2)
        self.assertAlmostEqual(low_rto["unit_economics"]["vat_payable_per_delivered"], 45.0, places=2)
        self.assertGreater(
            low_rto["unit_economics"]["net_profit_per_placed_order"],
            high_rto["unit_economics"]["net_profit_per_placed_order"],
        )
        self.assertGreater(high_rto["monthly_projection"]["monthly_profit_uplift_with_ai"], 0)

    def test_uae_5_pct_vat_and_bundle_uplift(self) -> None:
        report = self.engine.analyze(
            {"country": "AE", "selling_price": 420.0, "cogs": 130.0, "ad_cpa": 75.0, "expected_return_rate": 0.20}
        )
        self.assertEqual(report["currency"], "AED")
        self.assertAlmostEqual(report["unit_economics"]["net_revenue_per_delivered_ex_vat"], 400.0, places=2)
        self.assertAlmostEqual(report["unit_economics"]["vat_payable_per_delivered"], 20.0, places=2)

        single_profit = report["unit_economics"]["net_profit_per_placed_order"]
        duo_bundle = report["pricing_optimization"]["bundles"][0]
        trio_bundle = report["pricing_optimization"]["bundles"][1]
        self.assertGreater(duo_bundle["net_profit_per_placed_order"], single_profit)
        self.assertGreater(trio_bundle["net_profit_per_placed_order"], duo_bundle["net_profit_per_placed_order"])
        self.assertLess(duo_bundle["break_even_roas"], report["unit_economics"]["break_even_roas"])

    def test_target_margin_repricing_roundtrip_accuracy(self) -> None:
        base_input = {
            "country": "SA",
            "selling_price": 260.0,
            "cogs": 110.0,
            "ad_cpa": 65.0,
            "expected_return_rate": 0.25,
            "target_net_margin_pct": 22.0,
        }
        initial = self.engine.analyze(base_input)
        rec_price = initial["pricing_optimization"]["recommended_selling_price"]
        self.assertIsNotNone(rec_price)

        repriced = self.engine.analyze({**base_input, "selling_price": rec_price})
        self.assertAlmostEqual(repriced["unit_economics"]["net_margin_pct"], 22.0, delta=0.25)

    def test_unprofitable_and_structural_loss_detection(self) -> None:
        loss_ads = self.engine.analyze(
            {"country": "EG", "selling_price": 900.0, "cogs": 420.0, "ad_cpa": 390.0, "expected_return_rate": 0.30}
        )
        self.assertEqual(loss_ads["health_status"], "UNPROFITABLE_STOP_ADS")
        self.assertLess(loss_ads["unit_economics"]["net_profit_per_placed_order"], 0)

        structural = self.engine.analyze(
            {"country": "EG", "selling_price": 400.0, "cogs": 350.0, "ad_cpa": 80.0, "expected_return_rate": 0.35}
        )
        self.assertEqual(structural["health_status"], "STRUCTURAL_LOSS")
        self.assertIsNone(structural["unit_economics"]["break_even_roas"])

    def test_currency_conversion_helper(self) -> None:
        sar = convert_currency(5000.0, "EGP", "SAR")
        self.assertAlmostEqual(sar, 375.0, places=2)
        same = convert_currency(120.5, "AED", "AED")
        self.assertEqual(same, 120.5)


class TestCartRecoveryAgent(unittest.TestCase):
    """Tests for dialect localization & strict margin-safe discount floor enforcement."""

    def setUp(self) -> None:
        self.agent = CartRecoveryAgent()

    def test_margin_guardrail_clamps_excessive_discount(self) -> None:
        # Tight margin SKU: requesting 25% discount MUST be clamped or converted to zero-erosion perk
        res = self.agent.generate_sequence(
            {
                "country": "EG",
                "dialect": "eg",
                "customer_name": "أحمد الشريف",
                "product_name": "قلاية هوائية ديجيتال 7 لتر",
                "cart_value": 1200.0,
                "cogs": 520.0,
                "ad_cpa": 180.0,
                "expected_return_rate": 0.25,
                "requested_discount_pct": 25.0,
                "min_net_margin_floor_pct": 8.0,
            }
        )
        mg = res["margin_guardrail"]
        self.assertTrue(mg["discount_clamped"])
        self.assertLessEqual(mg["approved_discount_pct"], mg["max_safe_discount_pct"])
        self.assertGreaterEqual(mg["projected_net_profit_after_incentive"], 0.0)
        self.assertTrue(mg["margin_protected"])

    def test_tight_margin_triggers_zero_erosion_vip_perk(self) -> None:
        res = self.agent.generate_sequence(
            {
                "country": "SA",
                "dialect": "gulf",
                "customer_name": "عبدالله الحربي",
                "product_name": "ماكينة قهوة",
                "cart_value": 300.0,
                "cogs": 155.0,
                "ad_cpa": 55.0,
                "expected_return_rate": 0.25,
                "requested_discount_pct": 15.0,
                "min_net_margin_floor_pct": 10.0,
            }
        )
        mg = res["margin_guardrail"]
        self.assertEqual(mg["incentive_mode"], "ZERO_EROSION_PERK")
        self.assertEqual(mg["approved_discount_pct"], 0.0)
        self.assertTrue(mg["discount_clamped"])

    def test_three_step_sequence_and_dialects(self) -> None:
        eg_res = self.agent.generate_sequence(
            {"country": "EG", "dialect": "eg", "customer_name": "محمود", "product_name": "خلاط", "cart_value": 1800, "cogs": 500, "ad_cpa": 150}
        )
        gulf_res = self.agent.generate_sequence(
            {"country": "SA", "dialect": "gulf", "customer_name": "سعود", "product_name": "عود فاخر", "cart_value": 450, "cogs": 110, "ad_cpa": 45}
        )
        en_res = self.agent.generate_sequence(
            {"country": "AE", "dialect": "en", "customer_name": "Sarah", "product_name": "Smart Diffuser", "cart_value": 500, "cogs": 120, "ad_cpa": 50}
        )

        self.assertEqual([s["delay"] for s in eg_res["steps"]], ["15m", "4h", "24h"])
        self.assertIn("أهلاً يا محمود", eg_res["steps"][0]["message_primary"])
        self.assertIn("حياك الله", gulf_res["steps"][0]["message_primary"])
        self.assertIn("Hi Sarah", en_res["steps"][0]["message_primary"])

    def test_cod_confirmation_scenario_includes_otp(self) -> None:
        res = self.agent.generate_sequence(
            {
                "country": "SA",
                "scenario": "COD_CONFIRMATION",
                "customer_name": "فهد القحطاني",
                "product_name": "ساعة ذكية",
                "order_id": "SA-5001",
                "verification_otp": "7391",
                "cart_value": 399,
            }
        )
        self.assertEqual([s["delay"] for s in res["steps"]], ["0m", "2h", "12h"])
        self.assertIn("7391", res["steps"][0]["message_primary"])


class TestCatalogSEOOptimizer(unittest.TestCase):
    """Tests for Arabic/English SEO, GEO/AEO FAQs, and Schema.org JSON-LD."""

    def test_generates_valid_schema_org_product_and_faq_json_ld(self) -> None:
        opt = CatalogSEOOptimizer()
        res = opt.optimize(
            {
                "country": "SA",
                "title_ar": "ماكينة قهوة إسبريسو ديجيتال 20 بار",
                "title_en": "Digital Espresso Coffee Machine 20 Bar",
                "brand": "ELARABY",
                "category": "أجهزة القهوة",
                "price": 749.0,
                "sku": "ESP-20BAR-SA",
                "warranty_months": 24,
                "features_ar": ["ضغط احترافي 20 بار", "شاشة لمس رقمية", "غلاية ستانلس ستيل"],
            }
        )
        product_ld = res["json_ld_product"]
        self.assertEqual(product_ld["@context"], "https://schema.org")
        self.assertEqual(product_ld["@type"], "Product")
        self.assertEqual(product_ld["offers"]["priceCurrency"], "SAR")
        self.assertEqual(product_ld["offers"]["price"], "749.00")
        self.assertEqual(res["json_ld_faq"]["@type"], "FAQPage")
        self.assertEqual(len(res["geo_aeo_faqs"]["ar"]), 4)
        self.assertEqual(res["readiness_score"], 100)
        self.assertIn('<script type="application/ld+json">', res["html_embed_snippet"])


class TestN8NWorkflowIntegrity(unittest.TestCase):
    """Validates importable n8n workflow JSON structure, error branches, and zero secrets."""

    def test_n8n_workflow_valid_error_handled_and_zero_secrets(self) -> None:
        wf_path = ROOT_DIR / "n8n_workflows" / "mena_cod_whatsapp_recovery.json"
        raw_text = wf_path.read_text(encoding="utf-8")
        wf = json.loads(raw_text)

        self.assertIn("nodes", wf)
        self.assertIn("connections", wf)
        node_names = {n["name"] for n in wf["nodes"]}

        # Every connection source and target must reference an existing node
        for src_name, conn_obj in wf["connections"].items():
            self.assertIn(src_name, node_names)
            for branch in conn_obj.get("main", []):
                for edge in branch:
                    self.assertIn(edge["node"], node_names)

        # Every HTTP Request node must have retryOnFail + continueErrorOutput + wired error branch
        http_nodes = [n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.httpRequest"]
        self.assertGreaterEqual(len(http_nodes), 3)
        for node in http_nodes:
            self.assertTrue(node.get("retryOnFail"), f"{node['name']} missing retryOnFail")
            self.assertEqual(node.get("onError"), "continueErrorOutput", f"{node['name']} missing continueErrorOutput")
            outputs = wf["connections"][node["name"]]["main"]
            self.assertGreaterEqual(len(outputs), 2, f"{node['name']} missing error branch wiring")
            self.assertTrue(len(outputs[1]) >= 1, f"{node['name']} error output is empty")

        # Zero hardcoded secrets or forbidden $env usage in expressions
        for forbidden in ("EAAG", "sk-", "ghp_", "gho_", "$env."):
            self.assertNotIn(forbidden, raw_text)


class TestWarRoomRESTServer(unittest.TestCase):
    """Live HTTP integration tests against ThreadingHTTPServer on an ephemeral port."""

    @classmethod
    def setUpClass(cls) -> None:
        os.environ["WARROOM_QUIET_LOGS"] = "true"
        cls.server = create_server(host="127.0.0.1", port=0, api_key="", web_dir=ROOT_DIR / "web")
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def _request(
        self, path: str, method: str = "GET", payload: dict | None = None, headers: dict | None = None, base_url: str | None = None
    ) -> tuple[int, str]:
        url = f"{base_url or self.base_url}{path}"
        req_headers = dict(headers or {})
        body_bytes = None
        if payload is not None:
            body_bytes = json.dumps(payload).encode("utf-8")
            req_headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=body_bytes, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, resp.read().decode("utf-8")
        except urllib.error.HTTPError as err:
            return err.code, err.read().decode("utf-8")

    def test_health_and_web_dashboard_routes(self) -> None:
        status, body = self._request("/api/health")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(set(data["supported_countries"]), {"EG", "SA", "AE"})

        status_ui, html = self._request("/")
        self.assertEqual(status_ui, 200)
        self.assertIn("MENA E-Commerce AI War-Room", html)

    def test_score_cod_and_dashboard_summary_endpoints(self) -> None:
        status, body = self._request(
            "/api/score-cod",
            method="POST",
            payload={
                "order_id": "LIVE-EG-100",
                "country": "EG",
                "customer_name": "كريم عادل",
                "phone": "01092837465",
                "address": "طنطا",
                "city_or_governorate": "الغربية",
                "order_total": 2200,
                "order_hour_local": 2,
            },
        )
        self.assertEqual(status, 200)
        scored = json.loads(body)
        self.assertEqual(scored["order_id"], "LIVE-EG-100")
        self.assertIn("recommended_whatsapp_script", scored)

        status_sum, sum_body = self._request("/api/dashboard-summary?country=EG")
        self.assertEqual(status_sum, 200)
        summary = json.loads(sum_body)
        self.assertEqual(summary["currency"], "EGP")
        self.assertTrue(any(o["order_id"] == "LIVE-EG-100" for o in summary["recent_orders_feed"]))

    def test_unit_economics_cart_recovery_and_seo_endpoints(self) -> None:
        st1, b1 = self._request(
            "/api/unit-economics",
            method="POST",
            payload={"country": "SA", "selling_price": 389, "cogs": 125, "ad_cpa": 58, "expected_return_rate": 0.24},
        )
        self.assertEqual(st1, 200)
        self.assertEqual(json.loads(b1)["currency"], "SAR")

        st2, b2 = self._request(
            "/api/cart-recovery",
            method="POST",
            payload={"country": "AE", "dialect": "gulf", "customer_name": "زايد", "product_name": "عطر عود", "cart_value": 450, "requested_discount_pct": 12},
        )
        self.assertEqual(st2, 200)
        self.assertEqual(len(json.loads(b2)["steps"]), 3)

        st3, b3 = self._request(
            "/api/catalog-seo",
            method="POST",
            payload={"country": "EG", "title_ar": "مكنسة كهربائية 2200 وات", "brand": "ELARABY", "price": 4990},
        )
        self.assertEqual(st3, 200)
        self.assertEqual(json.loads(b3)["json_ld_product"]["@type"], "Product")

    def test_api_key_authentication_and_bad_request_handling(self) -> None:
        # Bad country returns structured 400
        st_bad, body_bad = self._request(
            "/api/unit-economics", method="POST", payload={"country": "ZZ", "selling_price": 100}
        )
        self.assertEqual(st_bad, 400)
        self.assertEqual(json.loads(body_bad)["error"], "validation_error")

        # Spin up a separate secured server instance with API key required
        sec_server = create_server(host="127.0.0.1", port=0, api_key="top-secret-test-key", web_dir=ROOT_DIR / "web")
        sec_port = sec_server.server_address[1]
        sec_thread = threading.Thread(target=sec_server.serve_forever, daemon=True)
        sec_thread.start()
        try:
            sec_url = f"http://127.0.0.1:{sec_port}"
            st_unauth, _ = self._request("/api/dashboard-summary", base_url=sec_url)
            self.assertEqual(st_unauth, 401)

            st_ok, _ = self._request(
                "/api/dashboard-summary",
                headers={"X-API-Key": "top-secret-test-key"},
                base_url=sec_url,
            )
            self.assertEqual(st_ok, 200)
        finally:
            sec_server.shutdown()
            sec_server.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
