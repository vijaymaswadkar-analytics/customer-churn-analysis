# Power BI dashboard design

## Import and model

1. In Power BI Desktop, import `data/customer_analysis.csv` and `data/support_tickets.csv` as separate tables through **Get data → Text/CSV**. Name them `customer_analysis` and `support_tickets`.
2. Set customerid to **Text** in both tables. Set churned, ticket_id, escalated, ticket_count, escalation_count, csat_score, cltv and churn_score to **Whole number** where present. Set monthly_charges and avg_ticket_csat to **Decimal number**. Set the four date columns across the tables to **Date**. Keep missing dates and CSAT values blank.
3. Create a one-to-many relationship from customer_analysis[customerid] to support_tickets[customerid], single direction towards tickets. The other two CSVs are available for separate inspection. A customer-level analysis table makes rate denominators straightforward.

## Measures

Create each line as a separate measure. Format Churn Rate and Escalation Rate as percentages. Use two decimal places for charge, CLTV and CSAT, without a currency symbol.

```dax
Customers = DISTINCTCOUNT(customer_analysis[customerid])
Churned Customers = COALESCE(SUM(customer_analysis[churned]), 0)
No Recorded Cancellation = [Customers] - [Churned Customers]
Churn Rate = DIVIDE([Churned Customers], [Customers])
Average Monthly Charge = AVERAGE(customer_analysis[monthly_charges])
Median Monthly Charge = MEDIAN(customer_analysis[monthly_charges])
Average Recorded CLTV = AVERAGE(customer_analysis[cltv])
Tickets = COUNTROWS(support_tickets)
Customers With Tickets = DISTINCTCOUNT(support_tickets[customerid])
Escalations = COALESCE(SUM(support_tickets[escalated]), 0)
Escalation Rate = DIVIDE([Escalations], [Tickets])
Average Ticket CSAT = AVERAGE(support_tickets[csat_score])
```

For an event chart, add this calculated column to customer_analysis, set its type to Date, and use it directly on the visual axis.

```dax
Cancellation Month =
VAR CancelDate = customer_analysis[cancellation_date]
RETURN
    IF(ISBLANK(CancelDate), BLANK(), DATE(YEAR(CancelDate), MONTH(CancelDate), 1))
```

## Page 1 layout — Churn overview

| Position | Visual | Fields and measures |
|---|---|---|
| Top | Cards | Customers, Churned Customers, Churn Rate, Average Monthly Charge |
| Left rail | Slicers | plan_type, contract_type, subscription_type |
| Middle left | Horizontal bar | contract_type, Churn Rate |
| Middle right | Horizontal bar | plan_type, Churn Rate |
| Bottom left | Horizontal bar | cancellation_reason, Churned Customers, visual filter churned = 1 |
| Bottom right | Column | Cancellation Month, Churned Customers, visual filter churned = 1 |

Use Customers and Churned Customers as tooltips on the rate charts. Label the event chart **Recorded cancellations by month** and sort dates ascending. Observed event months can be shown as discrete categories. Use a separate calendar if you later need to show all months, including zero-event months.

## Page 2 layout — Support and churn

| Position | Visual | Fields and measures |
|---|---|---|
| Top | Cards | Tickets, Customers With Tickets, Escalation Rate, Average Ticket CSAT |
| Middle left | Horizontal bar | support_contact, Churn Rate, with Customers and Churned Customers as tooltips |
| Middle right | Column | support_tickets[escalations], Tickets |
| Bottom | Matrix | contract_type rows, support_contact columns, Customers and Churned Customers values |

Use white backgrounds, dark navy labels and teal bars. Use a shared 0–100% axis on the churn rate charts. Keep cancellation date filters at the event visual level so the Overview cards retain customers with blank dates. Keep support date fields out of customer churn denominators. Support filters apply directly to ticket metrics.

## Verify after building

- Unfiltered Overview shows 21 customers, 6 recorded cancellations and 28.57%.
- Selecting Monthly on Overview shows 9 customers, 5 cancellations and 55.56%.
- Unfiltered Support shows 9 tickets, 7 customers with tickets, 55.56% escalation rate and 40.56 average ticket CSAT.
- The five cancellation-event bars sum to 6.
- Average Ticket CSAT averages the 9 tickets directly, because averaging per-customer means weights customers equally and can produce a different result.

The project includes a Power BI build specification. A PBIX file and DAX runtime execution require a Power BI authoring environment.
