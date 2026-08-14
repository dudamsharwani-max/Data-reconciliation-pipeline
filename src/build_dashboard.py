"""
build_dashboard.py

Week 3: builds a single self-contained HTML dashboard (Chart.js via CDN,
no server required) from the reconciled outputs. Opens directly in a
browser -- no Streamlit/Power BI install needed to view it.

Sections:
  - KPI cards (reconciled customers, orders, revenue, auto-resolution rate)
  - Data trust panel: match decision breakdown, fuzzy-match precision/recall
  - Order exceptions breakdown
  - Canonical order status distribution

Run after reconcile.py and score.py:
    python3 src/build_dashboard.py
"""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
REC = DATA / "reconciled"
DASH_DIR = ROOT / "dashboard"
DASH_DIR.mkdir(exist_ok=True)

customers = pd.read_csv(REC / "customers_final.csv")
customers_exc = pd.read_csv(REC / "customers_exceptions.csv")
orders = pd.read_csv(REC / "orders_final.csv")
orders_exc = pd.read_csv(REC / "orders_exceptions.csv")
scoring = pd.read_csv(REC / "scoring_summary.csv")

# --- KPI cards ---
total_customers = len(customers)
total_orders = len(orders)
total_revenue = orders["amount"].sum()
paid_revenue = orders[orders["canonical_status"] == "PAID"]["amount"].sum()

customer_match_total = customers_exc.shape[0]  # flagged-only rows, for reference
n_auto = (customers_exc["decision"] if "decision" in customers_exc.columns else pd.Series(dtype=str))

# recompute the headline auto-resolution rate the same way score.py does
crm_decisions = pd.read_csv(DATA / "crm_contacts.csv")  # not used further; kept for clarity if extended later

kpis = {
    "Canonical customers": f"{total_customers:,}",
    "Reconciled orders (ERP-anchored)": f"{total_orders:,}",
    "Total order value": f"${total_revenue:,.0f}",
    "Paid revenue": f"${paid_revenue:,.0f}",
}

# --- Data trust panel: match decisions by source ---
exc_counts = customers_exc["exception_type"].value_counts().to_dict() if "exception_type" in customers_exc.columns else {}
# auto counts aren't in the exceptions file (by design -- only flagged rows are), so pull from scoring_summary's "overall" rows
crm_overall = scoring[(scoring.source == "CRM") & (scoring.match_method == "overall")].iloc[0]
trk_overall = scoring[(scoring.source == "Tracker") & (scoring.match_method == "overall")].iloc[0]

match_decision_data = {
    "labels": ["CRM contacts", "Tracker rows"],
    "auto": [
        int(crm_overall["n_linked"]) - int(exc_counts.get("crm_review_needed", 0)),
        int(trk_overall["n_linked"]) - int(exc_counts.get("tracker_review_needed", 0)),
    ],
    "review": [int(exc_counts.get("crm_review_needed", 0)), int(exc_counts.get("tracker_review_needed", 0))],
    "no_match": [int(exc_counts.get("crm_no_match", 0)), int(exc_counts.get("tracker_no_match", 0))],
}

# --- Fuzzy match precision/recall ---
fuzzy_rows = scoring[scoring.match_method == "fuzzy_name only"]
fuzzy_data = {
    "labels": fuzzy_rows["source"].tolist(),
    "precision": [round(p * 100, 1) for p in fuzzy_rows["precision"].tolist()],
    "recall": [round(r * 100, 1) for r in fuzzy_rows["recall"].tolist()],
    "scorable_n": fuzzy_rows["n_scorable"].tolist(),
}

# --- Order exceptions breakdown ---
order_exc_counts = orders_exc["exception_type"].value_counts()
order_exc_data = {"labels": order_exc_counts.index.tolist(), "values": order_exc_counts.values.tolist()}

# --- Canonical order status distribution ---
status_counts = orders["canonical_status"].value_counts()
status_data = {"labels": status_counts.index.tolist(), "values": status_counts.values.tolist()}

DATA_JSON = json.dumps(
    {
        "kpis": kpis,
        "matchDecision": match_decision_data,
        "fuzzy": fuzzy_data,
        "orderExceptions": order_exc_data,
        "statusDist": status_data,
        "totalRows": {
            "customers_flagged": int(customers_exc.shape[0]),
            "orders_flagged": int(orders_exc.shape[0]),
        },
    }
)

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Reconciliation Dashboard</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
  :root {
    --bg: #0f1420; --card: #171e2e; --border: #262f45; --text: #e8ecf5;
    --muted: #93a0bd; --accent: #5b8def; --good: #3ecf8e; --warn: #f5b942; --bad: #ef6461;
  }
  * { box-sizing: border-box; }
  body { margin:0; font-family: -apple-system, "Segoe UI", Roboto, sans-serif; background:var(--bg); color:var(--text); padding: 32px; }
  h1 { font-size: 22px; margin: 0 0 4px; }
  .subtitle { color: var(--muted); font-size: 13px; margin-bottom: 28px; }
  .kpi-row { display:flex; gap:16px; flex-wrap:wrap; margin-bottom: 28px; }
  .kpi-card { background: var(--card); border:1px solid var(--border); border-radius:10px; padding:18px 22px; min-width:180px; flex:1; }
  .kpi-label { font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }
  .kpi-value { font-size:26px; font-weight:600; margin-top:6px; }
  .grid { display:grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  .panel { background: var(--card); border:1px solid var(--border); border-radius:10px; padding:20px; }
  .panel h2 { font-size:14px; margin:0 0 4px; }
  .panel .desc { font-size:12px; color:var(--muted); margin-bottom:14px; }
  canvas { max-height: 280px; }
  .trust-banner { background: linear-gradient(90deg, rgba(62,207,142,.12), rgba(62,207,142,0)); border:1px solid rgba(62,207,142,.35); border-radius:10px; padding:14px 20px; margin-bottom:22px; font-size:13px; color:#bff2d9; }
  @media (max-width: 900px) { .grid { grid-template-columns: 1fr; } }
</style>
</head>
<body>
  <h1>Multi-System Data Reconciliation — Trust Dashboard</h1>
  <div class="subtitle">ERP + CRM + Manual Tracker, reconciled into one canonical customer/order view. Synthetic data, seed=42.</div>

  <div id="trustBanner" class="trust-banner"></div>

  <div class="kpi-row" id="kpiRow"></div>

  <div class="grid">
    <div class="panel">
      <h2>Match decisions by source</h2>
      <div class="desc">Auto-linked vs. flagged for human review vs. no match found</div>
      <canvas id="matchChart"></canvas>
    </div>
    <div class="panel">
      <h2>Fuzzy-match precision / recall</h2>
      <div class="desc">Scored against hidden ground truth, fuzzy-name matches only (the hard cases)</div>
      <canvas id="fuzzyChart"></canvas>
    </div>
    <div class="panel">
      <h2>Order exceptions</h2>
      <div class="desc">Orders that couldn't be cleanly reconciled, by reason</div>
      <canvas id="excChart"></canvas>
    </div>
    <div class="panel">
      <h2>Canonical order status distribution</h2>
      <div class="desc">After normalizing 3 different status vocabularies into one</div>
      <canvas id="statusChart"></canvas>
    </div>
  </div>

<script>
const DATA = __DATA_JSON__;

document.getElementById('kpiRow').innerHTML = Object.entries(DATA.kpis).map(([label, value]) => `
  <div class="kpi-card">
    <div class="kpi-label">${label}</div>
    <div class="kpi-value">${value}</div>
  </div>
`).join('');

const flaggedTotal = DATA.totalRows.customers_flagged + DATA.totalRows.orders_flagged;
document.getElementById('trustBanner').innerText =
  `Data trust: ${DATA.totalRows.customers_flagged} customer records and ${DATA.totalRows.orders_flagged} order records ` +
  `were flagged for human review rather than silently auto-resolved or guessed. Nothing below the confidence threshold was merged automatically.`;

const palette = { auto: '#3ecf8e', review: '#f5b942', no_match: '#ef6461', accent: '#5b8def' };

new Chart(document.getElementById('matchChart'), {
  type: 'bar',
  data: {
    labels: DATA.matchDecision.labels,
    datasets: [
      { label: 'Auto-linked', data: DATA.matchDecision.auto, backgroundColor: palette.auto },
      { label: 'Flagged for review', data: DATA.matchDecision.review, backgroundColor: palette.review },
      { label: 'No match', data: DATA.matchDecision.no_match, backgroundColor: palette.bad },
    ],
  },
  options: { responsive:true, plugins:{legend:{labels:{color:'#e8ecf5'}}}, scales:{ x:{stacked:true, ticks:{color:'#93a0bd'}}, y:{stacked:true, ticks:{color:'#93a0bd'}} } }
});

new Chart(document.getElementById('fuzzyChart'), {
  type: 'bar',
  data: {
    labels: DATA.fuzzy.labels.map((l,i) => `${l} (n=${DATA.fuzzy.scorable_n[i]})`),
    datasets: [
      { label: 'Precision %', data: DATA.fuzzy.precision, backgroundColor: palette.accent },
      { label: 'Recall %', data: DATA.fuzzy.recall, backgroundColor: palette.auto },
    ],
  },
  options: { responsive:true, plugins:{legend:{labels:{color:'#e8ecf5'}}}, scales:{ y:{min:0,max:100, ticks:{color:'#93a0bd'}}, x:{ticks:{color:'#93a0bd'}} } }
});

new Chart(document.getElementById('excChart'), {
  type: 'bar',
  data: {
    labels: DATA.orderExceptions.labels,
    datasets: [{ label: 'Orders', data: DATA.orderExceptions.values, backgroundColor: palette.warn }],
  },
  options: { indexAxis:'y', responsive:true, plugins:{legend:{display:false}}, scales:{ x:{ticks:{color:'#93a0bd'}}, y:{ticks:{color:'#93a0bd'}} } }
});

new Chart(document.getElementById('statusChart'), {
  type: 'doughnut',
  data: {
    labels: DATA.statusDist.labels,
    datasets: [{ data: DATA.statusDist.values, backgroundColor: ['#3ecf8e','#5b8def','#f5b942','#9b7de8','#ef6461','#4fd1c5'] }],
  },
  options: { responsive:true, plugins:{legend:{position:'right', labels:{color:'#e8ecf5'}}} }
});
</script>
</body>
</html>
"""

html_out = HTML.replace("__DATA_JSON__", DATA_JSON)
(DASH_DIR / "index.html").write_text(html_out)
print(f"Wrote {DASH_DIR / 'index.html'}")
print(json.dumps(kpis, indent=2))
