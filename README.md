# Customer Churn Analysis using Python, SQL, and Power BI

This portfolio project analyzes recorded subscription cancellations and their association with plan, contract, and customer support activity. It uses a supplied Excel workbook with three related sheets and 21 customers.

## Key findings

| Business metric | Value |
|---|---:|
| Customers | 21 |
| Customers with recorded cancellation | 6 |
| Customers without recorded cancellation | 15 |
| Observed churn proportion | 28.57% |
| Mean monthly charge | 18.85 |
| Median monthly charge | 13.99 |
| Mean recorded CLTV | 823.52 |
| Support tickets | 9 across 7 customers |
| Escalated tickets | 5 of 9 (55.56%) |
| Mean recorded CSAT per ticket | 40.56 |

- **Contract:** Monthly had 5 of 9 cancellations (55.56%). Annual had 1 of 12 (8.33%).
- **Plan:** Basic had 3 of 5 cancellations (60%). Standard had 2 of 9 (22.22%). Premium had 1 of 7 (14.29%).
- **Support:** Six of seven customers with a recorded ticket cancelled (85.71%). Zero of the 14 customers without a recorded ticket cancelled. Review the support and cancellation timelines before drawing any conclusions about drivers.
- **Cancellation reasons:** Two of six cancelled customers reported switching to a competitor. Four other reasons appeared once each.
- **Charges:** The 92.99 observation was retained because the workbook provides no basis for correcting it. The median of 13.99 describes the center with less sensitivity to that observation.

![Observed churn by contract](charts/contract_type.png)

## Power BI report previews

The report has two pages with contract-type slicers.

![Churn Overview](churn_overview.png)

![Support Analysis](support_analysis.png)

## Data model

| Workbook sheet | Rows × columns | Grain | Relationship via customerid |
|---|---:|---|---|
| db_customer | 21 × 8 | One row per customer | 1:1 with subscriptions |
| db_subscription | 21 × 11 | One recorded subscription per customer | 1:1 with customers |
| db_support | 9 × 6 | One recorded ticket per row | 0 to many tickets per customer |

All subscription and support keys matched a customer. Two customers had two tickets each and the workbook contained zero exact duplicate rows. See [source schema](results/source_schema.csv) for all 25 fields, their original inferred types, missing counts and non-null cardinality.

## Workflow

1. **Inspect.** Record shapes, nulls, inferred types and key counts before cleaning.
2. **Clean.** Trim text, normalize gender and referral labels, parse date fields, mark three missing countries as Unknown, and retain null cancellation dates. Remove fully blank pincode and col_1. Exclude names, birth dates and free-text support comments from exports. Retain the sparse interests field without using it for conclusions.
3. **Model.** Keep the ticket grain in its own table. Derive a ticket row ID, a 0/1 escalation flag, a recorded-cancellation flag and tenure in days at cancellation. Left join customer-level ticket counts, escalations and mean ticket CSAT to the one-row-per-customer analysis table. Missing ticket counts become zero and CSAT stays blank for customers with zero tickets.
4. **Analyze.** Plot plan, contract, support contact, cancellation reasons and monthly charge distribution. Include group counts beside the rates.
5. **Validate.** Check key coverage, date ordering and ticket totals. Run 15 queries and cross-check core SQL KPIs against Pandas. Run SQLite integrity check.
6. **Design.** Load the clean customer analysis and support CSVs into Power BI. Build the Churn Overview and Support Analysis pages using the supplied DAX and visual specification.

## Reproduce locally

Use Python 3.12 and place the original workbook next to the script, or pass its full path.

```bash
python -m pip install -r requirements.txt
python build_project.py customer_churn.xlsx
```

| File or folder | What it contains |
|---|---|
| build_project.py | Reproducible Pandas, charts and SQLite pipeline |
| queries.sql | 15 numbered queries covering aggregations, JOINs, subqueries, CTEs and window functions |
| customer_churn.db (generated) | SQLite database with indexed customer and ticket keys |
| data/ (generated) | Four clean, analysis-ready CSVs |
| results/ | Schema audit, KPI JSON and EDA summaries |
| charts/ | Five chart PNGs |
| sql_results/ (generated) | Output of every SQL query |
| POWER_BI.md | Data import, DAX, layout and acceptance checks |
| INTERVIEW_GUIDE.md | Hinglish walkthrough and interview Q&A |

## Interpretation and publication

Observed churn is the share of these workbook customers with a recorded cancellation date. This snapshot does not establish a monthly churn denominator, exposure period, or live subscription status. The cancellation timeline shows event counts. The sample is small and the segment differences are descriptive. The workbook does not specify currency, a CSAT scale, or how CLTV and churn score were produced. Those supplied values are used as recorded. No prediction model is part of this project.

The original workbook is needed to reproduce the analysis locally. The workbook, generated row-level outputs, and Power BI report are kept private.
