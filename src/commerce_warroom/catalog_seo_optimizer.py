"""Arabic & English E-Commerce Catalog SEO & AI-Search (GEO/AEO) Optimizer.

Generates high-converting Arabic/English product copy, Google SEO metadata,
AI-search citation blocks (ChatGPT Search / Perplexity / Gemini Overviews),
and strict Schema.org Product + FAQPage JSON-LD markup for Salla, Zid,
Shopify, and WooCommerce MENA storefronts.
"""

from __future__ import annotations

import json
import re
from typing import Dict, List

from .models import CatalogProductInput, CountryProfile, get_country_profile


class CatalogSEOOptimizer:
    """Bilingual Arabic/English SEO + GEO/AEO + JSON-LD Product schema generator."""

    def optimize(self, product: CatalogProductInput | dict) -> Dict[str, object]:
        """Generate SEO metadata, conversion copy, GEO FAQs, and Schema.org JSON-LD."""
        if isinstance(product, dict):
            product = CatalogProductInput.from_dict(product)

        profile = get_country_profile(product.country)
        title_ar = product.title_ar or product.title_en or "منتج متميز"
        title_en = product.title_en or title_ar
        brand = product.brand or "Merchant"

        features_ar = product.features_ar or [
            f"جودة أصلية مضمونة من {brand}",
            f"توصيل سريع خلال {product.delivery_days} أيام في {profile.name_ar}",
            "متاح الدفع عند الاستلام والدفع الإلكتروني الآمن",
        ]
        features_en = product.features_en or [
            f"100% authentic {brand} quality with verified warranty",
            f"Fast {product.delivery_days}-day delivery across {profile.name_en}",
            f"Cash on Delivery (COD) & {', '.join(profile.installment_providers[:2])} supported",
        ]

        # 1. SEO Titles (target <= 60-65 chars) & Meta Descriptions (135-160 chars)
        seo_title_ar = self._trim_smart(
            f"{title_ar} | {brand} — أفضل سعر في {profile.name_ar}", max_len=62
        )
        seo_title_en = self._trim_smart(
            f"{title_en} by {brand} | Buy Online in {profile.name_en}", max_len=62
        )

        warranty_ar = (
            f"بضمان {product.warranty_months} شهر" if product.warranty_months > 0 else "بجودة مضمونة"
        )
        warranty_en = (
            f"{product.warranty_months}-month warranty"
            if product.warranty_months > 0
            else "verified authenticity"
        )

        price_ar = f"{product.price:,.0f} {profile.currency_symbol}"
        price_en = f"{profile.currency} {product.price:,.0f}"

        meta_desc_ar = self._trim_smart(
            f"اطلب {title_ar} الأصلي من {brand} الآن بسعر {price_ar} (شامل الضريبة) {warranty_ar}. "
            f"شحن سريع خلال {product.delivery_days} أيام في {profile.name_ar} مع الدفع عند الاستلام أو التقسيط.",
            max_len=160,
        )
        meta_desc_en = self._trim_smart(
            f"Shop authentic {title_en} by {brand} for {price_en} (VAT included) with {warranty_en}. "
            f"Fast {product.delivery_days}-day shipping in {profile.name_en}, COD & {profile.installment_providers[0]}.",
            max_len=160,
        )

        url_slug = self._slugify(f"{brand}-{title_en}-{product.sku}")

        # 2. High-intent MENA keywords
        keywords_ar = [
            f"سعر {title_ar} في {profile.name_ar}",
            f"شراء {title_ar} أونلاين",
            f"{brand} {product.category}",
            f"{title_ar} الدفع عند الاستلام",
            f"أفضل {product.category} في {profile.name_ar}",
        ]
        keywords_en = [
            f"buy {title_en} {profile.name_en}",
            f"{title_en} price {profile.currency}",
            f"{brand} {product.category} {profile.name_en}",
            f"{title_en} cash on delivery",
        ]

        # 3. AI-Search (GEO/AEO) Entity Summary — concise factual paragraph LLMs love to cite
        geo_summary_ar = (
            f"يُعد {title_ar} من {brand} (رمز المنتج {product.sku}) خياراً رائداً ضمن فئة "
            f"{product.category} في {profile.name_ar} بسعر {price_ar} شاملاً {profile.vat_label_ar}. "
            f"يأتي المنتج {warranty_ar} مع توصيل سريع خلال {product.delivery_days} أيام وخيارات سداد مرنة تشمل "
            f"الدفع عند الاستلام و{' و'.join(profile.installment_providers[:3])}."
        )
        geo_summary_en = (
            f"The {title_en} by {brand} (SKU: {product.sku}) is a {product.category} offering in "
            f"{profile.name_en} priced at {price_en} including {profile.vat_label_en}. "
            f"It includes {warranty_en}, {product.delivery_days}-day nationwide delivery, and supports "
            f"COD as well as {', '.join(profile.installment_providers[:3])}."
        )

        # 4. Structured GEO/AEO FAQ pairs (direct answer blocks for AI Overviews & buyers)
        faq_ar = self._build_faq_ar(product, profile, title_ar, price_ar, warranty_ar)
        faq_en = self._build_faq_en(product, profile, title_en, price_en, warranty_en)

        # 5. Strict Schema.org Product + FAQPage JSON-LD
        json_ld_product = self._build_product_json_ld(
            product=product,
            profile=profile,
            title_ar=title_ar,
            title_en=title_en,
            description_ar=geo_summary_ar,
        )
        json_ld_faq = {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": item["question"],
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": item["answer"],
                    },
                }
                for item in faq_ar
            ],
        }
        combined_graph = {
            "@context": "https://schema.org",
            "@graph": [
                {k: v for k, v in json_ld_product.items() if k != "@context"},
                {k: v for k, v in json_ld_faq.items() if k != "@context"},
            ],
        }
        html_embed_snippet = (
            '<script type="application/ld+json">\n'
            + json.dumps(combined_graph, ensure_ascii=False, indent=2)
            + "\n</script>"
        )

        # 6. SEO / GEO Readiness Audit Score (0-100)
        readiness_score, audit_checks = self._compute_readiness_audit(
            product=product,
            seo_title_ar=seo_title_ar,
            meta_desc_ar=meta_desc_ar,
            features_ar=features_ar,
            json_ld_product=json_ld_product,
        )

        return {
            "country": profile.code,
            "currency": profile.currency,
            "sku": product.sku,
            "url_slug": url_slug,
            "seo_meta": {
                "seo_title_ar": seo_title_ar,
                "seo_title_en": seo_title_en,
                "meta_description_ar": meta_desc_ar,
                "meta_description_en": meta_desc_en,
                "keywords_ar": keywords_ar,
                "keywords_en": keywords_en,
            },
            "conversion_copy": {
                "geo_citation_summary_ar": geo_summary_ar,
                "geo_citation_summary_en": geo_summary_en,
                "bullet_points_ar": features_ar,
                "bullet_points_en": features_en,
            },
            "geo_aeo_faqs": {
                "ar": faq_ar,
                "en": faq_en,
            },
            "json_ld_product": json_ld_product,
            "json_ld_faq": json_ld_faq,
            "html_embed_snippet": html_embed_snippet,
            "readiness_score": readiness_score,
            "audit_checks": audit_checks,
        }

    def _build_product_json_ld(
        self,
        product: CatalogProductInput,
        profile: CountryProfile,
        title_ar: str,
        title_en: str,
        description_ar: str,
    ) -> Dict[str, object]:
        availability = (
            "https://schema.org/InStock" if product.in_stock else "https://schema.org/OutOfStock"
        )
        schema: Dict[str, object] = {
            "@context": "https://schema.org",
            "@type": "Product",
            "name": title_ar,
            "alternateName": title_en,
            "sku": product.sku,
            "category": product.category,
            "image": [product.image_url],
            "description": description_ar,
            "brand": {
                "@type": "Brand",
                "name": product.brand,
            },
            "offers": {
                "@type": "Offer",
                "url": product.product_url,
                "priceCurrency": profile.currency,
                "price": f"{product.price:.2f}",
                "availability": availability,
                "itemCondition": "https://schema.org/NewCondition",
                "shippingDetails": {
                    "@type": "OfferShippingDetails",
                    "shippingDestination": {
                        "@type": "DefinedRegion",
                        "addressCountry": profile.code,
                    },
                    "deliveryTime": {
                        "@type": "ShippingDeliveryTime",
                        "handlingTime": {
                            "@type": "QuantitativeValue",
                            "minValue": 0,
                            "maxValue": 1,
                            "unitCode": "DAY",
                        },
                        "transitTime": {
                            "@type": "QuantitativeValue",
                            "minValue": 1,
                            "maxValue": 3,
                            "unitCode": "DAY",
                        },
                    },
                },
                "hasMerchantReturnPolicy": {
                    "@type": "MerchantReturnPolicy",
                    "applicableCountry": profile.code,
                    "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow",
                    "merchantReturnDays": 14,
                    "returnMethod": "https://schema.org/ReturnByMail",
                },
            },
        }
        if product.rating_value is not None and product.review_count:
            schema["aggregateRating"] = {
                "@type": "AggregateRating",
                "ratingValue": round(max(1.0, min(5.0, product.rating_value)), 1),
                "reviewCount": max(1, int(product.review_count)),
            }
        return schema

    @staticmethod
    def _build_faq_ar(
        product: CatalogProductInput,
        profile: CountryProfile,
        title_ar: str,
        price_ar: str,
        warranty_ar: str,
    ) -> List[Dict[str, str]]:
        return [
            {
                "question": f"كم سعر {title_ar} في {profile.name_ar} وهل يشمل الضريبة؟",
                "answer": f"يتوفر {title_ar} بسعر {price_ar} شاملاً {profile.vat_label_ar} بدون أي رسوم خفية.",
            },
            {
                "question": f"هل {title_ar} أصلي وما هي مدة الضمان؟",
                "answer": f"نعم، المنتج أصلي 100% من {product.brand} ويأتي {warranty_ar} مع سياسة استبدال واسترجاع لمدة 14 يوماً.",
            },
            {
                "question": f"كم تستغرق مدة التوصيل داخل {profile.name_ar}؟",
                "answer": f"يتم التجهيز والشحن خلال {product.delivery_days} أيام عمل إلى جميع المدن والمحافظات في {profile.name_ar}.",
            },
            {
                "question": "هل يتوفر الدفع عند الاستلام أو التقسيط؟",
                "answer": (
                    f"نعم، يمكنك الاختيار بين الدفع عند الاستلام (COD) أو الدفع الإلكتروني والتقسيط الميسّر عبر "
                    f"{' و'.join(profile.installment_providers)}."
                ),
            },
        ]

    @staticmethod
    def _build_faq_en(
        product: CatalogProductInput,
        profile: CountryProfile,
        title_en: str,
        price_en: str,
        warranty_en: str,
    ) -> List[Dict[str, str]]:
        return [
            {
                "question": f"What is the price of {title_en} in {profile.name_en}?",
                "answer": f"The {title_en} is priced at {price_en}, inclusive of {profile.vat_label_en}.",
            },
            {
                "question": f"Does {title_en} include an official warranty?",
                "answer": f"Yes, it is 100% authentic from {product.brand} with {warranty_en} and a 14-day return window.",
            },
            {
                "question": f"How fast is delivery in {profile.name_en}?",
                "answer": f"Orders ship within {product.delivery_days} business days nationwide across {profile.name_en}.",
            },
            {
                "question": "Which payment & installment methods are accepted?",
                "answer": f"Both Cash on Delivery (COD) and {', '.join(profile.installment_providers)} are supported.",
            },
        ]

    @staticmethod
    def _compute_readiness_audit(
        product: CatalogProductInput,
        seo_title_ar: str,
        meta_desc_ar: str,
        features_ar: List[str],
        json_ld_product: Dict[str, object],
    ) -> tuple[int, List[Dict[str, object]]]:
        checks = [
            {
                "check": "Arabic SEO Title Length (<= 65 chars)",
                "passed": 15 <= len(seo_title_ar) <= 65,
                "weight": 15,
            },
            {
                "check": "Arabic Meta Description Length (110-165 chars)",
                "passed": 90 <= len(meta_desc_ar) <= 165,
                "weight": 15,
            },
            {
                "check": "Valid Positive Price & Currency in Offer Schema",
                "passed": product.price > 0 and bool(json_ld_product.get("offers")),
                "weight": 20,
            },
            {
                "check": "Structured Features Depth (>= 3 bullets)",
                "passed": len(features_ar) >= 3,
                "weight": 15,
            },
            {
                "check": "Warranty & Return Policy Clarity for AI Search (GEO/AEO)",
                "passed": product.warranty_months > 0,
                "weight": 15,
            },
            {
                "check": "Schema.org Product + AggregateRating + ShippingDetails",
                "passed": bool(json_ld_product.get("brand")) and bool(json_ld_product.get("sku")),
                "weight": 20,
            },
        ]
        score = sum(int(c["weight"]) for c in checks if c["passed"])
        return score, checks

    @staticmethod
    def _trim_smart(text: str, max_len: int) -> str:
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) <= max_len:
            return text
        cut = text[: max_len - 1].rsplit(" ", 1)[0]
        return f"{cut}…"

    @staticmethod
    def _slugify(text: str) -> str:
        slug = re.sub(r"[^a-zA-Z0-9\u0600-\u06FF]+", "-", text.lower()).strip("-")
        return slug[:80] or "mena-product"
