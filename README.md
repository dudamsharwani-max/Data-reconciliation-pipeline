# Single Source of Truth — Multi-System Data Reconciliation Pipeline

Three systems (an ERP export, a CRM export, and a manual ops spreadsheet) describe the same ~600 customers and ~1,500 orders — but they were never designed to agree with each other. This project reconciles them into one trusted, canonical dataset, with a scored, documented, human-reviewable pipeline rather than a black box.

## Results at a glance

- 595 canonical customers reconciled from 3 disagreeing sources
- 98.8% of records auto-resolved without human review; only 0.3% flagged, 0.9% no-match
- Fuzzy-name matching (the hard cases, no shared ID) scored 98.5–100% precision/recall against hidden ground truth
- 1,424 orders reconciled with a normalized status across 3 different vocabularies; 488 orders/deals flagged as exceptions rather than guessed

## Quick start

```bash
pip install faker rapidfuzz pandas
python3 src/generate_data.py     # generates the messy synthetic sources + hidden ground truth
python3 src/reconcile.py         # runs the reconciliation pipeline
python3 src/score.py             # scores matching accuracy against ground truth
python3 src/build_dashboard.py   # builds dashboard/index.html
```

Then open `dashboard/index.html` in a browser.

## Project structure

```
src/
  generate_data.py      Week 1 — synthetic messy data + hidden ground truth
  reconcile.py           Week 2 — exact + fuzzy matching, conflict resolution, exceptions
  score.py                Week 3 — precision/recall scoring against ground truth
  build_dashboard.py     Week 3 — self-contained HTML dashboard
data/                     generated inputs + data/reconciled/ outputs
docs/
  schema.md               source schemas + status vocabulary mapping
  week1_profiling.md      data profiling summary
  week2_decisions.md      the hard decisions and reasoning (thresholds, precedence, limitations)
  data_dictionary.md      full field reference for every reconciled table
  week3_results.md        scored results, dashboard contents, final status
  resume_writeup.md       resume bullet + case study paragraph
dashboard/index.html      the trust dashboard
```

## Why this project

Built to demonstrate the pattern that shows up across data analyst / BI / data engineering postings: consolidating fragmented multi-system data (ERP/CRM/manual) into a single trustworthy source, with the judgment calls (thresholds, precedence, what to flag vs. auto-resolve) made explicit and documented rather than hidden in code. See `docs/week2_decisions.md` for the full reasoning log.

## Week 4 additions

- `src/stress_test.py` — reruns the pipeline against 5 fresh seeds to check the Week 3 numbers generalize (they do: 97–98% auto-resolution, 98.5–100% fuzzy precision across the board). See `docs/week4_polish.md`.
- `review_tool/index.html` — self-contained exceptions review UI (Confirm/Reject/Unsure, exports decisions as CSV).
- `docs/demo_script.md` — a ~2.5 minute recorded-walkthrough script for a portfolio demo video.

## Publishing to your own GitHub

This repo is already `git init`'d with an initial commit. To push it:

```bash
git remote add origin https://github.com/<your-username>/data-reconciliation-pipeline.git
git branch -M main
git push -u origin main
```
