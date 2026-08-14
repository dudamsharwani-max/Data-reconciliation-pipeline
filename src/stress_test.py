"""
stress_test.py

Week 4: does this pipeline actually generalize, or is it quietly tuned
to seed=42? Runs the full generate -> reconcile -> score pipeline
against 5 fresh random seeds in isolated directories (data_stress/),
never touching the canonical data/ used for the rest of the project,
and reports how much the headline metrics move across seeds.

Run:
    python3 src/stress_test.py
"""

import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SEEDS = [7, 123, 999, 2024, 31415]
STRESS_DIR = ROOT / "data_stress"


def run(cmd):
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout[-2000:])
        print(result.stderr[-2000:])
        raise RuntimeError(f"Command failed: {' '.join(cmd)}")
    return result.stdout


rows = []
for seed in SEEDS:
    data_dir = STRESS_DIR / f"seed_{seed}"
    print(f"--- seed {seed} ---")
    run([sys.executable, "src/generate_data.py", "--seed", str(seed), "--out-dir", str(data_dir)])
    run([sys.executable, "src/reconcile.py", "--data-dir", str(data_dir)])
    run([sys.executable, "src/score.py", "--data-dir", str(data_dir)])

    summary = pd.read_csv(data_dir / "reconciled" / "scoring_summary.csv")
    customers_final = pd.read_csv(data_dir / "reconciled" / "customers_final.csv")
    customers_exc = pd.read_csv(data_dir / "reconciled" / "customers_exceptions.csv")

    overall_crm = summary[(summary.source == "CRM") & (summary.match_method == "overall")].iloc[0]
    overall_trk = summary[(summary.source == "Tracker") & (summary.match_method == "overall")].iloc[0]
    fuzzy_crm = summary[(summary.source == "CRM") & (summary.match_method == "fuzzy_name only")]
    fuzzy_trk = summary[(summary.source == "Tracker") & (summary.match_method == "fuzzy_name only")]

    total_rows = overall_crm["n_rows"] + overall_trk["n_rows"]
    total_linked = overall_crm["n_linked"] + overall_trk["n_linked"]
    review_rows = len(customers_exc[customers_exc.exception_type.str.contains("review", na=False)])
    nomatch_rows = len(customers_exc[customers_exc.exception_type.str.contains("no_match", na=False)])
    auto_rows = total_linked - review_rows

    rows.append({
        "seed": seed,
        "canonical_customers": len(customers_final),
        "auto_resolution_rate": round(auto_rows / total_rows, 4),
        "review_rate": round(review_rows / total_rows, 4),
        "no_match_rate": round(nomatch_rows / total_rows, 4),
        "crm_fuzzy_precision": fuzzy_crm["precision"].iloc[0] if len(fuzzy_crm) else None,
        "crm_fuzzy_n": fuzzy_crm["n_scorable"].iloc[0] if len(fuzzy_crm) else 0,
        "tracker_fuzzy_precision": fuzzy_trk["precision"].iloc[0] if len(fuzzy_trk) else None,
        "tracker_fuzzy_n": fuzzy_trk["n_scorable"].iloc[0] if len(fuzzy_trk) else 0,
    })
    print(f"  auto-resolution: {rows[-1]['auto_resolution_rate']:.1%}  "
          f"tracker fuzzy precision: {rows[-1]['tracker_fuzzy_precision']}")

results = pd.DataFrame(rows)
results.to_csv(STRESS_DIR / "stress_test_results.csv", index=False)

print("\n=== Stress test summary across 5 seeds ===")
print(results.to_string(index=False))
print(f"\nAuto-resolution rate:  mean={results.auto_resolution_rate.mean():.1%}  "
      f"min={results.auto_resolution_rate.min():.1%}  max={results.auto_resolution_rate.max():.1%}")
print(f"Tracker fuzzy precision: mean={results.tracker_fuzzy_precision.mean():.1%}  "
      f"min={results.tracker_fuzzy_precision.min():.1%}  max={results.tracker_fuzzy_precision.max():.1%}")
print(f"\nWrote {STRESS_DIR / 'stress_test_results.csv'}")
print("(data/ -- the canonical seed=42 project dataset -- was not touched)")
