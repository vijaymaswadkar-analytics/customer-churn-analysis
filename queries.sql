-- 01 Portfolio KPIs and observed churn proportion
SELECT COUNT(*) AS customers, SUM(churned) AS churned_customers,
       COUNT(*) - SUM(churned) AS without_recorded_cancellation,
       ROUND(100.0 * AVG(churned), 2) AS churn_pct,
       ROUND(AVG(monthly_charges), 2) AS avg_monthly_charge,
       ROUND(AVG(cltv), 2) AS avg_cltv
FROM customer_analysis;

-- 02 Churn by plan
SELECT plan_type, COUNT(*) AS customers, SUM(churned) AS cancellations,
       ROUND(100.0 * AVG(churned), 2) AS churn_pct
FROM subscriptions GROUP BY plan_type ORDER BY churn_pct DESC, plan_type;

-- 03 Churn by contract
SELECT contract_type, COUNT(*) AS customers, SUM(churned) AS cancellations,
       ROUND(100.0 * AVG(churned), 2) AS churn_pct
FROM subscriptions GROUP BY contract_type ORDER BY churn_pct DESC, contract_type;

-- 04 Churn by acquisition category
SELECT subscription_type, COUNT(*) AS customers, SUM(churned) AS cancellations,
       ROUND(100.0 * AVG(churned), 2) AS churn_pct
FROM subscriptions GROUP BY subscription_type ORDER BY churn_pct DESC, subscription_type;

-- 05 Churn by country using an INNER JOIN
SELECT c.country, COUNT(*) AS customers, SUM(s.churned) AS cancellations,
       ROUND(100.0 * AVG(s.churned), 2) AS churn_pct
FROM customers AS c JOIN subscriptions AS s ON c.customerid = s.customerid
GROUP BY c.country ORDER BY customers DESC, c.country;

-- 06 Cancellation reasons and share of recorded cancellations
SELECT COALESCE(cancellation_reason, 'Unknown') AS reason, COUNT(*) AS cancellations,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM subscriptions WHERE churned = 1), 2) AS cancellation_share_pct
FROM subscriptions WHERE churned = 1 GROUP BY reason ORDER BY cancellations DESC, reason;

-- 07 Monthly cancellation counts for months with events
SELECT substr(cancellation_date, 1, 7) AS cancellation_month, COUNT(*) AS cancellations
FROM subscriptions WHERE churned = 1 GROUP BY cancellation_month ORDER BY cancellation_month;

-- 08 Support workload by month
SELECT substr(complaint_date, 1, 7) AS complaint_month, COUNT(*) AS tickets,
       SUM(escalated) AS escalations, ROUND(AVG(csat_score), 2) AS avg_ticket_csat
FROM support_tickets GROUP BY complaint_month ORDER BY complaint_month;

-- 09 Churn by support contact after aggregating tickets
WITH tickets AS (
    SELECT customerid, COUNT(*) AS ticket_count FROM support_tickets GROUP BY customerid
)
SELECT CASE WHEN t.ticket_count IS NULL THEN 'No ticket recorded'
            ELSE 'Contacted support' END AS support_contact,
       COUNT(*) AS customers, SUM(s.churned) AS cancellations,
       ROUND(100.0 * AVG(s.churned), 2) AS churn_pct
FROM subscriptions AS s LEFT JOIN tickets AS t ON s.customerid = t.customerid
GROUP BY support_contact ORDER BY support_contact;

-- 10 Ticket detail for customers with multiple support contacts
SELECT t.customerid, t.ticket_id, t.complaint_date, t.escalated, t.csat_score
FROM support_tickets AS t
WHERE t.customerid IN (
    SELECT customerid FROM support_tickets GROUP BY customerid HAVING COUNT(*) > 1
)
ORDER BY t.customerid, t.complaint_date, t.ticket_id;

-- 11 Charge comparison by cancellation status
SELECT churned, COUNT(*) AS customers, ROUND(AVG(monthly_charges), 2) AS avg_charge,
       MIN(monthly_charges) AS min_charge, MAX(monthly_charges) AS max_charge
FROM subscriptions GROUP BY churned ORDER BY churned;

-- 12 Customers above the average recorded CLTV
SELECT customerid, plan_type, cltv, churned
FROM subscriptions WHERE cltv > (SELECT AVG(cltv) FROM subscriptions)
ORDER BY cltv DESC, customerid;

-- 13 Top three CLTV ranks per plan, including ties
WITH ranked AS (
    SELECT customerid, plan_type, cltv, churned,
           DENSE_RANK() OVER (PARTITION BY plan_type ORDER BY cltv DESC) AS cltv_rank
    FROM subscriptions
)
SELECT * FROM ranked WHERE cltv_rank <= 3 ORDER BY plan_type, cltv_rank, customerid;

-- 14 Latest ticket per support customer with deterministic tie-breaking
WITH ranked AS (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY customerid ORDER BY complaint_date DESC, ticket_id DESC
    ) AS row_num
    FROM support_tickets
)
SELECT customerid, ticket_id, complaint_date, escalated, csat_score
FROM ranked WHERE row_num = 1 ORDER BY customerid;

-- 15 Running count of recorded cancellations by event month
WITH monthly AS (
    SELECT substr(cancellation_date, 1, 7) AS cancellation_month, COUNT(*) AS cancellations
    FROM subscriptions WHERE churned = 1 GROUP BY cancellation_month
)
SELECT cancellation_month, cancellations,
       SUM(cancellations) OVER (
           ORDER BY cancellation_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS cumulative_cancellations
FROM monthly ORDER BY cancellation_month;
