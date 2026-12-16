# Datasheet: PriceMind E-Commerce & Market Datasets

Following Gebru et al. (*Datasheets for Datasets*, 2021):

## 1. Motivation
- **Purpose:** Ground the PriceMind Gymnasium market simulator, quantile demand forecasters, contextual bandits, and offline RL pricing policies in realistic e-commerce seasonality, freight/delivery delays, and clickstream funnel conversion behavior.

## 2. Composition & Sources
| Dataset | Source / License | Primary Usage | CI / Offline Fallback |
| :--- | :--- | :--- | :--- |
| Olist Brazilian E-Commerce | Kaggle / Olist (`CC BY-NC-SA 4.0`) | Category price distributions, freight ratio, delivery delay impact | `generate_synthetic_olist()` |
| M5 Forecasting (Walmart) | Kaggle / M5 Open Data | Hierarchical unit demand, event spikes, price-unit dynamics | `generate_synthetic_m5()` |
| Instacart Market Basket | Kaggle / Instacart Open Release | Repeat purchase frequency and retention/LTV modeling | Synthetic basket fixture (Phase 6) |
| Retailrocket Clickstream | Kaggle / Zenodo Open Release | View -> add-to-cart -> purchase funnel & cart abandonment | `generate_synthetic_retailrocket()` |

## 3. Preprocessing & Ethical Guardrails
- `platform_core.data_contracts.pricemind.PROHIBITED_PRICING_ATTRIBUTES` enforces rejection of protected or proxy columns (`gender`, `race`, `religion`, `caste`, `pincode`, `postal_code`, `zip_code`, `age`, `disability`) before feature generation or training.
- `PricingContextEvent` enforces `current_price <= mrp_cap` and `base_cost <= mrp_cap`.

## 4. Known Limitations
- Olist/M5/Retailrocket reflect historical US/Brazil retail regimes and do not natively encode Indian festival calendars (e.g. Diwali) or Indian MRP regulations; the PriceMind simulator explicitly layers those dynamics and documents divergence in Phase 6.
- Synthetic CI fixtures preserve schema and directional price elasticity (`sales ~ price^-1.3`) for smoke tests only and must never be reported as real market performance.
