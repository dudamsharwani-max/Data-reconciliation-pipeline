# Week 1 Deliverable: Data Profiling Summary

Generated from `src/generate_data.py` (seed=42). Canonical ground truth: 600 customers, 1,500 orders.

| Source | Rows | Key issues confirmed |
|---|---|---|
| `erp_customers.csv` | 579 | ~3.5% of canonical customers missing (never entered in ERP) |
| `erp_orders.csv` | 1,424 | orders missing for customers absent from ERP, plus ~2% independently dropped |
| `crm_contacts.csv` | 592 | 39 rows (6.6%) missing `crm_id` entirely; 19 duplicate emails from double-entered contacts; name typos and inconsistent casing throughout |
| `crm_deals.csv` | 1,242 | only exists for customers with a resolvable `crm_id`; stage vocab (`Open`/`Won`/`Invoiced`/`Closed-Paid`/`Lost`) differs from ERP's `order_status` |
| `manual_tracker.csv` | 1,305 | no customer ID at all; 141 rows missing email, 95 missing amount, 50 duplicate order rows, `Status` free-text with 15+ distinct casing/whitespace variants for 5 real states |

**Confirmed reconciliation challenges going into Week 2:**

1. No shared key across all three sources — ERP and CRM have their own ID schemes, the tracker has none. Matching on the tracker requires fuzzy name/email logic.
2. ~6.6% of CRM contacts can't be joined by ID even when the person exists in CRM — matching must fall back to email/name.
3. Status fields use three different vocabularies (`order_status` / `stage` / free-text `Status`) that must be mapped to one canonical status before any KPI is trustworthy — see the mapping table in `docs/schema.md`.
4. The tracker's `Status` column alone has 15+ raw string variants for what are really 5 states — this is a normalization step, not a matching step, and needs to happen before dedup logic runs on top of it.
5. Duplicate rows exist within CRM (double-entered contacts) and within the tracker (double-keyed orders) — dedup has to happen *within* a source, not just *across* sources.

**Week 2 starting point:** exact-match pass on ID/email where available, fuzzy-match pass (rapidfuzz) for the rest, status normalization lookup table, then conflict resolution rules for anything that matches but disagrees on field values.
