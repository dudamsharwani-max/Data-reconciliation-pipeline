"""
reconcile.py

Week 2: Reconciliation pipeline for the three messy sources produced by
generate_data.py (ERP, CRM, manual tracker).

Pipeline:
  1. Load + normalize all sources.
  2. Customer matching:
       a. Exact match on normalized email (ERP is the anchor / most
          authoritative source -- see docs/week2_decisions.md).
       b. Fuzzy match (rapidfuzz) on name for anything left unresolved,
          using an auto-accept / review / no-match threshold band.
       c. Merge into one canonical customer table with field-level
          source precedence (ERP > CRM > tracker) and flag anything
          below auto-accept confidence into an exceptions table.
  3. Order matching:
       a. ERP orders are the anchor order set.
       b. CRM deals linked via the crm_id -> canonical_id map from step 2.
       c. Tracker rows linked via (canonical customer, date, amount).
       d. Status normalized to one canonical vocabulary using the
          mapping in docs/schema.md; anything that can't be mapped
          (the tracker's blank/n/a values) is flagged, not guessed.

Run after generate_data.py:
    python3 src/reconcile.py
    python3 src/reconcile.py --data-dir data_stress/seed_7
"""

import argparse
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

parser = argparse.ArgumentParser()
parser.add_argument("--data-dir", type=str, default=None, help="defaults to <repo>/data")
args, _ = parser.parse_known_args()

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(args.data_dir) if args.data_dir else ROOT / "data"
OUT = DATA / "reconciled"
OUT.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Thresholds -- see docs/week2_decisions.md for the reasoning behind these
# ---------------------------------------------------------------------------
AUTO_ACCEPT = 90   # name similarity >= this: auto-link, no human review needed
REVIEW_MIN = 75    # 75-89: plausible match, but flagged for human confirmation
# below REVIEW_MIN: treated as a different person, not linked

STATUS_REVERSE = {
    # crm stage -> canonical
    "open": "NEW_OR_PROCESSING",
    "won": "SHIPPED",
    "invoiced": "INVOICED",
    "closed-paid": "PAID",
    "lost": "CANCELLED",
    # tracker free text (normalized: strip + lower) -> canonical
    "shipped": "SHIPPED",
    "invoiced": "INVOICED",
    "paid": "PAID",
    "cancelled": "CANCELLED",
    # "n/a" and "" are deliberately absent -- the tracker can't distinguish
    # NEW from PROCESSING, so we must NOT guess; see exceptions handling below
}


def norm_email(s):
    if pd.isna(s) or str(s).strip() == "":
        return None
    return str(s).strip().lower()


def norm_name(s):
    return " ".join(str(s).strip().split()).lower()


def norm_status_text(s):
    if pd.isna(s):
        return ""
    return str(s).strip().lower()


# ---------------------------------------------------------------------------
# 1. Load
# ---------------------------------------------------------------------------

erp_c = pd.read_csv(DATA / "erp_customers.csv")
erp_o = pd.read_csv(DATA / "erp_orders.csv")
crm_c = pd.read_csv(DATA / "crm_contacts.csv")
crm_d = pd.read_csv(DATA / "crm_deals.csv")
trk = pd.read_csv(DATA / "manual_tracker.csv")

erp_c["email_norm"] = erp_c["email"].apply(norm_email)
crm_c["email_norm"] = crm_c["email_address"].apply(norm_email)
trk["email_norm"] = trk["Email"].apply(norm_email)
trk["name_norm"] = trk["Name"].apply(norm_name)
crm_c["name_norm"] = (crm_c["first_name"].astype(str) + " " + crm_c["last_name"].astype(str)).apply(norm_name)
erp_c["name_norm"] = erp_c["full_name"].apply(norm_name)

# ---------------------------------------------------------------------------
# 2a. CRM -> ERP: exact email match
# ---------------------------------------------------------------------------

email_to_erp = erp_c.set_index("email_norm")["erp_cust_id"].to_dict()
name_to_erp = list(zip(erp_c["name_norm"], erp_c["erp_cust_id"]))  # for fuzzy pass
erp_names = erp_c["name_norm"].tolist()
erp_name_to_id = dict(zip(erp_c["name_norm"], erp_c["erp_cust_id"]))

crm_matches = []  # one row per crm_contacts row: match outcome
for _, row in crm_c.iterrows():
    email = row["email_norm"]
    if email is not None and email in email_to_erp:
        crm_matches.append(
            {"crm_row_email": row["email_address"], "crm_id": row["crm_id"], "crm_name": row["name_norm"],
             "matched_erp_id": email_to_erp[email], "method": "exact_email", "score": 100, "decision": "auto"}
        )
        continue
    # 2b. fuzzy fallback on name
    best = process.extractOne(row["name_norm"], erp_names, scorer=fuzz.token_sort_ratio)
    if best is None:
        crm_matches.append(
            {"crm_row_email": row["email_address"], "crm_id": row["crm_id"], "crm_name": row["name_norm"],
             "matched_erp_id": None, "method": "no_candidate", "score": 0, "decision": "no_match"}
        )
        continue
    match_name, score, _ = best
    matched_id = erp_name_to_id[match_name]
    if score >= AUTO_ACCEPT:
        decision = "auto"
    elif score >= REVIEW_MIN:
        decision = "review"
    else:
        decision = "no_match"
        matched_id = None
    crm_matches.append(
        {"crm_row_email": row["email_address"], "crm_id": row["crm_id"], "crm_name": row["name_norm"],
         "matched_erp_id": matched_id, "method": "fuzzy_name", "score": score, "decision": decision}
    )

crm_match_df = pd.DataFrame(crm_matches)
crm_c = pd.concat([crm_c.reset_index(drop=True), crm_match_df[["matched_erp_id", "method", "score", "decision"]]], axis=1)

# Flag duplicate CRM contacts: multiple crm rows landing on the same erp id
dupe_counts = crm_c[crm_c["matched_erp_id"].notna()].groupby("matched_erp_id").size()
suspected_dupe_erp_ids = set(dupe_counts[dupe_counts > 1].index)
crm_c["suspected_duplicate_contact"] = crm_c["matched_erp_id"].isin(suspected_dupe_erp_ids)

# canonical_id: the single id used everywhere downstream. Every CRM contact
# gets one -- either the ERP id it matched to (auto/review), or, for
# no_match / no crm_id rows, a synthetic CRM-only id so the customer isn't
# silently dropped from the reconciled table.
crm_c["canonical_id"] = crm_c.apply(
    lambda row: row["matched_erp_id"] if pd.notna(row["matched_erp_id"])
    else f"CRMONLY-{row['crm_id'] if str(row['crm_id']).strip() else row.name}",
    axis=1,
)

# crm_id -> canonical_id map (only for rows that actually have a crm_id, used for order linking)
crm_id_to_canonical = {
    row["crm_id"]: row["canonical_id"]
    for _, row in crm_c.iterrows()
    if not pd.isna(row["crm_id"]) and str(row["crm_id"]).strip() != ""
}

# ---------------------------------------------------------------------------
# 2c. Tracker rows -> canonical customer (email first, then fuzzy name)
# ---------------------------------------------------------------------------

# combined name/email lookup: ERP (authoritative) plus CRM-only customers not in ERP
combined_email_to_id = dict(email_to_erp)
combined_name_to_id = dict(erp_name_to_id)
for _, row in crm_c.iterrows():
    cid = row["canonical_id"]
    if row["email_address"] and pd.notna(row["email_address"]):
        combined_email_to_id.setdefault(norm_email(row["email_address"]), cid)
    combined_name_to_id.setdefault(row["name_norm"], cid)

combined_names = list(combined_name_to_id.keys())

trk_matches = []
for _, row in trk.iterrows():
    email = row["email_norm"]
    if email is not None and email in combined_email_to_id:
        trk_matches.append({"matched_id": combined_email_to_id[email], "method": "exact_email", "score": 100, "decision": "auto"})
        continue
    best = process.extractOne(row["name_norm"], combined_names, scorer=fuzz.token_sort_ratio)
    if best is None:
        trk_matches.append({"matched_id": None, "method": "no_candidate", "score": 0, "decision": "no_match"})
        continue
    match_name, score, _ = best
    matched_id = combined_name_to_id[match_name]
    if score >= AUTO_ACCEPT:
        decision = "auto"
    elif score >= REVIEW_MIN:
        decision = "review"
    else:
        decision = "no_match"
        matched_id = None
    trk_matches.append({"matched_id": matched_id, "method": "fuzzy_name", "score": score, "decision": decision})

trk_match_df = pd.DataFrame(trk_matches)
trk = pd.concat([trk.reset_index(drop=True), trk_match_df], axis=1)

# ---------------------------------------------------------------------------
# 3. Final customer table: source precedence ERP > CRM > tracker
#    (ERP is the finance/billing system of record -- see week2_decisions.md)
# ---------------------------------------------------------------------------

all_ids = set(erp_c["erp_cust_id"]) | set(crm_c["canonical_id"]) | set(trk["matched_id"].dropna())
customer_rows = []
for cid in all_ids:
    erp_row = erp_c[erp_c["erp_cust_id"] == cid]
    crm_rows = crm_c[crm_c["canonical_id"] == cid]
    trk_rows = trk[trk["matched_id"] == cid]

    if len(erp_row) == 0 and len(crm_rows) == 0 and len(trk_rows) == 0:
        continue  # defensive: shouldn't happen, but never crash on a bad id

    has_erp = len(erp_row) > 0
    has_crm = len(crm_rows) > 0
    has_trk = len(trk_rows) > 0

    if has_erp:
        r = erp_row.iloc[0]
        name, email, phone, address = r["full_name"], r["email"], r["phone_number"], r["billing_address"]
        source_used = "ERP"
    elif has_crm:
        r = crm_rows.iloc[0]
        name = f"{r['first_name']} {r['last_name']}"
        email, phone, address = r["email_address"], r["phone"], r["mailing_address"]
        source_used = "CRM"
    else:
        r = trk_rows.iloc[0]
        name, email, phone, address = r["Name"], r["Email"], r["Phone"], None
        source_used = "tracker"

    weakest_confidence = 100
    if has_crm:
        weakest_confidence = min(weakest_confidence, crm_rows["score"].min())
    if has_trk:
        weakest_confidence = min(weakest_confidence, trk_rows["score"].min())

    customer_rows.append(
        {
            "canonical_id": cid,
            "name": name,
            "email": email,
            "phone": phone,
            "address": address,
            "primary_source": source_used,
            "has_erp": has_erp,
            "has_crm": has_crm,
            "has_tracker": has_trk,
            "confidence": weakest_confidence,
            "suspected_duplicate_contact": bool(crm_rows["suspected_duplicate_contact"].any()) if has_crm else False,
        }
    )

customers_final = pd.DataFrame(customer_rows)
customers_final.to_csv(OUT / "customers_final.csv", index=False)

customer_exceptions = pd.concat(
    [
        crm_c[crm_c["decision"] == "review"].assign(exception_type="crm_review_needed"),
        trk[trk["decision"] == "review"].assign(exception_type="tracker_review_needed"),
        crm_c[crm_c["decision"] == "no_match"].assign(exception_type="crm_no_match"),
        trk[trk["decision"] == "no_match"].assign(exception_type="tracker_no_match"),
    ],
    ignore_index=True,
)
customer_exceptions.to_csv(OUT / "customers_exceptions.csv", index=False)

print("=== Customer reconciliation ===")
print(f"Canonical customers: {len(customers_final)}")
print(f"CRM: auto={sum(crm_c.decision=='auto')} review={sum(crm_c.decision=='review')} no_match={sum(crm_c.decision=='no_match')}")
print(f"Tracker: auto={sum(trk.decision=='auto')} review={sum(trk.decision=='review')} no_match={sum(trk.decision=='no_match')}")
print(f"Suspected duplicate CRM contacts: {crm_c['suspected_duplicate_contact'].sum()}")

# ---------------------------------------------------------------------------
# 4. Orders: ERP anchor, CRM deals via crm_id map, tracker via (customer, date, amount)
# ---------------------------------------------------------------------------

erp_o = erp_o.rename(columns={"erp_cust_id": "canonical_id"})
erp_o["canonical_status"] = erp_o["order_status"]
erp_o["source"] = "ERP"
erp_o["order_key"] = list(zip(erp_o["canonical_id"], erp_o["order_date"], erp_o["total_amount"].round(2)))

crm_d = crm_d.copy()
crm_d["canonical_id"] = crm_d["crm_id"].map(crm_id_to_canonical)
crm_d["canonical_status"] = crm_d["stage"].str.lower().map(STATUS_REVERSE)
crm_d["order_key"] = list(zip(crm_d["canonical_id"], crm_d["close_date"], crm_d["deal_value"].round(2)))
crm_matched_to_erp = crm_d["order_key"].isin(set(erp_o["order_key"]))
crm_orphans = crm_d[~crm_matched_to_erp].assign(exception_type="crm_deal_not_in_erp")

trk_id_map = dict(zip(range(len(trk)), trk["matched_id"]))
trk["canonical_id"] = trk["matched_id"]
trk["canonical_status"] = trk["Status"].apply(norm_status_text).map(STATUS_REVERSE)
trk["amount_rounded"] = pd.to_numeric(trk["Amount"], errors="coerce").round(2)
trk["order_key"] = list(zip(trk["canonical_id"], trk["Date"], trk["amount_rounded"]))
trk_matched_to_erp = trk["order_key"].isin(set(erp_o["order_key"]))

trk_status_ambiguous = trk["canonical_status"].isna() & trk["Status"].apply(norm_status_text).ne("")
trk_status_blank = trk["Status"].apply(norm_status_text).isin(["", "n/a"])

trk_orphans = trk[~trk_matched_to_erp].assign(exception_type="tracker_order_not_in_erp")
trk_ambiguous_status = trk[trk_status_blank].assign(exception_type="tracker_status_not_mappable")

orders_final = erp_o[["erp_order_id", "canonical_id", "order_date", "total_amount", "canonical_status", "sku", "source"]].copy()
orders_final = orders_final.rename(columns={"erp_order_id": "order_id", "total_amount": "amount"})
orders_final.to_csv(OUT / "orders_final.csv", index=False)

orders_exceptions = pd.concat(
    [
        crm_orphans[["deal_id", "crm_id", "canonical_id", "close_date", "deal_value", "stage", "exception_type"]],
        trk_orphans[["Order#", "canonical_id", "Date", "Amount", "Status", "exception_type"]],
        trk_ambiguous_status[["Order#", "canonical_id", "Date", "Amount", "Status", "exception_type"]],
    ],
    ignore_index=True,
)
orders_exceptions.to_csv(OUT / "orders_exceptions.csv", index=False)

print("\n=== Order reconciliation ===")
print(f"ERP orders (anchor set): {len(erp_o)}")
print(f"CRM deals matched to an ERP order: {crm_matched_to_erp.sum()} / {len(crm_d)}  (orphans: {(~crm_matched_to_erp).sum()})")
print(f"Tracker rows matched to an ERP order: {trk_matched_to_erp.sum()} / {len(trk)}  (orphans: {(~trk_matched_to_erp).sum()})")
print(f"Tracker rows with unmappable status (blank/n/a): {trk_status_blank.sum()}")
print(f"\nWrote outputs to {OUT}/")
