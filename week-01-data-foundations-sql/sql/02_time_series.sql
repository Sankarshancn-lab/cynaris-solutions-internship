-- W1D1T2: Advanced SQL Time-Series Revenue Analysis

-- 1. Daily revenue.
SELECT
    CAST(order_date AS DATE) AS sales_date,
    ROUND(SUM(sales), 2) AS daily_revenue
FROM order_items
GROUP BY 1
ORDER BY 1;

-- 2. Weekly revenue.
SELECT
    CAST(DATE_TRUNC('week', order_date) AS DATE) AS week_start,
    ROUND(SUM(sales), 2) AS weekly_revenue
FROM order_items
GROUP BY 1
ORDER BY 1;

-- 3. Monthly revenue using EXTRACT.
SELECT
    EXTRACT(YEAR FROM order_date) AS sales_year,
    EXTRACT(MONTH FROM order_date) AS sales_month,
    ROUND(SUM(sales), 2) AS monthly_revenue
FROM order_items
GROUP BY 1, 2
ORDER BY 1, 2;

-- 4. Persistent monthly revenue analysis view.
CREATE OR REPLACE VIEW vw_monthly_revenue AS
WITH monthly AS (
    SELECT
        CAST(DATE_TRUNC('month', order_date) AS DATE) AS month_start,
        SUM(sales) AS revenue
    FROM order_items
    GROUP BY 1
),
comparison AS (
    SELECT
        month_start,
        revenue,
        LAG(revenue) OVER (
            ORDER BY month_start
        ) AS previous_month_revenue,
        LEAD(revenue) OVER (
            ORDER BY month_start
        ) AS next_month_actual
    FROM monthly
)
SELECT
    month_start,
    EXTRACT(YEAR FROM month_start) AS sales_year,
    EXTRACT(MONTH FROM month_start) AS sales_month,
    ROUND(revenue, 2) AS monthly_revenue,
    ROUND(previous_month_revenue, 2) AS previous_month_revenue,
    ROUND(revenue - previous_month_revenue, 2) AS mom_change,
    ROUND(
        100.0 * (revenue - previous_month_revenue)
        / NULLIF(previous_month_revenue, 0),
        2
    ) AS mom_growth_pct,
    ROUND(revenue, 2) AS next_month_naive_forecast,
    ROUND(next_month_actual, 2) AS next_month_actual,
    ROUND(
        ABS(next_month_actual - revenue), 2
    ) AS forecast_absolute_error
FROM comparison;

-- 5. Retrieve the analytical view.
SELECT *
FROM vw_monthly_revenue
ORDER BY month_start;