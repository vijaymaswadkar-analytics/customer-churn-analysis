"""Build the churn portfolio outputs from the source workbook."""
import argparse
import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parent
DATE_COLUMNS = {
    "db_customer": ["dob"],
    "db_subscription": ["subscription_start_date", "renewal_date", "cancellation_date"],
    "db_support": ["complaint_date"],
}


def build(workbook):
    folders = {name: ROOT / name for name in ("data", "charts", "results", "sql_results")}
    for folder in folders.values():
        folder.mkdir(exist_ok=True)
    sheets = pd.read_excel(workbook, sheet_name=None, engine="openpyxl")
    if set(sheets) != set(DATE_COLUMNS):
        raise ValueError("Workbook sheet names differ from the expected schema.")
    schema = []
    audit = []
    for name, frame in sheets.items():
        audit.append({
            "sheet": name, "rows": len(frame), "columns": len(frame.columns),
            "distinct_customer_ids": frame.customerid.nunique(),
            "missing_customer_ids": int(frame.customerid.isna().sum()),
            "exact_duplicate_rows": int(frame.duplicated().sum()),
        })
        for column in frame:
            schema.append({
                "sheet": name, "column": column, "inferred_type": str(frame[column].dtype),
                "missing": int(frame[column].isna().sum()),
                "distinct_non_null": frame[column].nunique(),
            })
            if pd.api.types.is_object_dtype(frame[column]) or pd.api.types.is_string_dtype(frame[column]):
                frame[column] = frame[column].astype("string").str.strip().replace("", pd.NA)
        for column in DATE_COLUMNS[name]:
            frame[column] = pd.to_datetime(frame[column], errors="raise")
        if frame.customerid.isna().any():
            raise ValueError(f"Missing customer key in {name}")
    pd.DataFrame(schema).to_csv(folders["results"] / "source_schema.csv", index=False)
    pd.DataFrame(audit).to_csv(folders["results"] / "source_sheet_audit.csv", index=False)

    customer = sheets["db_customer"].drop(columns=["pincode", "name", "dob"])
    customer["country"] = customer.country.fillna("Unknown")
    customer["gender"] = customer.gender.replace({"Men": "Male", "Women": "Female"})
    subscription = sheets["db_subscription"]
    subscription["subscription_type"] = subscription.subscription_type.replace({"Refferal": "Referral"})
    subscription["churned"] = subscription.cancellation_date.notna().astype(int)
    subscription["tenure_at_cancellation_days"] = (
        subscription.cancellation_date - subscription.subscription_start_date
    ).dt.days.astype("Int64")
    support = sheets["db_support"].drop(columns=["col_1", "comment"]).copy()
    support.insert(0, "ticket_id", range(1, len(support) + 1))
    support["escalated"] = support.escalations.map({"Y": 1, "N": 0}).astype(int)

    if not customer.customerid.is_unique or not subscription.customerid.is_unique:
        raise ValueError("Customer and subscription tables must be unique by customerid.")
    if set(customer.customerid) != set(subscription.customerid):
        raise ValueError("Customer and subscription keys must match.")
    if not support.customerid.isin(customer.customerid).all():
        raise ValueError("Support contains unknown customer IDs.")
    ticket_dates = support.merge(subscription, on="customerid", validate="many_to_one")
    checks = {
        "renewals_before_start": int((subscription.renewal_date < subscription.subscription_start_date).sum()),
        "cancellations_before_start": int(subscription.tenure_at_cancellation_days.lt(0).sum()),
        "tickets_before_start": int((ticket_dates.complaint_date < ticket_dates.subscription_start_date).sum()),
        "tickets_after_cancellation": int((ticket_dates.complaint_date > ticket_dates.cancellation_date).sum()),
    }
    if any(checks.values()):
        raise ValueError(f"Unexpected date order: {checks}")
    ticket_rollup = support.groupby("customerid", as_index=False).agg(
        ticket_count=("ticket_id", "count"),
        escalation_count=("escalated", "sum"),
        avg_ticket_csat=("csat_score", "mean"),
    )
    fact = customer.merge(subscription, on="customerid", validate="one_to_one")
    fact = fact.merge(ticket_rollup, on="customerid", how="left", validate="one_to_one")
    for column in ("ticket_count", "escalation_count"):
        fact[column] = fact[column].fillna(0).astype(int)
    fact["support_contact"] = fact.ticket_count.gt(0).map({True: "Contacted support", False: "No ticket recorded"})
    assert len(fact) == len(customer) and fact.ticket_count.sum() == len(support)
    tables = {"customers": customer, "subscriptions": subscription,
              "support_tickets": support, "customer_analysis": fact}
    exports = {}
    for name, frame in tables.items():
        exports[name] = frame.copy()
        for column in frame.select_dtypes(include=["datetime"]).columns:
            exports[name][column] = frame[column].dt.strftime("%Y-%m-%d")
        exports[name].to_csv(folders["data"] / f"{name}.csv", index=False)

    kpis = {
        "customers": len(fact), "churned_customers": int(fact.churned.sum()),
        "without_recorded_cancellation": int(fact.churned.eq(0).sum()),
        "observed_churn_rate": float(fact.churned.mean()),
        "avg_monthly_charge": round(float(fact.monthly_charges.mean()), 2),
        "median_monthly_charge": float(fact.monthly_charges.median()),
        "avg_cltv": round(float(fact.cltv.mean()), 2),
        "support_tickets": len(support), "customers_with_support": support.customerid.nunique(),
        "escalated_tickets": int(support.escalated.sum()),
        "avg_ticket_csat": round(float(support.csat_score.mean()), 2),
        **checks,
    }
    (folders["results"] / "kpis.json").write_text(json.dumps(kpis, indent=2), encoding="utf-8")
    make_charts(fact, folders)
    run_sql(exports, folders, kpis)
    print(json.dumps(kpis, indent=2))


def make_charts(fact, folders):
    sns.set_theme(style="whitegrid", palette=["#18596C"])
    for column, title in [
        ("plan_type", "Observed churn by plan"),
        ("contract_type", "Observed churn by contract"),
        ("support_contact", "Observed churn by support contact"),
    ]:
        summary = fact.groupby(column, as_index=False).agg(
            customers=("churned", "size"), cancellations=("churned", "sum")
        )
        summary["churn_pct"] = 100 * summary.cancellations / summary.customers
        summary = summary.sort_values("churn_pct", ascending=False)
        summary.to_csv(folders["results"] / f"by_{column}.csv", index=False)
        fig, ax = plt.subplots(figsize=(8, 3.6), layout="constrained")
        sns.barplot(data=summary, x="churn_pct", y=column, ax=ax, color="#18596C")
        ax.bar_label(ax.containers[0], labels=[
            f"{row.churn_pct:.1f}% ({row.cancellations}/{row.customers})"
            for row in summary.itertuples()
        ], padding=4)
        ax.set(xlim=(0, 100), xlabel="Customers with recorded cancellation (%)", ylabel="", title=title)
        fig.savefig(folders["charts"] / f"{column}.png", dpi=160)
        plt.close(fig)
    reasons = fact.loc[fact.churned.eq(1), "cancellation_reason"].fillna("Unknown").value_counts()
    reasons.rename("cancellations").to_csv(folders["results"] / "cancellation_reasons.csv")
    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    sns.barplot(x=reasons.values, y=reasons.index, color="#18596C", ax=ax)
    ax.bar_label(ax.containers[0], padding=4)
    ax.set(xlim=(0, reasons.max() + 1), xlabel="Recorded cancellations", title="Why customers cancelled")
    fig.savefig(folders["charts"] / "cancellation_reasons.png", dpi=160)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    sns.histplot(data=fact, x="monthly_charges", bins=12, ax=ax, color="#18596C")
    ax.set(xlabel="Monthly charge (currency unspecified)", ylabel="Customers", title="Monthly charge distribution")
    fig.savefig(folders["charts"] / "monthly_charges.png", dpi=160)
    plt.close(fig)


def run_sql(exports, folders, kpis):
    query_text = (ROOT / "queries.sql").read_text(encoding="utf-8")
    queries = [query.strip() for query in query_text.split(";") if query.strip()]
    assert len(queries) == 15
    with sqlite3.connect(ROOT / "customer_churn.db") as connection:
        for name, frame in exports.items():
            frame.to_sql(name, connection, if_exists="replace", index=False)
        connection.executescript("""
            CREATE UNIQUE INDEX idx_customer ON customers(customerid);
            CREATE UNIQUE INDEX idx_subscription ON subscriptions(customerid);
            CREATE UNIQUE INDEX idx_analysis ON customer_analysis(customerid);
            CREATE UNIQUE INDEX idx_ticket ON support_tickets(ticket_id);
            CREATE INDEX idx_ticket_customer ON support_tickets(customerid);
        """)
        for number, query in enumerate(queries, start=1):
            output = pd.read_sql_query(query, connection)
            output.to_csv(folders["sql_results"] / f"query_{number:02}.csv", index=False)
            if number == 1:
                row = output.iloc[0]
                for key in ("customers", "churned_customers", "without_recorded_cancellation",
                            "avg_monthly_charge", "avg_cltv"):
                    assert row[key] == kpis[key], key
                assert abs(row.churn_pct / 100 - kpis["observed_churn_rate"]) < 0.00005
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    print(f"Verified all 15 queries with SQLite {sqlite3.sqlite_version}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path, help="Path to customer_churn.xlsx")
    build(parser.parse_args().workbook)
