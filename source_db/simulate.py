"""Simulate the operational database of a field-service business.

All data is generated. Names are random combinations of common first and last
names; emails use the reserved example.com domain.

Commands
    python simulate.py init                 create the ops schema (idempotent)
    python simulate.py seed                 load a year of history
    python simulate.py changes --minutes 10 keep inserting/updating/deleting rows,
                                            so DMS has ongoing changes (CDC) to capture
    python simulate.py counts               row counts per table

Connection
    Uses the standard PG* environment variables if PGHOST is set. Otherwise it
    reads host, user and password from `terraform output -json` in ../terraform,
    so the password never has to be copied by hand.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import psycopg

HERE = Path(__file__).resolve().parent
TERRAFORM_DIR = HERE.parent / "terraform"

FIRST = ["Ava", "Liam", "Noah", "Emma", "Olivia", "Lucas", "Mia", "Ethan", "Sofia", "Leo",
         "Zara", "Omar", "Priya", "Chen", "Amira", "Mateo", "Hana", "Yusuf", "Nora", "Arjun"]
LAST = ["Smith", "Brown", "Tremblay", "Martin", "Roy", "Wilson", "Singh", "Nguyen", "Lee",
        "Patel", "Gagnon", "Campbell", "Ali", "Khan", "Wong", "Taylor", "Moreau", "Kaur"]
CITIES = [("Edmonton", "AB"), ("Calgary", "AB"), ("Red Deer", "AB"), ("Vancouver", "BC"),
          ("Kelowna", "BC"), ("Saskatoon", "SK"), ("Regina", "SK"), ("Winnipeg", "MB")]
REGIONS = ["North", "South", "Central", "West"]
SERVICES = {  # service type -> (min hours, max hours, min parts $, max parts $)
    "furnace_repair": (1.0, 4.0, 40, 600),
    "ac_install": (4.0, 10.0, 1500, 5000),
    "plumbing_leak": (0.5, 3.0, 10, 250),
    "water_heater": (2.0, 6.0, 600, 2200),
    "electrical_panel": (3.0, 8.0, 300, 1800),
    "annual_maintenance": (1.0, 2.0, 0, 80),
}
TAX_RATE = Decimal("0.05")  # flat rate, for simplicity
CENT = Decimal("0.01")


def money(x: float | Decimal) -> Decimal:
    return Decimal(str(x)).quantize(CENT, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------- connection

def connect() -> psycopg.Connection:
    if os.environ.get("PGHOST"):
        return psycopg.connect(sslmode=os.environ.get("PGSSLMODE", "require"))
    try:
        raw = subprocess.run(
            ["terraform", f"-chdir={TERRAFORM_DIR}", "output", "-json"],
            check=True, capture_output=True, text=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Could not read terraform outputs ({exc}). Run `terraform apply` first, "
                 "or set PGHOST/PGUSER/PGPASSWORD/PGDATABASE.")
    out = {k: v["value"] for k, v in json.loads(raw).items()}
    return psycopg.connect(
        host=out["source_db_host"], port=out["source_db_port"], dbname=out["source_db_name"],
        user=out["source_db_user"], password=out["source_db_password"],
        sslmode="require", connect_timeout=15,
    )


# ---------------------------------------------------------------- generators

def person(rng: random.Random) -> str:
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def email_for(name: str, n: int) -> str:
    return f"{name.lower().replace(' ', '.')}.{n}@example.com"


def job_cost(rng: random.Random, service: str, rate: Decimal) -> tuple[Decimal, Decimal]:
    lo_h, hi_h, lo_p, hi_p = SERVICES[service]
    hours = money(rng.uniform(lo_h, hi_h) * 4 // 1 / 4)  # quarter hours
    hours = max(hours, Decimal("0.25"))
    subtotal = money(hours * rate + money(rng.uniform(lo_p, hi_p)))
    return hours, subtotal


# ---------------------------------------------------------------- commands

def cmd_init(conn: psycopg.Connection) -> None:
    conn.execute((HERE / "schema.sql").read_text(encoding="utf-8"))
    conn.commit()
    print("Schema ops is ready.")


def cmd_seed(conn: psycopg.Connection, customers: int, jobs: int, seed: int) -> None:
    rng = random.Random(seed)
    now = datetime.now(timezone.utc)
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM ops.customers")
        if cur.fetchone()[0]:
            sys.exit("ops.customers already has rows; seed only runs on an empty database.")

        techs = []
        for _ in range(40):
            techs.append((person(rng), rng.choice(REGIONS), money(rng.uniform(55, 95))))
        cur.executemany(
            "INSERT INTO ops.technicians (full_name, region, hourly_rate) VALUES (%s, %s, %s)", techs)
        cur.execute("SELECT technician_id, hourly_rate FROM ops.technicians")
        tech_rates = dict(cur.fetchall())

        cust_rows = []
        for i in range(1, customers + 1):
            name = person(rng)
            city, prov = rng.choice(CITIES)
            created = now - timedelta(days=rng.uniform(365, 900))
            segment = "commercial" if rng.random() < 0.2 else "residential"
            cust_rows.append((name, email_for(name, i), city, prov, segment, created, created))
        cur.executemany(
            "INSERT INTO ops.customers (full_name, email, city, province, segment, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)", cust_rows)
        cur.execute("SELECT customer_id FROM ops.customers")
        cust_ids = [r[0] for r in cur.fetchall()]

        job_rows, pending_invoices = [], []
        for _ in range(jobs):
            service = rng.choice(list(SERVICES))
            tech = rng.choice(list(tech_rates))
            when = now - timedelta(days=rng.uniform(0, 365), hours=rng.uniform(0, 10))
            created = when - timedelta(days=rng.uniform(1, 14))
            if when > now - timedelta(days=2):
                status, done, hours = "scheduled", None, None
            elif rng.random() < 0.07:
                status, done, hours = "cancelled", None, None
            else:
                hours, subtotal = job_cost(rng, service, tech_rates[tech])
                status, done = "completed", when + timedelta(hours=float(hours))
            job_rows.append((rng.choice(cust_ids), tech, service, status, when, done, hours,
                             created, done or created))
        cur.executemany(
            "INSERT INTO ops.jobs (customer_id, technician_id, service_type, status, scheduled_for, "
            "completed_at, labour_hours, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)", job_rows)

        cur.execute("SELECT j.job_id, j.service_type, j.labour_hours, j.completed_at, t.hourly_rate "
                    "FROM ops.jobs j JOIN ops.technicians t USING (technician_id) "
                    "WHERE j.status = 'completed'")
        inv_rows = []
        for job_id, service, hours, done, rate in cur.fetchall():
            parts = money(rng.uniform(*SERVICES[service][2:]))
            subtotal = money(hours * rate + parts)
            issued = done + timedelta(days=rng.uniform(0, 2))
            age = (now - issued).days
            status = "paid" if age > 30 and rng.random() < 0.95 else ("paid" if rng.random() < 0.5 else "sent")
            inv_rows.append((job_id, subtotal, money(subtotal * TAX_RATE), status,
                             issued, issued + timedelta(days=30), issued, issued))
        cur.executemany(
            "INSERT INTO ops.invoices (job_id, subtotal, tax, status, issued_at, due_at, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", inv_rows)

        cur.execute("SELECT invoice_id, subtotal + tax, issued_at FROM ops.invoices WHERE status = 'paid'")
        pay_rows = []
        for inv_id, total, issued in cur.fetchall():
            paid = min(issued + timedelta(days=rng.uniform(0, 40)), now)
            pay_rows.append((inv_id, total, rng.choice(["card", "card", "bank_transfer", "cheque"]),
                             paid, paid, paid))
        cur.executemany(
            "INSERT INTO ops.payments (invoice_id, amount, method, paid_at, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, %s)", pay_rows)
    conn.commit()
    cmd_counts(conn)


def one_change(cur: psycopg.Cursor, rng: random.Random) -> str:
    """Apply one realistic business event and return its name."""
    event = rng.choices(
        ["new_customer", "book_job", "start_job", "complete_job", "send_invoice",
         "pay_invoice", "cancel_job", "customer_moves", "rate_change", "delete_draft"],
        weights=[8, 20, 12, 12, 10, 12, 3, 3, 1, 2],
    )[0]
    now = datetime.now(timezone.utc)

    if event == "new_customer":
        name = person(rng)
        city, prov = rng.choice(CITIES)
        cur.execute("INSERT INTO ops.customers (full_name, email, city, province, segment) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (name, email_for(name, rng.randrange(10**9)), city, prov,
                     "commercial" if rng.random() < 0.2 else "residential"))
    elif event == "book_job":
        cur.execute("INSERT INTO ops.jobs (customer_id, technician_id, service_type, status, scheduled_for) "
                    "SELECT (SELECT customer_id FROM ops.customers ORDER BY random() LIMIT 1), "
                    "(SELECT technician_id FROM ops.technicians WHERE is_active ORDER BY random() LIMIT 1), "
                    "%s, 'scheduled', %s",
                    (rng.choice(list(SERVICES)), now + timedelta(days=rng.uniform(0.5, 14))))
    elif event == "start_job":
        cur.execute("UPDATE ops.jobs SET status = 'in_progress' WHERE job_id = "
                    "(SELECT job_id FROM ops.jobs WHERE status = 'scheduled' ORDER BY scheduled_for LIMIT 1)")
    elif event == "complete_job":
        cur.execute("SELECT j.job_id, j.service_type, t.hourly_rate FROM ops.jobs j "
                    "JOIN ops.technicians t USING (technician_id) WHERE j.status = 'in_progress' LIMIT 1")
        row = cur.fetchone()
        if row:
            job_id, service, rate = row
            hours, subtotal = job_cost(rng, service, rate)
            cur.execute("UPDATE ops.jobs SET status = 'completed', completed_at = now(), labour_hours = %s "
                        "WHERE job_id = %s", (hours, job_id))
            cur.execute("INSERT INTO ops.invoices (job_id, subtotal, tax, status) VALUES (%s, %s, %s, 'draft')",
                        (job_id, subtotal, money(subtotal * TAX_RATE)))
    elif event == "send_invoice":
        cur.execute("UPDATE ops.invoices SET status = 'sent', issued_at = now(), due_at = now() + interval '30 days' "
                    "WHERE invoice_id = (SELECT invoice_id FROM ops.invoices WHERE status = 'draft' LIMIT 1)")
    elif event == "pay_invoice":
        cur.execute("UPDATE ops.invoices SET status = 'paid' WHERE invoice_id = "
                    "(SELECT invoice_id FROM ops.invoices WHERE status = 'sent' ORDER BY random() LIMIT 1) "
                    "RETURNING invoice_id, subtotal + tax")
        row = cur.fetchone()
        if row:
            cur.execute("INSERT INTO ops.payments (invoice_id, amount, method, paid_at) VALUES (%s, %s, %s, now())",
                        (row[0], row[1], rng.choice(["card", "card", "bank_transfer"])))
    elif event == "cancel_job":
        cur.execute("UPDATE ops.jobs SET status = 'cancelled' WHERE job_id = "
                    "(SELECT job_id FROM ops.jobs WHERE status = 'scheduled' ORDER BY random() LIMIT 1)")
    elif event == "customer_moves":
        city, prov = rng.choice(CITIES)
        cur.execute("UPDATE ops.customers SET city = %s, province = %s WHERE customer_id = "
                    "(SELECT customer_id FROM ops.customers ORDER BY random() LIMIT 1)", (city, prov))
    elif event == "rate_change":
        cur.execute("UPDATE ops.technicians SET hourly_rate = round(hourly_rate * 1.03, 2) WHERE technician_id = "
                    "(SELECT technician_id FROM ops.technicians ORDER BY random() LIMIT 1)")
    elif event == "delete_draft":
        # Hard delete: shows up in CDC as a delete, which the warehouse must handle.
        cur.execute("DELETE FROM ops.invoices WHERE invoice_id = "
                    "(SELECT invoice_id FROM ops.invoices WHERE status = 'draft' ORDER BY random() LIMIT 1)")
    return event


def cmd_changes(conn: psycopg.Connection, minutes: float, per_second: float, seed: int | None) -> None:
    rng = random.Random(seed)
    end = time.monotonic() + minutes * 60
    counts: dict[str, int] = {}
    print(f"Applying about {per_second} changes per second for {minutes} minutes (Ctrl+C to stop)...")
    try:
        while time.monotonic() < end:
            with conn.cursor() as cur:
                event = one_change(cur, rng)
            conn.commit()
            counts[event] = counts.get(event, 0) + 1
            time.sleep(rng.expovariate(per_second))
    except KeyboardInterrupt:
        print("Stopped.")
    print("Events applied:", json.dumps(dict(sorted(counts.items())), indent=2))


def cmd_counts(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        for t in ["customers", "technicians", "jobs", "invoices", "payments"]:
            cur.execute(f"SELECT count(*) FROM ops.{t}")
            print(f"{t:<12}{cur.fetchone()[0]:>10,}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    s = sub.add_parser("seed")
    s.add_argument("--customers", type=int, default=3000)
    s.add_argument("--jobs", type=int, default=20000)
    s.add_argument("--seed", type=int, default=42)
    c = sub.add_parser("changes")
    c.add_argument("--minutes", type=float, default=10)
    c.add_argument("--per-second", type=float, default=2.0)
    c.add_argument("--seed", type=int, default=None)
    sub.add_parser("counts")
    args = p.parse_args()

    with connect() as conn:
        if args.cmd == "init":
            cmd_init(conn)
        elif args.cmd == "seed":
            cmd_seed(conn, args.customers, args.jobs, args.seed)
        elif args.cmd == "changes":
            cmd_changes(conn, args.minutes, args.per_second, args.seed)
        else:
            cmd_counts(conn)


if __name__ == "__main__":
    main()
