"""
build_review_ui.py

Week 4: a lightweight, self-contained HTML review tool for the
exceptions queue -- the "human in the loop" step the pipeline routes
uncertain matches to instead of guessing. No server, no dependencies
beyond a browser: reviewer sees the flagged record next to its
candidate match, clicks Confirm / Reject / Unsure, and exports their
decisions as a CSV at the end.

Run after reconcile.py:
    python3 src/build_review_ui.py
"""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
REC = DATA / "reconciled"
OUT_DIR = ROOT / "review_tool"
OUT_DIR.mkdir(exist_ok=True)

erp = pd.read_csv(DATA / "erp_customers.csv").set_index("erp_cust_id")
exc = pd.read_csv(REC / "customers_exceptions.csv")


def candidate_lookup(cid):
    if pd.isna(cid) or cid not in erp.index:
        return {"name": None, "email": None}
    row = erp.loc[cid]
    return {"name": row["full_name"], "email": row["email"]}


records = []
for i, row in exc.iterrows():
    is_crm = row["exception_type"].startswith("crm")
    if is_crm:
        raw_name = f"{row.get('first_name','')} {row.get('last_name','')}".strip()
        raw_email = row.get("email_address")
        matched_id = row.get("matched_erp_id")
        source = "CRM contact"
    else:
        raw_name = row.get("Name")
        raw_email = row.get("Email")
        matched_id = row.get("matched_id")
        source = "Tracker row"

    cand = candidate_lookup(matched_id)
    records.append(
        {
            "id": i,
            "source": source,
            "exception_type": row["exception_type"],
            "raw_name": raw_name if pd.notna(raw_name) else "(none)",
            "raw_email": raw_email if pd.notna(raw_email) else "(none)",
            "candidate_id": matched_id if pd.notna(matched_id) else None,
            "candidate_name": cand["name"],
            "candidate_email": cand["email"],
            "score": round(row["score"], 1) if pd.notna(row["score"]) else None,
        }
    )

DATA_JSON = json.dumps(records)

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Exceptions Review Queue</title>
<style>
  :root { --bg:#0f1420; --card:#171e2e; --border:#262f45; --text:#e8ecf5; --muted:#93a0bd;
          --accent:#5b8def; --good:#3ecf8e; --warn:#f5b942; --bad:#ef6461; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:-apple-system,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); padding:32px; }
  h1 { font-size:20px; margin:0 0 4px; }
  .subtitle { color:var(--muted); font-size:13px; margin-bottom:20px; }
  .progress-wrap { background:var(--card); border:1px solid var(--border); border-radius:8px; padding:12px 16px; margin-bottom:20px; display:flex; justify-content:space-between; align-items:center; font-size:13px; }
  .progress-bar { flex:1; height:6px; background:#262f45; border-radius:3px; margin:0 16px; overflow:hidden; }
  .progress-fill { height:100%; background:var(--accent); width:0%; transition:width .2s; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:24px; max-width:640px; margin:0 auto; }
  .exc-type { display:inline-block; font-size:11px; text-transform:uppercase; letter-spacing:.04em; color:var(--warn); border:1px solid var(--warn); border-radius:20px; padding:2px 10px; margin-bottom:16px; }
  .compare { display:grid; grid-template-columns:1fr auto 1fr; gap:16px; align-items:center; margin-bottom:20px; }
  .side { background:#111726; border:1px solid var(--border); border-radius:8px; padding:14px; }
  .side h3 { margin:0 0 8px; font-size:12px; color:var(--muted); text-transform:uppercase; }
  .side .name { font-size:16px; font-weight:600; }
  .side .email { font-size:13px; color:var(--muted); margin-top:4px; }
  .vs { color:var(--muted); font-size:12px; text-align:center; }
  .score-line { text-align:center; font-size:13px; color:var(--muted); margin-bottom:20px; }
  .score-line b { color:var(--text); }
  .actions { display:flex; gap:10px; }
  button { flex:1; padding:12px; border-radius:8px; border:none; font-size:14px; font-weight:600; cursor:pointer; }
  .btn-confirm { background:var(--good); color:#052; }
  .btn-reject { background:var(--bad); color:#300; }
  .btn-unsure { background:#333c52; color:var(--text); }
  .btn-nav { background:transparent; border:1px solid var(--border); color:var(--muted); flex:0 0 auto; padding:12px 18px; }
  .footer-actions { max-width:640px; margin:20px auto 0; display:flex; justify-content:space-between; align-items:center; }
  .export-btn { background:var(--accent); color:#fff; border:none; border-radius:8px; padding:10px 18px; font-size:13px; cursor:pointer; }
  .done-banner { max-width:640px; margin:0 auto; background:var(--card); border:1px solid var(--good); border-radius:12px; padding:24px; text-align:center; color:var(--good); }
  .decision-tag { font-size:12px; padding:2px 8px; border-radius:12px; margin-left:8px; }
  .tag-confirm { background:rgba(62,207,142,.2); color:var(--good); }
  .tag-reject { background:rgba(239,100,97,.2); color:var(--bad); }
  .tag-unsure { background:rgba(147,160,189,.2); color:var(--muted); }
</style>
</head>
<body>
  <h1>Exceptions Review Queue</h1>
  <div class="subtitle">Records the pipeline flagged instead of guessing. Confirm, reject, or mark unsure -- then export your decisions.</div>

  <div class="progress-wrap">
    <span id="progressLabel">0 / 0 reviewed</span>
    <div class="progress-bar"><div class="progress-fill" id="progressFill"></div></div>
    <span id="progressPct">0%</span>
  </div>

  <div id="cardArea"></div>

  <div class="footer-actions">
    <div id="navButtons"></div>
    <button class="export-btn" onclick="exportCSV()">Export decisions as CSV</button>
  </div>

<script>
const RECORDS = __DATA_JSON__;
let idx = 0;
const decisions = {}; // id -> {decision, note}

function render() {
  const total = RECORDS.length;
  const reviewed = Object.keys(decisions).length;
  document.getElementById('progressLabel').innerText = `${reviewed} / ${total} reviewed`;
  document.getElementById('progressPct').innerText = `${Math.round(100*reviewed/total)}%`;
  document.getElementById('progressFill').style.width = `${100*reviewed/total}%`;

  if (idx >= total) {
    document.getElementById('cardArea').innerHTML = `<div class="done-banner">
      <div style="font-size:32px;">✓</div>
      <div style="font-size:16px; margin-top:8px;">All ${total} flagged records reviewed.</div>
      <div style="font-size:13px; color:var(--muted); margin-top:6px;">Click "Export decisions as CSV" to save your review.</div>
    </div>`;
    document.getElementById('navButtons').innerHTML =
      idx > 0 ? `<button class="btn-nav" onclick="goto(${idx-1})">&larr; Back</button>` : '';
    return;
  }

  const r = RECORDS[idx];
  const existing = decisions[r.id];
  const tag = existing ? `<span class="decision-tag tag-${existing}">${existing}</span>` : '';

  document.getElementById('cardArea').innerHTML = `
    <div class="card">
      <span class="exc-type">${r.exception_type.replace(/_/g,' ')}</span> ${tag}
      <div class="compare">
        <div class="side">
          <h3>${r.source}</h3>
          <div class="name">${r.raw_name}</div>
          <div class="email">${r.raw_email}</div>
        </div>
        <div class="vs">vs</div>
        <div class="side">
          <h3>Candidate match (ERP)</h3>
          <div class="name">${r.candidate_name || '(no candidate)'}</div>
          <div class="email">${r.candidate_email || ''}</div>
        </div>
      </div>
      <div class="score-line">Match score: <b>${r.score !== null ? r.score + '%' : 'n/a'}</b> &middot; candidate id: <b>${r.candidate_id || 'none'}</b></div>
      <div class="actions">
        <button class="btn-confirm" onclick="decide('confirm')">Confirm match</button>
        <button class="btn-reject" onclick="decide('reject')">Reject match</button>
        <button class="btn-unsure" onclick="decide('unsure')">Unsure</button>
      </div>
    </div>
  `;
  document.getElementById('navButtons').innerHTML = idx > 0 ? `<button class="btn-nav" onclick="goto(${idx-1})">&larr; Back</button>` : '';
}

function decide(d) {
  const r = RECORDS[idx];
  decisions[r.id] = d;
  idx++;
  render();
}

function goto(i) { idx = i; render(); }

function exportCSV() {
  const rows = [["record_id","source","exception_type","raw_name","candidate_id","candidate_name","score","reviewer_decision"]];
  RECORDS.forEach(r => {
    rows.push([r.id, r.source, r.exception_type, r.raw_name, r.candidate_id || '', r.candidate_name || '', r.score ?? '', decisions[r.id] || 'not_reviewed']);
  });
  const csv = rows.map(row => row.map(v => `"${String(v).replace(/"/g,'""')}"`).join(',')).join('\\n');
  const blob = new Blob([csv], {type:'text/csv'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'exceptions_review_decisions.csv';
  a.click();
}

render();
</script>
</body>
</html>
"""

html_out = HTML.replace("__DATA_JSON__", DATA_JSON)
(OUT_DIR / "index.html").write_text(html_out)
print(f"Wrote {OUT_DIR / 'index.html'}  ({len(records)} flagged records to review)")
