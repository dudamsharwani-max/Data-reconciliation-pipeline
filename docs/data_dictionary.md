# Data Dictionary

## Source schemas
See `docs/schema.md` for the full field-level breakdown of `erp_customers`, `erp_orders`, `crm_contacts`, `crm_deals`, and `manual_tracker`, including the status vocabulary mapping table.

## Reconciled outputs (`data/reconciled/`)

### `customers_final.csv` — one row per canonical customer
| Field | Description |
|---|---|
| `canonical_id` | The stable id used everywhere downstream. Equals the ERP `erp_cust_id` when the customer exists in ERP; otherwise a synthetic `CRMONLY-<crm_id>` id for customers who exist only in CRM/tracker. |
| `name`, `email`, `phone`, `address` | Contact fields, populated using source precedence ERP > CRM > tracker (see `docs/week2_decisions.md`, decision 2). |
| `primary_source` | Which source's fields were used (`ERP`, `CRM`, or `tracker`). |
| `has_erp`, `has_crm`, `has_tracker` | Booleans — which sources this customer appears in. |
| `confidence` | The weakest match score across all sources used to assemble this record (0–100). 100 means every link was an exact-email match. |
| `suspected_duplicate_contact` | True if 2+ CRM rows resolved to this same canonical id (likely double-entered by different sales reps). |

### `customers_exceptions.csv` — rows that couldn't be auto-resolved
Contains every CRM/tracker row with `decision` in `{review, no_match}`, tagged with `exception_type`: `crm_review_needed`, `tracker_review_needed`, `crm_no_match`, `tracker_no_match`. Includes the raw match `score` so a reviewer can see how close it was.

### `orders_final.csv` — canonical order table (ERP-anchored)
| Field | Description |
|---|---|
| `order_id` | ERP order id (the anchor order set — see week2_decisions.md, decision 5, for why ERP orders are the anchor). |
| `canonical_id` | Links to `customers_final.canonical_id`. |
| `order_date`, `amount`, `sku` | From ERP. |
| `canonical_status` | Normalized to one vocabulary (`NEW`, `PROCESSING`, `SHIPPED`, `INVOICED`, `PAID`, `CANCELLED`) using the mapping table in `docs/schema.md`. |
| `source` | Always `ERP` in this table — CRM/tracker orders are cross-referenced into it, not merged in, since they carry no independent order id. |

### `orders_exceptions.csv` — orders that couldn't be cleanly reconciled
`exception_type` values: `crm_deal_not_in_erp` (a CRM deal with no matching ERP order — either genuinely missing from ERP, or its customer failed to resolve upstream), `tracker_order_not_in_erp` (same, for tracker rows), `tracker_status_not_mappable` (the tracker's status text was blank/`n/a`, which can't be distinguished between `NEW` and `PROCESSING` — see week2_decisions.md, decision 4).

### `scoring_summary.csv` — Week 3 accuracy scoring
Precision/recall of the matching logic, broken out by source (CRM/Tracker) and method (`exact_email`, `fuzzy_name`, `overall`), scored only against rows whose true customer actually exists in ERP (see `docs/week3_results.md` for why, and the full numbers).

## Known limitations (stated explicitly, not discovered by a user)

1. **Order matching assumes exact `(customer, date, amount)`.** Real-world systems would need a tolerance window (rounding, timezone drift). Not needed for this synthetic dataset since CRM/tracker order fields are exact copies of the source order, but flagged as a production gap.
2. **Fuzzy-match precision on CRM duplicates is scored on a small sample (n=14 scorable rows).** The 100% figure there is encouraging but not statistically strong — the tracker's fuzzy sample (n=137, 98.5% precision) is the more reliable read on how the matching logic performs generally.
3. **CRM-only and tracker-only customers (no ERP presence) can't be scored against ERP ground truth by definition** — there's no "correct ERP id" for a customer who was never in ERP. These are excluded from precision/recall rather than silently counted as failures (see `docs/week3_results.md`).
4. **The blocking strategy for fuzzy matching is "compare against every candidate name," not a proper blocking key** (e.g. by zip code or phone prefix). Fine at 600 customers; would need blocking to scale to a real dataset of hundreds of thousands of records without a runtime blowup.
