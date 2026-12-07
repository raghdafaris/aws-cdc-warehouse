"""Render the business dashboard from the dbt marts in Redshift to docs/dashboard.png.

    python warehouse/dashboard.py          (from the repo root, with Terraform outputs available)

Reads only the marts built by dbt (marts.*), never the raw replicated tables.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "dashboard.png"
BLUE, LIGHT, GREY = "#1F5FA8", "#9DB9DF", "#6B7280"

QUERIES = {
    "kpis": """
        select
            (select sum(collected_amount) from marts.mart_monthly_revenue
              where month_start >= dateadd(month, -11, date_trunc('month', current_date))
                and month_start <  date_trunc('month', current_date))                      as collected_full_months,
            (select sum(balance_due) from marts.fct_jobs where invoice_status = 'sent')    as outstanding,
            (select round(avg(days_to_pay::float), 1) from marts.fct_jobs where days_to_pay is not null) as avg_days_to_pay,
            (select round(100.0 * sum(case when job_status = 'completed' then 1 else 0 end)
                    / nullif(sum(case when job_status in ('completed', 'cancelled') then 1 else 0 end), 0), 1)
               from marts.fct_jobs)                                                         as completion_rate
    """,
    "monthly": """
        select month_start, jobs_completed, invoiced_amount, collected_amount
        from marts.mart_monthly_revenue
        -- complete months only: the current month and the month the history starts in are partial
        where month_start >= dateadd(month, -11, date_trunc('month', current_date))
          and month_start <  date_trunc('month', current_date)
        order by month_start
    """,
    "services": """
        select service_type, count(*) as jobs, sum(invoice_total) as billed
        from marts.fct_jobs
        where job_status = 'completed'
        group by service_type
        order by billed desc
    """,
    "technicians": """
        -- group by id: two technicians can share a name
        select technician_name || ' (#' || technician_id || ')' as technician, sum(billed_amount) as billed
        from marts.mart_technician_performance
        group by technician_id, technician_name
        order by billed desc
        limit 10
    """,
}


def fetch() -> dict[str, list[tuple]]:
    import redshift_connector

    raw = subprocess.run(["terraform", f"-chdir={ROOT / 'terraform'}", "output", "-json"],
                         check=True, capture_output=True, text=True).stdout
    out = {k: v["value"] for k, v in json.loads(raw).items()}
    conn = redshift_connector.connect(host=out["redshift_host"], port=5439, database="warehouse",
                                      user=out["redshift_user"], password=out["redshift_password"], ssl=True)
    try:
        cur = conn.cursor()
        data = {}
        for name, sql in QUERIES.items():
            cur.execute(sql)
            data[name] = cur.fetchall()
        return data
    finally:
        conn.close()


def money(x: float) -> str:
    if x == 0:
        return "$0"
    return f"${x/1_000_000:.2f}M" if abs(x) >= 1_000_000 else f"${x/1_000:.0f}K"


def render(data: dict[str, list[tuple]], path: Path = OUT) -> Path:
    collected, outstanding, days_to_pay, completion = data["kpis"][0]
    months = [r[0] for r in data["monthly"]]
    labels = [m.strftime("%b %y") for m in months]

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#D1D5DB", "axes.titleweight": "bold",
                         "axes.titlesize": 11, "axes.titlelocation": "left"})
    fig = plt.figure(figsize=(14, 8.5), dpi=150)
    gs = fig.add_gridspec(3, 2, height_ratios=[0.55, 2, 2], hspace=0.55, wspace=0.42)
    fig.suptitle("Field-service operations: warehouse dashboard (simulated data)",
                 x=0.06, y=0.975, ha="left", fontsize=15, fontweight="bold", color="#111827")

    # KPI row
    kpis = [(f"Collected, {labels[0]} to {labels[-1]}", money(float(collected or 0))),
            ("Outstanding (sent invoices)", money(float(outstanding or 0))),
            ("Avg days to pay", f"{float(days_to_pay or 0):.1f}"),
            ("Job completion rate", f"{float(completion or 0):.1f}%")]
    kax = fig.add_subplot(gs[0, :])
    kax.axis("off")
    for i, (label, value) in enumerate(kpis):
        x = 0.01 + i * 0.25
        kax.text(x, 0.75, value, fontsize=20, fontweight="bold", color=BLUE, transform=kax.transAxes)
        kax.text(x, 0.05, label, fontsize=10, color=GREY, transform=kax.transAxes)

    # Invoiced vs collected
    ax1 = fig.add_subplot(gs[1, 0])
    x = range(len(months))
    w = 0.4
    ax1.bar([i - w / 2 for i in x], [float(r[2]) for r in data["monthly"]], w, color=LIGHT, label="Invoiced")
    ax1.bar([i + w / 2 for i in x], [float(r[3]) for r in data["monthly"]], w, color=BLUE, label="Collected")
    ax1.set_title("Invoiced vs collected per month (complete months)")
    ax1.set_xticks(list(x), labels, rotation=45, ha="right")
    ax1.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: money(v)))
    ax1.set_ylim(top=ax1.get_ylim()[1] * 1.18)
    ax1.legend(frameon=False, ncol=2, loc="upper right")

    # Jobs completed
    ax2 = fig.add_subplot(gs[1, 1])
    ax2.plot(list(x), [r[1] for r in data["monthly"]], color=BLUE, marker="o", linewidth=2)
    ax2.set_title("Jobs completed per month (complete months)")
    ax2.set_xticks(list(x), labels, rotation=45, ha="right")
    ax2.set_ylim(bottom=0, top=ax2.get_ylim()[1] * 1.1)

    # Revenue by service type
    ax3 = fig.add_subplot(gs[2, 0])
    services = list(reversed(data["services"]))
    ax3.barh([s[0].replace("_", " ") for s in services], [float(s[2]) for s in services], color=BLUE)
    ax3.set_title("Billed revenue by service type (completed jobs)")
    ax3.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: money(v)))

    # Top technicians
    ax4 = fig.add_subplot(gs[2, 1])
    techs = list(reversed(data["technicians"]))
    ax4.barh([t[0] for t in techs], [float(t[1]) for t in techs], color=LIGHT)
    ax4.set_title("Top 10 technicians by billed revenue")
    ax4.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: money(v)))

    fig.text(0.06, 0.01, "Source: Redshift Serverless marts built by dbt from PostgreSQL via zero-ETL CDC.",
             fontsize=8, color=GREY)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


if __name__ == "__main__":
    print(f"Saved {render(fetch())}")
