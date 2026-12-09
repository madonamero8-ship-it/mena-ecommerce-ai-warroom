# 🛡️ MENA E-Commerce AI War-Room
### Egypt 🇪🇬 · Saudi Arabia 🇸🇦 · UAE 🇦🇪 — Commerce Operations OS

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/Core_Dependencies-Zero_(Pure_Stdlib)-10B981?style=for-the-badge)](src/commerce_warroom/)
[![Markets](https://img.shields.io/badge/MENA_Markets-EG_(14%25)_%7C_SA_(15%25_ZATCA)_%7C_AE_(5%25)-F59E0B?style=for-the-badge)](#2-multi-currency-unit-economics--roas-engine)
[![n8n Ready](https://img.shields.io/badge/n8n_Workflow-Production_Ready-EA4B71?style=for-the-badge&logo=n8n&logoColor=white)](n8n_workflows/mena_cod_whatsapp_recovery.json)
[![License: MIT](https://img.shields.io/badge/License-MIT-38BDF8?style=for-the-badge)](LICENSE)

> **غرفة عمليات التجارة الإلكترونية بالذكاء الاصطناعي لمصر والسعودية والإمارات**  
> Built to eliminate the **#1 profit killers** for **Shopify, Salla (سلة), Zid (زد), and WooCommerce** merchants across Egypt & the GCC: **Cash-on-Delivery (COD) Return-to-Origin (RTO) bleed**, **broken VAT/ROAS unit economics**, **margin-destroying cart discounts**, and **weak Arabic SEO / AI-Search (GEO/AEO) visibility**.

Architected & open-sourced by **Eng. Ibrahim Elghazaly**  
*AI Solutions Lead @ ELARABY Group | Founder @ Learn AI Academy*  
🌐 **Academy:** [https://tantajobs.com](https://tantajobs.com) · 💬 **WhatsApp:** [+20 109 803 0332](https://wa.me/201098030332)

---

## 🎯 Why This War-Room Exists (لماذا بنينا هذا النظام؟)

Across Egypt, Saudi Arabia, and the UAE, merchants routinely celebrate a **"5.0x ROAS"** inside Meta or TikTok Ads Manager — while actually **losing money every month**. Why?

- **22%–38% COD Return-to-Origin (RTO)** rates quietly double shipping expenses and burn 100% of ad CPA on refused deliveries.
- **VAT-Inclusive Pricing** (`14%` Egypt, `15%` ZATCA KSA, `5%` UAE) shrinks true net revenue per order before COGS is even deducted.
- **Blind 15%–20% Abandoned-Cart Coupons** destroy contribution margin on SKUs that only had 6% profit headroom.
- **Generic Arabic Product Pages** fail to get cited by Google Shopping, ChatGPT Search, Perplexity, and Gemini AI Overviews.

**MENA E-Commerce AI War-Room** solves all four problems in one zero-dependency, Docker-ready Python + n8n + Interactive Executive Web OS.

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    subgraph Storefronts["MENA Storefronts"]
        S1["Shopify"]
        S2["Salla (سلة)"]
        S3["Zid (زد)"]
        S4["WooCommerce"]
    end

    subgraph N8N["n8n Automation Layer (Error-Resilient)"]
        WH["Webhook Trigger + Schema Validator"]
        SW["COD Risk Action Router"]
        WA["Meta WhatsApp Cloud API"]
        OPS["Fraud Ops Alert Channel"]
    end

    subgraph WarRoom["MENA E-Commerce AI War-Room (Python Core OS)"]
        API["Threaded REST API Server (:8080)"]
        E1["COD Fraud & RTO Scorer (0-100)"]
        E2["Multi-Currency VAT & ROAS Engine (EGP/SAR/AED)"]
        E3["Margin-Safe WhatsApp Cart Recovery Agent"]
        E4["Arabic Catalog SEO & GEO/AEO JSON-LD Engine"]
        UI["Interactive RTL/EN Executive Dashboard (web/index.html)"]
    end

    S1 & S2 & S3 & S4 --> WH
    WH --> API
    API --> E1 & E2 & E3 & E4
    E2 -. "Max Safe Discount Ceiling" .-> E3
    API --> SW
    SW -- "AUTO_CONFIRM (0-29)" --> S1
    SW -- "WHATSAPP_OTP / PREPAID (30-79)" --> WA
    SW -- "MANUAL_REVIEW (80-100)" --> OPS
    UI <--> API
```

---

## 💰 Real MENA E-Commerce ROI Case Study Math

Consider a typical **Egypt Shopify / WooCommerce merchant** doing **1,500 COD orders/month** on a hero appliance/consumer SKU (`1,490 EGP` VAT-inclusive, `560 EGP` COGS, `210 EGP` Meta/TikTok CPA, `65 EGP` shipping, `55 EGP` return shipping, `15 EGP + 1.5%` COD fee, `18 EGP` packaging, **28% baseline COD return rate**):

| Metric | Baseline (No AI Defense · 28% RTO) | With AI War-Room (-40% RTO → 16.8%) | Monthly Impact |
|---|---:|---:|---:|
| **VAT-Inclusive Price** | 1,490 EGP | 1,490 EGP | Same retail price |
| **Egypt 14% VAT / Delivered** | 182.98 EGP | 182.98 EGP | Full tax compliance |
| **Delivered Orders / Month** | 1,080 orders | 1,248 orders | **+168 saved deliveries** |
| **Net Profit / Placed Order** | **+194.72 EGP** | **+283.50 EGP** | **+88.78 EGP / order** |
| **True Break-Even ROAS** | 3.68x | 3.02x | **-0.66x easier to scale ads** |
| **Monthly Net Profit** | **292,080 EGP** | **425,250 EGP** | **🚀 +133,170 EGP / mo (+45.6%)** |

*(The exact same math scales seamlessly to Saudi **SAR 15% ZATCA** and UAE **AED 5% FTA** inside the live calculator!)*

---

## 🚀 Core Engines & Capabilities

### 1. COD Return & Fake-Order Risk Engine (`src/commerce_warroom/cod_fraud_scorer.py`)
- Scores every order **0–100** using authentic MENA signals:
  - **Telecom & Burner Detection**: Validates `+20` (`010/011/012/015`), `+966` (`05x`), `+971` (`05x`), converts Arabic-Indic digits (`٠-٩`), and catches synthetic/repeated/sequential numbers.
  - **Arabic/English Address Quality**: Detects missing street/building/landmark details, gibberish/test text, AND rewards valid **Saudi SPL Short Addresses** (`RRRD2929`) and **Dubai 10-digit Makani** codes.
  - **Governorate & City RTO Corridors**: Built-in historical return-risk zones across Egypt, KSA, and UAE.
  - **Customer Repeat-Cancel Velocity & Midnight Impulse Window**: Flags 01:00–05:00 local impulse bursts, 24h duplicate attacks, repeat RTO offenders, and applies trust discounts for proven repeat buyers.
- Outputs deterministic **Arabic + English explanations**, OTP token, estimated RTO loss saved, and action: `AUTO_CONFIRM`, `WHATSAPP_OTP_VERIFY`, `PREPAID_REQUIRED`, or `MANUAL_REVIEW`.

### 2. Multi-Currency Unit Economics & ROAS Optimizer (`src/commerce_warroom/margin_pricing_engine.py`)
- Full **EGP (14% VAT)**, **SAR (15% ZATCA VAT)**, and **AED (5% FTA VAT)** accounting.
- Models expected delivered revenue ex-VAT, outbound + return shipping drag, RTO inventory damage, COD vs prepaid fees, **Reported Platform ROAS vs Realized Delivered ROAS**, **Break-Even ROAS**, and **Max Affordable CPA**.
- Solves closed-form **target-margin repricing**, simulates **2-unit & 3-unit bundle profit uplift**, and computes the **exact binary-searched `max_safe_discount_pct`** profit floor.

### 3. Margin-Safe Bilingual Cart Recovery & COD Studio (`src/commerce_warroom/cart_recovery_agent.py`)
- Generates 3-step WhatsApp sequences (`+15m` reminder, `+4h` objection handler, `+24h` incentive) AND COD verification/prepaid conversion flows (`0m` OTP, `+2h` prepaid switch, `+12h` hold warning).
- Native localization for **Egyptian Arabic (مصري)**, **Saudi/UAE Gulf Arabic (خليجي)**, and **MENA English**.
- **Mathematical Margin Guardrail**: Automatically clamps requested recovery discounts to `max_safe_discount_pct` — or replaces discounts with **zero-margin-erosion VIP perks** (priority dispatch / COD fee waiver) when margin headroom is `< 3%`!

### 4. Arabic Catalog SEO & AI-Search GEO/AEO Optimizer (`src/commerce_warroom/catalog_seo_optimizer.py`)
- Produces Arabic & English SEO titles, meta descriptions, high-intent MENA keywords, AI-citation executive summaries, bilingual GEO FAQ blocks, and drop-in **Schema.org `Product` + `FAQPage` JSON-LD** with a 0–100 readiness audit.

### 5. Interactive Dark Fintech RTL/EN Executive Dashboard (`web/index.html`)
- Switch instantly between **Egypt (EGP 14%)**, **Saudi Arabia (SAR 15% ZATCA)**, and **UAE (AED 5%)** + **Arabic RTL / English LTR**.
- Works **both** live via `server.py` (`LIVE PYTHON API ENGINE`) **and** standalone by simply opening `web/index.html` directly in any browser (`STANDALONE BROWSER ENGINE`)!

### 6. Production n8n Workflow (`n8n_workflows/mena_cod_whatsapp_recovery.json`)
- Ready-to-import workflow normalizing Shopify/Salla/Zid/WooCommerce webhooks → `/api/score-cod` → automated routing to WhatsApp Cloud API or Fraud Ops.
- **Zero hardcoded secrets** (uses n8n credentials + `$vars`), 3× retry with 5s backoff on all HTTP calls, schema validation returning `400`, and complete `onError: continueErrorOutput` 5xx error branches.

---

## ⚡ Quickstart (Zero External Dependencies!)

### Option A — Run Locally with Python 3.10+ (10 seconds)
```bash
git clone https://github.com/madonamero8-ship-it/mena-ecommerce-ai-warroom.git
cd mena-ecommerce-ai-warroom

# Launch the REST API + Live Interactive Executive Dashboard
PYTHONPATH=src python3 -m commerce_warroom.server
```
Open **`http://localhost:8080/`** in your browser!

*(Or open `web/index.html` directly in Chrome/Safari/Edge for instant zero-server standalone mode.)*

### Option B — Run with Docker / Docker Compose
```bash
cp .env.example .env

# Run War-Room API + Dashboard
docker compose up -d --build

# Optional: Run War-Room + n8n automation stack together
docker compose --profile automation up -d --build
```

---

## 🔌 REST API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Interactive Executive War-Room Web Dashboard (RTL/EN) |
| `GET` | `/api/health` | Service liveness, version, supported markets & auth status |
| `GET` | `/api/dashboard-summary?country=EG\|SA\|AE` | Live portfolio COD defense & benchmark economics KPIs |
| `POST` | `/api/score-cod` | Score order 0–100 + bilingual red flags + WhatsApp OTP script |
| `POST` | `/api/unit-economics` | Multi-currency VAT, ROAS, break-even CPA, reprice & bundle optimizer |
| `POST` | `/api/cart-recovery` | Margin-safe 3-step WhatsApp sequence (Egyptian / Gulf / EN) |
| `POST` | `/api/catalog-seo` | Arabic/English SEO copy, GEO FAQs & Schema.org JSON-LD |

### Example `curl` — Score a High-Risk Saudi COD Order
```bash
curl -s -X POST http://localhost:8080/api/score-cod \
  -H "Content-Type: application/json" \
  -d '{
    "order_id": "SA-9910",
    "country": "SA",
    "customer_name": "فيصل الشمري",
    "phone": "0508823419",
    "address": "حي النهضة تبوك",
    "city_or_governorate": "تبوك",
    "order_total": 1450,
    "prior_delivered": 0,
    "prior_canceled_or_rto": 1,
    "order_hour_local": 3
  }' | python3 -m json.tool
```

---

## 🧪 Automated Test Suite

Run all 21 unit & live HTTP integration tests with zero extra packages:
```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

See [`docs/ARCHITECTURE_AND_PLAYBOOK.md`](docs/ARCHITECTURE_AND_PLAYBOOK.md) for full accounting formulas, platform webhook mappings (Shopify/Salla/Zid/WooCommerce), and n8n production setup instructions.

---

## 🎓 Built by Eng. Ibrahim Elghazaly & Learn AI Academy

Want to build enterprise AI Agents, n8n Commerce Automations, and real-world ROI AI systems for Egypt & GCC businesses?

- 👨‍💻 **Author:** **Eng. Ibrahim Elghazaly** — AI Solutions Lead @ ELARABY Group | Founder @ Learn AI Academy
- 🌐 **Learn AI Academy:** [https://tantajobs.com](https://tantajobs.com)
- 💬 **Direct WhatsApp Consulting & Training:** [+20 109 803 0332](https://wa.me/201098030332)

> ⭐ **If this War-Room saves your store even 10 returned COD orders, star the repo and share it with fellow MENA e-commerce founders!**
