# Week 3 Deliverable: Scored Results, Dashboard, Final Documentation

## Scoring the matching logic against hidden ground truth

`generate_data.py` writes two row-level truth files (`crm_row_truth.csv`, `tracker_row_truth.csv`) that `reconcile.py` never reads — they map every raw CRM/tracker row back to the real customer it was generated from. `score.py` uses them to check the pipeline's work.

Exact-email matches are, as expected, ~100% correct by construction (email wasn't perturbed for primary entries) — that path isn't a meaningful test of the matching *logic*. The real test is the fuzzy-name fallback, scored only against rows whose true customer actually exists in ERP (rows for CRM-only/tracker-only customers have no ERP ground truth to check against — see the note below).

| Source | Method | Scorable rows | Precision | Recall |
|---|---|---|---|---|
| CRM contacts | fuzzy_name | 14 | 100.0% | 100.0% |
| Tracker rows | fuzzy_name | 137 | 98.5% | 98.5% |
| CRM contacts | exact_email | 556 | 100.0% | 100.0% |
| Tracker rows | exact_email | 1,129 | 100.0% | 100.0% |

**Headline auto-resolution rate:** 98.8% of all CRM + tracker rows (1,874 / 1,897) were auto-resolved without any human review; 0.3% were flagged for review; 0.9% found no match at all.

**A scoring bug worth documenting, not just the result.** The first version of this scoring script reported CRM fuzzy precision at 73.7% — which looked bad, but was actually a measurement error: it penalized correctly-resolved CRM-only customers (who have no ERP id to match against) as if they were wrong. Restricting the denominator to rows whose true customer actually exists in ERP fixed it to the 100%/98.5% figures above. This is worth keeping in the write-up — catching your own scoring logic being wrong is exactly the kind of judgment call these roles are testing for, and it would be dishonest to only show the clean final numbers without the process that got there.

## Dashboard

`dashboard/index.html` — single self-contained file (Chart.js via CDN, no server, no Power BI/Tableau license needed), built by `src/build_dashboard.py`. Open it directly in a browser.

Contents: KPI cards (595 canonical customers, 1,424 reconciled orders, $1.79M total order value, $530K paid revenue), a data-trust banner stating exactly how many records were flagged rather than silently resolved, a match-decision breakdown chart (auto/review/no-match by source), the fuzzy-match precision/recall chart above, an order-exceptions breakdown, and the canonical order status distribution after normalizing three different status vocabularies into one.

## Final documentation

`docs/data_dictionary.md` documents every reconciled table field, the transformation/precedence rules, and a stated "known limitations" section (order-matching tolerance, small fuzzy sample size, unscorable CRM/tracker-only customers, no blocking key for fuzzy matching at scale) — written proactively rather than left for someone else to discover.

## Project status: complete

All three weeks from the original plan are done: messy synthetic data generation and profiling (Week 1), the reconciliation pipeline with documented hard decisions (Week 2), and scored validation plus a dashboard and full documentation (Week 3). See `docs/resume_writeup.md` for the resume bullet and case-study paragraph using these actual numbers.
