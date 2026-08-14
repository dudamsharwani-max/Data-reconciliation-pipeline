# Schema: Three Divergent Sources

All three sources describe the same underlying ~600 customers and ~1,500 orders, but were "built" by different teams at different times, so they disagree on IDs, field names, vocab, and formatting. A hidden `ground_truth.csv` maps every row back to the true canonical customer/order — used only for scoring, never for reconciliation.

## 1. ERP export (`erp_customers.csv`, `erp_orders.csv`)
Formal system of record for finance. Stable IDs, structured fields.

- `erp_customers`: `erp_cust_id` (e.g. `C-000123`), `full_name`, `email`, `phone_number`, `billing_address`, `city`, `state`, `zip_code`, `account_created`
- `erp_orders`: `erp_order_id` (e.g. `O-000456`), `erp_cust_id`, `order_date`, `total_amount`, `order_status` (`NEW`, `PROCESSING`, `SHIPPED`, `INVOICED`, `PAID`, `CANCELLED`), `sku`

## 2. CRM export (`crm_contacts.csv`, `crm_deals.csv`)
Sales team's system. Different ID scheme, different status vocabulary, messier because reps hand-enter data.

- `crm_contacts`: `crm_id` (e.g. `CRM10023`, **missing for ~8% of rows**), `first_name`, `last_name`, `email_address`, `phone`, `mailing_address`, `city`, `state`, `postal_code`, `created_at`
- `crm_deals`: `deal_id` (e.g. `D-2024-0456`), `crm_id`, `close_date`, `deal_value`, `stage` (`Open`, `Won`, `Invoiced`, `Closed-Paid`, `Lost` — **not the same vocabulary as ERP's order_status**)
- Injected issues: ~5% duplicate contacts (same person entered twice by different reps with slightly different email/phone/casing), name typos, inconsistent casing.

## 3. Manual tracker (`manual_tracker.csv`)
Ops team's spreadsheet. No customer ID at all — matching must rely on name/email fuzzy logic.

- Columns: `Name` (single combined "First Last" field), `Email`, `Phone`, `Order#`, `Date`, `Amount`, `Status` (free text: `shipped`, `Shipped`, `SHIPPED `, `n/a`, blank), `Notes`
- Injected issues: ~4% duplicate row entries (double-keyed orders), missing `Amount` on some rows, occasional blank `Email`, trailing whitespace and inconsistent capitalization throughout.

## Status vocabulary mapping (a real reconciliation problem, not just an ID problem)

| ERP `order_status` | CRM `stage`     | Tracker `Status` |
|---------------------|-----------------|-------------------|
| NEW / PROCESSING    | Open            | (blank) / n/a     |
| SHIPPED              | Won              | shipped           |
| INVOICED             | Invoiced        | invoiced          |
| PAID                  | Closed-Paid    | paid              |
| CANCELLED            | Lost            | cancelled         |

This table itself is a deliverable of the reconciliation project — you have to derive and document it, not assume it.

## Ground truth (`ground_truth.csv`, hidden from the pipeline)
`customer_uuid, erp_cust_id, crm_id, tracker_row_ids, order_uuid, erp_order_id, deal_id, tracker_order_ids` — used only in the Week 3 scoring step.
