# MENA E-Commerce AI War-Room — Architecture & Operational Playbook

> Architected by **Eng. Ibrahim Elghazaly** — AI Solutions Lead @ ELARABY Group | Founder @ Learn AI Academy ([tantajobs.com](https://tantajobs.com))

---

## 1. The MENA COD Profit Bleed Formula

Most Shopify, Salla, Zid, and WooCommerce merchants across **Egypt, Saudi Arabia, and the UAE** evaluate ad performance using **Platform Reported ROAS** (Meta Ads Manager / TikTok Ads / Snapchat Ads). In a Cash-on-Delivery (COD) market where **20%–38% of dispatched orders Return-to-Origin (RTO)**, Platform ROAS is dangerously misleading:

1. **You pay 100% of Meta/TikTok CPA on placed orders** — never refunded when a buyer refuses the courier.
2. **You pay outbound shipping + packaging on 100% of orders** — plus return shipping on $r\%$ of orders.
3. **Retail prices are VAT-inclusive by law** (`14%` Egypt, `15%` ZATCA KSA, `5%` FTA UAE). Your true delivered net revenue is $\frac{P}{1 + v}$, not $P$.

### Core Unit Economics Equations (`margin_pricing_engine.py`)

For a placed COD order with VAT-inclusive selling price $P$, VAT rate $v$, expected return rate $r \in [0, 1)$, delivery rate $d = 1 - r$, landed COGS $C$, damage/restock drag $\delta$ (default 5%), packaging $K$, forward shipping $S_f$, return shipping $S_r$, fixed COD fee $F_{\text{cod}}$, percentage COD fee $f_{\text{cod}}$, and ad acquisition cost $\text{CPA}$:

- **Expected Net Revenue (ex-VAT):**
  $$R_{\text{exp}} = d \cdot \frac{P}{1 + v}$$
- **Expected VAT Payable:**
  $$V_{\text{exp}} = d \cdot \left(P - \frac{P}{1 + v}\right)$$
- **Expected COGS (including RTO restock/damage):**
  $$C_{\text{exp}} = d \cdot C + r \cdot C \cdot \delta$$
- **Contribution Margin Before Ads (CM2 per placed order):**
  $$\text{CM2} = R_{\text{exp}} - C_{\text{exp}} - K - (S_f + r \cdot S_r) - d \cdot (F_{\text{cod}} + P \cdot f_{\text{cod}})$$
- **Net Profit After Ads (CM3 per placed order):**
  $$\text{CM3} = \text{CM2} - \text{CPA}$$
- **True Break-Even Platform ROAS (BEROAS):**
  $$\text{BEROAS} = \frac{P}{\text{CM2}} \quad (\text{for } \text{CM2} > 0)$$
- **Margin-Safe Maximum Discount Ceiling ($d_{\max}$):**
  Solved via 28-step binary search so that applying $d_{\max}$ preserves $\frac{\text{CM3}(d_{\max})}{R_{\text{exp}}(d_{\max})} \ge \text{Floor}\%$. The `CartRecoveryAgent` strictly enforces this guardrail so automated WhatsApp coupons **never** push an order below the merchant's profit floor.

---

## 2. COD Risk Tier Action Matrix (`cod_fraud_scorer.py`)

| Risk Score | Risk Tier | Automated Action | Operational Playbook |
|---|---|---|---|
| **0 – 29** | `LOW` | `AUTO_CONFIRM` | Push straight to Aramex / Bosta / SMSA / J&T. Zero checkout friction. |
| **30 – 59** | `MEDIUM` | `WHATSAPP_OTP_VERIFY` | Hold courier pickup; send dialect-matched Arabic WhatsApp OTP + address/pin check. Auto-release once buyer replies `1` or OTP. |
| **60 – 79** | `HIGH` | `PREPAID_REQUIRED` | Send secure Mada / Apple Pay / InstaPay / Card link with COD-fee waiver or margin-safe perk (or request 2× shipping deposit). |
| **80 – 100** | `CRITICAL` | `MANUAL_REVIEW` | Quarantine order immediately (burner/blacklisted phone, velocity attack, repeat RTO offender). Notify Fraud Ops webhook. |

### Regional Address Intelligence Built In
- **Egypt (`EG`)**: Normalizes Arabic-Indic digits (`٠-٩`), validates Vodafone (`010`), e& (`011`), Orange (`012`), WE (`015`), and differentiates Cairo/Giza/Alexandria metros from Delta/Canal vs Upper Egypt/Frontier corridors.
- **Saudi Arabia (`SA`)**: Validates `05x` Saudi mobile numbers, recognizes **SPL Saudi National Short Addresses** (e.g. `RRRD2929`) for a trust bonus, and differentiates Riyadh/Jeddah/Eastern Province from remote border corridors.
- **UAE (`AE`)**: Validates `05x` Etisalat/du/Virgin numbers, recognizes **Dubai 10-digit Makani** geo-codes, and differentiates Dubai/Abu Dhabi from Sharjah/Northern Emirates.

---

## 3. Storefront Webhook Field Mapping (n8n Adapter)

The included workflow [`n8n_workflows/mena_cod_whatsapp_recovery.json`](../n8n_workflows/mena_cod_whatsapp_recovery.json) automatically normalizes webhooks from all four dominant MENA platforms inside the `Validate Order Payload` node:

| War-Room Field | Shopify | Salla (سلة) | Zid (زد) | WooCommerce |
|---|---|---|---|---|
| `order_id` | `id` / `order_number` | `reference_id` | `id` / `code` | `id` |
| `phone` | `shipping_address.phone` | `customer.mobile` | `customer.mobile` | `billing.phone` |
| `country` | `shipping_address.country_code` | `shipping.country_code` (`SA`) | `currency` (`SAR`) | `shipping.country` |
| `city_or_governorate` | `shipping_address.city` | `shipping.city` | `shipping.city` | `shipping.city` |
| `order_total` | `total_price` | `amounts.total.amount` | `order_total` | `total` |

---

## 4. Security & Deployment Checklist

1. **Zero Hardcoded Secrets**: In production, set `WARROOM_API_KEY` in `.env` and store the matching key inside n8n's encrypted `httpHeaderAuth` credential (`X-API-Key`).
2. **Meta WhatsApp Cloud API**: Create an n8n `httpBearerAuth` credential holding your System User permanent access token, and set n8n Variable `WHATSAPP_PHONE_NUMBER_ID`.
3. **Error Resilience**: All outbound HTTP nodes in the n8n workflow use 3× retries with 5-second backoff (`retryOnFail: true`) and route `output(1)` to a structured 5xx JSON responder so storefront webhooks never silently time out.
