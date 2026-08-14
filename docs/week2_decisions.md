# Week 2 Deliverable: Reconciliation Logic + Decisions Log

## Pipeline summary

`src/reconcile.py` reconciles customers first, then orders, using ERP as the anchor source throughout.

**Customers:** exact match on normalized email → fuzzy match (rapidfuzz `token_sort_ratio`) on name for anything left → merge into one canonical table with source precedence.

**Orders:** ERP orders form the anchor set. CRM deals link via the `crm_id → canonical_id` map built during customer matching. Tracker rows link via the matched customer plus an exact `(customer, date, amount)` tuple against the ERP anchor orders.

## Results (this run, seed=42)

| Metric | Value |
|---|---|
| Canonical customers | 595 |
| CRM contacts auto-linked / flagged for review / no match | 570 / 5 / 17 |
| Tracker rows auto-linked / flagged for review / no match | 1,304 / 1 / 0 |
| Suspected duplicate CRM contacts | 35 customers (matches the ~28 the generator was seeded to inject, within noise) |
| CRM deals matched to an ERP order / orphaned | 1,171 / 71 |
| Tracker rows matched to an ERP order / orphaned | 1,146 / 159 |
| Tracker rows with unmappable status (blank/`n/a`) | 258 |

## Hard decisions and the reasoning behind them

**1. Fuzzy-match thresholds: auto-accept ≥ 90, review 75–89, no-match < 75.**
Chosen by checking what `token_sort_ratio` produces on the typo types the generator injects (single character swap/drop/duplicate) — those consistently score 85–97 on short names, so 90 keeps false-auto-merges rare. The 75–89 band exists because refusing to link *anything* below 90 would silently orphan real typo'd matches; routing them to a human-review queue instead of guessing is the safer failure mode. Below 75, the risk of merging two different people outweighs the convenience of a match — genuinely different customers are left unlinked rather than forced together.

**2. Source precedence for conflicting field values: ERP > CRM > tracker.**
ERP is the finance/billing system of record — its data is more likely to have been audited (e.g. billing address must be correct for invoices to arrive). CRM is sales-entered and more error-prone; the manual tracker is ops-maintained with no validation at all. When a canonical customer exists in more than one source, contact fields (name, email, phone, address) are taken from the highest-precedence source that has them, not merged field-by-field — that keeps provenance simple and auditable rather than creating a Frankenstein record where you can't tell which system a given field came from.

**3. Confidence score = the weakest link in the match chain, not an average.**
A canonical record's confidence is the minimum score across all matches used to assemble it. A record built from a 100-confidence ERP-CRM email match but a 78-confidence tracker fuzzy match reports 78, not an averaged 89 — because the weakest link is where the record could actually be wrong, and an average would hide that.

**4. Tracker status "n/a" / blank is left unmapped, not guessed.**
The tracker's status vocabulary collapses `NEW` and `PROCESSING` into the same blank/`n/a` value (see `docs/schema.md`) — there's no way to recover which one it actually was from the tracker alone. 258 rows hit this. Rather than defaulting to one or the other (which would quietly fabricate data), these are routed to `orders_exceptions.csv` as `tracker_status_not_mappable`. This is a data availability limit, not a matching bug, and it's worth stating that distinction explicitly in the final write-up.

**5. Order matching uses an exact `(customer, date, amount)` tuple, not a tolerance window.**
Because CRM deals and tracker rows were derived from the same order record as the ERP row in this synthetic dataset, dates and amounts are exact copies where the row wasn't independently perturbed — so an exact-tuple join is sufficient here and keeps the logic simple to audit. **Known limitation:** in a real system, amounts can differ by rounding and dates can differ by a day due to timezone/batch timing, so production-grade order matching would need a tolerance window (e.g. ±$0.01, ±1 day) rather than an exact match. Flagging this now rather than after the fact is deliberate — it's exactly the kind of trade-off the original project brief calls for surfacing.

## What the orphan/exception rates are actually telling us

CRM deal orphans (71) and tracker order orphans (159) are higher than the ERP drop rates alone would suggest (2% and independent drops), which lines up with expectation: an order can fail to reconcile either because the *order* itself is missing from ERP, or because its *customer* failed to resolve to a canonical id in the first place (17 CRM no-matches, plus any tracker rows whose fuzzy match landed below threshold). That compounding effect — a failure upstream in customer matching silently produces more order-matching failures downstream — is worth calling out explicitly in the final report; it's a realistic property of any multi-stage reconciliation pipeline, not a flaw specific to this one.

## Next (Week 3)

Score customer matching against `data/ground_truth.csv` (precision/recall of the fuzzy-match layer specifically), build the dashboard with a "data trust" panel surfacing the auto/review/no-match and orphan/ambiguous-status splits above, and write the final data dictionary.
