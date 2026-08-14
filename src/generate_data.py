"""
generate_data.py

Builds a synthetic "single source of truth" reconciliation dataset for
Project 1 (Multi-System Data Reconciliation Pipeline).

Creates one canonical ground truth of customers + orders, then derives
three divergent, deliberately messy exports (ERP, CRM, manual tracker)
from it -- with typos, duplicates, missing IDs, conflicting status
vocab, and orphaned records. Writes a hidden ground_truth.csv used only
for scoring the reconciliation pipeline later (Week 3), never as an
input to it.

Usage:
    python3 src/generate_data.py
    python3 src/generate_data.py --seed 7 --out-dir data_stress/seed_7
"""

import argparse
import csv
import random
import string
import uuid
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

parser = argparse.ArgumentParser()
parser.add_argument("--seed", type=int, default=42)
parser.add_argument("--out-dir", type=str, default=None, help="defaults to <repo>/data")
parser.add_argument("--n-customers", type=int, default=600)
parser.add_argument("--n-orders", type=int, default=1500)
args, _ = parser.parse_known_args()

SEED = args.seed
N_CUSTOMERS = args.n_customers
N_ORDERS = args.n_orders

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(args.out_dir) if args.out_dir else ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

random.seed(SEED)
fake = Faker()
Faker.seed(SEED)

STATUS_MAP = {
    # canonical -> (erp, crm_stage, tracker)
    "NEW": ("NEW", "Open", ""),
    "PROCESSING": ("PROCESSING", "Open", "n/a"),
    "SHIPPED": ("SHIPPED", "Won", "shipped"),
    "INVOICED": ("INVOICED", "Invoiced", "invoiced"),
    "PAID": ("PAID", "Closed-Paid", "paid"),
    "CANCELLED": ("CANCELLED", "Lost", "cancelled"),
}
CANON_STATUSES = list(STATUS_MAP.keys())
STATUS_WEIGHTS = [0.10, 0.10, 0.20, 0.20, 0.30, 0.10]


def introduce_typo(text: str) -> str:
    """Randomly swap, drop, or duplicate one character."""
    if len(text) < 3:
        return text
    i = random.randrange(1, len(text) - 1)
    op = random.choice(["swap", "drop", "dup"])
    chars = list(text)
    if op == "swap":
        chars[i], chars[i + 1] = chars[i + 1], chars[i]
    elif op == "drop":
        del chars[i]
    else:
        chars.insert(i, chars[i])
    return "".join(chars)


def maybe(prob: float) -> bool:
    return random.random() < prob


def random_case(text: str) -> str:
    choice = random.choice(["upper", "lower", "title"])
    return {"upper": text.upper(), "lower": text.lower(), "title": text.title()}[choice]


# ---------------------------------------------------------------------------
# 1. Canonical ground truth
# ---------------------------------------------------------------------------

customers = []
for i in range(N_CUSTOMERS):
    cust_uuid = str(uuid.uuid4())
    first = fake.first_name()
    last = fake.last_name()
    email = f"{first.lower()}.{last.lower()}{random.randint(1,999)}@{fake.free_email_domain()}"
    customers.append(
        {
            "customer_uuid": cust_uuid,
            "first_name": first,
            "last_name": last,
            "email": email,
            "phone": fake.phone_number(),
            "address": fake.street_address(),
            "city": fake.city(),
            "state": fake.state_abbr(),
            "zip": fake.zipcode(),
            "signup_date": fake.date_between(start_date="-3y", end_date="-30d"),
        }
    )

orders = []
for i in range(N_ORDERS):
    cust = random.choice(customers)
    order_uuid = str(uuid.uuid4())
    order_date = fake.date_between(start_date="-2y", end_date="today")
    status = random.choices(CANON_STATUSES, weights=STATUS_WEIGHTS, k=1)[0]
    orders.append(
        {
            "order_uuid": order_uuid,
            "customer_uuid": cust["customer_uuid"],
            "order_date": order_date,
            "amount": round(random.uniform(25, 2500), 2),
            "status": status,
            "sku": f"SKU-{random.randint(1000,9999)}",
        }
    )

# ---------------------------------------------------------------------------
# 2. ERP export -- mostly clean, stable IDs, ~3% of customers missing entirely
# ---------------------------------------------------------------------------

erp_customers = []
erp_cust_id_map = {}  # customer_uuid -> erp_cust_id
for idx, cust in enumerate(customers):
    if maybe(0.03):
        continue  # this customer never made it into the ERP export
    erp_id = f"C-{idx:06d}"
    erp_cust_id_map[cust["customer_uuid"]] = erp_id
    erp_customers.append(
        {
            "erp_cust_id": erp_id,
            "full_name": f"{cust['first_name']} {cust['last_name']}",
            "email": cust["email"],
            "phone_number": cust["phone"],
            "billing_address": cust["address"],
            "city": cust["city"],
            "state": cust["state"],
            "zip_code": cust["zip"],
            "account_created": cust["signup_date"],
        }
    )

erp_orders = []
erp_order_id_map = {}
for idx, o in enumerate(orders):
    if o["customer_uuid"] not in erp_cust_id_map:
        continue
    if maybe(0.02):
        continue  # order missing from ERP
    erp_order_id = f"O-{idx:06d}"
    erp_order_id_map[o["order_uuid"]] = erp_order_id
    erp_orders.append(
        {
            "erp_order_id": erp_order_id,
            "erp_cust_id": erp_cust_id_map[o["customer_uuid"]],
            "order_date": o["order_date"],
            "total_amount": o["amount"],
            "order_status": STATUS_MAP[o["status"]][0],
            "sku": o["sku"],
        }
    )

# ---------------------------------------------------------------------------
# 3. CRM export -- ~8% missing crm_id, ~5% duplicate contacts, typos
# ---------------------------------------------------------------------------

crm_contacts = []
crm_id_map = {}
crm_row_truth = []  # row-level truth, hidden from the pipeline, used only for Week 3 scoring
for idx, cust in enumerate(customers):
    if maybe(0.06):
        continue  # never entered in CRM
    crm_id = f"CRM{10000 + idx}"
    has_id = not maybe(0.08)
    if has_id:
        crm_id_map[cust["customer_uuid"]] = crm_id

    first = cust["first_name"]
    last = cust["last_name"]
    if maybe(0.15):
        first = introduce_typo(first)
    if maybe(0.15):
        last = introduce_typo(last)

    crm_contacts.append(
        {
            "crm_id": crm_id if has_id else "",
            "first_name": random_case(first) if maybe(0.2) else first,
            "last_name": random_case(last) if maybe(0.2) else last,
            "email_address": cust["email"],
            "phone": cust["phone"],
            "mailing_address": cust["address"],
            "city": cust["city"],
            "state": cust["state"],
            "postal_code": cust["zip"],
            "created_at": cust["signup_date"],
        }
    )
    crm_row_truth.append(
        {"row_index": len(crm_contacts) - 1, "customer_uuid": cust["customer_uuid"],
         "true_erp_cust_id": erp_cust_id_map.get(cust["customer_uuid"], "")}
    )

    # ~5% chance a second rep enters this same person again, slightly differently
    if maybe(0.05):
        dup_crm_id = f"CRM{20000 + idx}"
        crm_contacts.append(
            {
                "crm_id": dup_crm_id,
                "first_name": introduce_typo(cust["first_name"]),
                "last_name": cust["last_name"],
                "email_address": cust["email"].replace("@", "+dup@") if maybe(0.5) else cust["email"],
                "phone": fake.phone_number(),  # rep typed a different number
                "mailing_address": cust["address"],
                "city": cust["city"],
                "state": cust["state"],
                "postal_code": cust["zip"],
                "created_at": cust["signup_date"] + timedelta(days=random.randint(1, 90)),
            }
        )
        crm_row_truth.append(
            {"row_index": len(crm_contacts) - 1, "customer_uuid": cust["customer_uuid"],
             "true_erp_cust_id": erp_cust_id_map.get(cust["customer_uuid"], "")}
        )

crm_deals = []
for idx, o in enumerate(orders):
    if o["customer_uuid"] not in crm_id_map:
        continue
    if maybe(0.05):
        continue
    crm_deals.append(
        {
            "deal_id": f"D-{o['order_date'].year}-{idx:04d}",
            "crm_id": crm_id_map[o["customer_uuid"]],
            "close_date": o["order_date"],
            "deal_value": o["amount"],
            "stage": STATUS_MAP[o["status"]][1],
        }
    )

# ---------------------------------------------------------------------------
# 4. Manual tracker -- no ID at all, duplicate rows, missing amounts, messy status
# ---------------------------------------------------------------------------

tracker_rows = []
tracker_row_truth = []  # row-level truth, hidden from the pipeline, used only for Week 3 scoring
for idx, o in enumerate(orders):
    cust = next(c for c in customers if c["customer_uuid"] == o["customer_uuid"])
    if maybe(0.15):
        continue  # ops team never logged this order

    name = f"{cust['first_name']} {cust['last_name']}"
    email = cust["email"] if not maybe(0.1) else ""
    status_variants = [STATUS_MAP[o["status"]][2], STATUS_MAP[o["status"]][2].upper(),
                        STATUS_MAP[o["status"]][2].capitalize(), STATUS_MAP[o["status"]][2] + " "]
    status_text = random.choice(status_variants)

    row = {
        "Name": random_case(name) if maybe(0.15) else name,
        "Email": email,
        "Phone": cust["phone"],
        "Order#": f"TRK-{idx}",
        "Date": o["order_date"],
        "Amount": "" if maybe(0.07) else o["amount"],
        "Status": status_text,
        "Notes": "" if maybe(0.7) else random.choice(["rush order", "called customer", "follow up needed", "VIP"]),
    }
    tracker_rows.append(row)
    tracker_row_truth.append(
        {"row_index": len(tracker_rows) - 1, "customer_uuid": cust["customer_uuid"],
         "true_erp_cust_id": erp_cust_id_map.get(cust["customer_uuid"], "")}
    )
    if maybe(0.04):
        # double-keyed by a second ops person
        dup = dict(row)
        dup["Order#"] = f"TRK-{idx}-DUP"
        tracker_rows.append(dup)
        tracker_row_truth.append(
            {"row_index": len(tracker_rows) - 1, "customer_uuid": cust["customer_uuid"],
             "true_erp_cust_id": erp_cust_id_map.get(cust["customer_uuid"], "")}
        )

# ---------------------------------------------------------------------------
# 5. Ground truth mapping (hidden -- used only for scoring in Week 3)
# ---------------------------------------------------------------------------

ground_truth_rows = []
for idx, cust in enumerate(customers):
    ground_truth_rows.append(
        {
            "customer_uuid": cust["customer_uuid"],
            "erp_cust_id": erp_cust_id_map.get(cust["customer_uuid"], ""),
            "crm_id": crm_id_map.get(cust["customer_uuid"], ""),
            "email": cust["email"],
            "full_name": f"{cust['first_name']} {cust['last_name']}",
        }
    )


def write_csv(path: Path, rows, fieldnames):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


write_csv(DATA_DIR / "erp_customers.csv", erp_customers, list(erp_customers[0].keys()))
write_csv(DATA_DIR / "erp_orders.csv", erp_orders, list(erp_orders[0].keys()))
write_csv(DATA_DIR / "crm_contacts.csv", crm_contacts, list(crm_contacts[0].keys()))
write_csv(DATA_DIR / "crm_deals.csv", crm_deals, list(crm_deals[0].keys()))
write_csv(DATA_DIR / "manual_tracker.csv", tracker_rows, list(tracker_rows[0].keys()))
write_csv(DATA_DIR / "ground_truth.csv", ground_truth_rows, list(ground_truth_rows[0].keys()))
write_csv(DATA_DIR / "crm_row_truth.csv", crm_row_truth, list(crm_row_truth[0].keys()))
write_csv(DATA_DIR / "tracker_row_truth.csv", tracker_row_truth, list(tracker_row_truth[0].keys()))

print("Generated:")
print(f"  erp_customers.csv   {len(erp_customers)} rows")
print(f"  erp_orders.csv      {len(erp_orders)} rows")
print(f"  crm_contacts.csv    {len(crm_contacts)} rows  (incl. duplicates)")
print(f"  crm_deals.csv       {len(crm_deals)} rows")
print(f"  manual_tracker.csv  {len(tracker_rows)} rows  (incl. duplicates)")
print(f"  ground_truth.csv    {len(ground_truth_rows)} rows  [hidden -- scoring only]")
print(f"\nCanonical: {N_CUSTOMERS} customers, {N_ORDERS} orders")
