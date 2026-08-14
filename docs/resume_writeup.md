# Resume Bullet + Case Study

## Resume bullet (one line)

Built an end-to-end data reconciliation pipeline (Python, SQL-style joins, rapidfuzz) that unified three conflicting data sources — ERP, CRM, and a manual tracker — into one trusted dataset of 595 customers and 1,424 orders, achieving 98.8% auto-resolution and 98.5–100% fuzzy-match precision/recall scored against hidden ground truth, plus a self-contained trust dashboard.

## Shorter variant (if space-constrained)

Reconciled 3 disagreeing enterprise data sources into a single source of truth using exact + fuzzy matching, achieving 98.8% auto-resolution with all uncertain matches routed to a documented human-review queue rather than guessed.

## Case study paragraph (for a portfolio site or cover letter)

Companies routinely run on ERP, CRM, and ad-hoc spreadsheet data that was never designed to agree — different IDs, inconsistent name spelling, and three different status vocabularies for the same five business states. I built a reconciliation pipeline that treats the ERP export as the authoritative anchor, links CRM and manually-tracked records to it first by exact email match and then by fuzzy name matching (rapidfuzz) for the ~7% of records with no shared identifier, and merges everything into one canonical customer and order table with full source-precedence rules. Rather than silently guessing on uncertain matches, anything below a documented confidence threshold is routed to a review queue — and I scored the fuzzy-matching layer itself against hidden ground truth (98.5–100% precision/recall) rather than just asserting it worked. The result: 595 canonical customers and 1,424 reconciled orders from 3 disagreeing sources, with a self-contained trust dashboard showing exactly what was auto-resolved, what needs a human, and why.

## Interview talking points

- Walk through the ERP-as-anchor / precedence decision and why (finance system of record vs. sales/ops-entered data).
- Explain the auto-accept (90) / review (75–89) / no-match (<75) threshold band and how it was chosen empirically from the typo patterns in the data.
- Tell the scoring-bug story from `docs/week3_results.md` — the first pass at precision measurement was wrong (73.7%) because it penalized correctly-resolved CRM-only customers who have no ERP ground truth; catching and fixing that is a better story than a clean number with no story behind it.
- Name the known limitations unprompted (order-matching tolerance, small fuzzy sample size, no blocking key for scale) — shows you know where the edges of your own work are.
