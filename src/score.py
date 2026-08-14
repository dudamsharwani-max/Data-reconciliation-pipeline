"""
score.py

Week 3: score the reconciliation pipeline against hidden ground truth.

Uses two row-level truth files that generate_data.py writes but
reconcile.py never reads: crm_row_truth.csv and tracker_row_truth.csv
map each raw CRM/tracker row to the real customer it was generated
from. This lets us score the fuzzy-match layer specifically, not just
the (much easier) exact-email cases -- the exact-email path is
expected to be ~100% correct by construction, so the real test of the
matching logic is what happens on the rows that had to fall back to
fuzzy name matching.

Run after reconcile.py:
    python3 src/score.py
    python3 src/score.py --data-dir data_stress/seed_7
"""

import argparse
from pathlib import Path

import pandas as pd

parser_ = argparse.ArgumentParser()
parser_.add_argument("--data-dir", type=str, default=None, help="defaults to <repo>/data")
args_, _ = parser_.parse_known_args()

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(args_.data_dir) if args_.data_dir else ROOT / "data"

# Re-run the matching steps' outputs are not persisted with method/score
# per row in the final tables, so we recompute the match log the same way
# reconcile.py does, by re-importing its logic would be heavier than needed --
# instead we re-derive crm_c / trk directly here, matching reconcile.py's
# normalization, and join against the hidden truth.

import importlib.util

spec = importlib.util.spec_from_file_location("reconcile", ROOT / "src" / "reconcile.py")
reconcile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reconcile)  # running reconcile.py also regenerates data/reconciled/*.csv

crm_c = reconcile.crm_c.reset_index(drop=True)
trk = reconcile.trk.reset_index(drop=True).rename(columns={"matched_id": "matched_erp_id"})

crm_truth = pd.read_csv(DATA / "crm_row_truth.csv").set_index("row_index")
trk_truth = pd.read_csv(DATA / "tracker_row_truth.csv").set_index("row_index")


def score(df, truth, label):
    """
    Scored only against rows whose TRUE customer actually exists in ERP.
    Rows whose true customer was never entered in ERP at all have no
    well-defined "correct erp_cust_id" to check against -- our pipeline
    correctly invents a CRM-only canonical id for them, but there's no
    ERP ground truth to score that invention against, so those rows are
    reported separately as excluded rather than silently scored as wrong.
    """
    df = df.copy()
    df["true_erp_cust_id"] = df.index.map(lambda i: truth.loc[i, "true_erp_cust_id"] if i in truth.index else None)
    df["true_erp_cust_id"] = df["true_erp_cust_id"].fillna("")

    results = {}
    for method_filter, name in [(None, "overall"), ("exact_email", "exact_email only"), ("fuzzy_name", "fuzzy_name only")]:
        subset = df if method_filter is None else df[df["method"] == method_filter]
        if len(subset) == 0:
            continue

        in_erp = subset[subset["true_erp_cust_id"] != ""]       # scorable rows
        excluded = subset[subset["true_erp_cust_id"] == ""]      # true customer never in ERP -- not scorable

        linked = in_erp[in_erp["decision"].isin(["auto", "review"])]
        correct_links = linked[linked["matched_erp_id"] == linked["true_erp_cust_id"]]

        precision = len(correct_links) / len(linked) if len(linked) else float("nan")
        recall = len(correct_links) / len(in_erp) if len(in_erp) else float("nan")

        results[name] = {
            "n_rows": len(subset), "n_scorable": len(in_erp), "n_excluded_no_erp_truth": len(excluded),
            "n_linked": len(linked),
            "precision": round(precision, 4) if precision == precision else None,
            "recall": round(recall, 4) if recall == recall else None,
        }

    print(f"\n=== {label} ===")
    for name, r in results.items():
        print(f"  {name:20s} rows={r['n_rows']:4d}  scorable={r['n_scorable']:4d}  "
              f"excluded(no ERP truth)={r['n_excluded_no_erp_truth']:3d}  linked={r['n_linked']:4d}  "
              f"precision={r['precision']}  recall={r['recall']}")
    return results


crm_results = score(crm_c, crm_truth, "CRM contact matching")
trk_results = score(trk, trk_truth, "Tracker row matching")

# Auto-resolution rate: the headline number for the project brief
total_rows = len(crm_c) + len(trk)
auto_rows = (crm_c["decision"] == "auto").sum() + (trk["decision"] == "auto").sum()
review_rows = (crm_c["decision"] == "review").sum() + (trk["decision"] == "review").sum()
nomatch_rows = (crm_c["decision"] == "no_match").sum() + (trk["decision"] == "no_match").sum()

print("\n=== Headline auto-resolution rate ===")
print(f"Auto-resolved without human review: {auto_rows}/{total_rows} = {auto_rows/total_rows:.1%}")
print(f"Flagged for human review: {review_rows}/{total_rows} = {review_rows/total_rows:.1%}")
print(f"No match found: {nomatch_rows}/{total_rows} = {nomatch_rows/total_rows:.1%}")

summary = pd.DataFrame(
    [{"source": "CRM", **v, "match_method": k} for k, v in crm_results.items()]
    + [{"source": "Tracker", **v, "match_method": k} for k, v in trk_results.items()]
)
summary.to_csv(DATA / "reconciled" / "scoring_summary.csv", index=False)
print(f"\nWrote {DATA / 'reconciled' / 'scoring_summary.csv'}")
