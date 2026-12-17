-- W1D2T2: Product x Region x Time Analytics Cube

-- 1. Create a continuous date dimension.
CREATE OR REPLACE TABLE dim_date AS
SELECT
    CAST(calendar_date AS DATE) AS date_key,
    EXTRACT(YEAR FROM calendar_date) AS sales_year,
    EXTRACT(QUARTER FROM calendar_date) AS sales_quarter,
    EXTRACT(MONTH FROM calendar_date) AS sales_month,
    CAST(
        DATE_TRUNC('month', calendar_date) AS DATE
    ) AS month_start
FROM GENERATE_SERIES(
    (SELECT MIN(order_date) FROM order_items),
    (SELECT MAX(order_date) FROM order_items),
    INTERVAL '1 day'
) AS dates(calendar_date);

-- 2. Multi-table business analytics.
CREATE OR REPLACE VIEW vw_product_region_monthly AS
SELECT
    p.product_id,
    p.product_name,
    p.category,
    p.sub_category,
    r.region,
    d.month_start,
    COUNT(s.row_id) AS transaction_count,
    SUM(s.quantity) AS units_sold,
    SUM(s.sales) AS revenue,
    SUM(s.profit) AS profit
FROM order_items AS s
INNER JOIN dim_product AS p
    ON s.product_id = p.product_id
INNER JOIN dim_region AS r
    ON s.region = r.region
INNER JOIN dim_date AS d
    ON CAST(s.order_date AS DATE) = d.date_key
GROUP BY
    p.product_id,
    p.product_name,
    p.category,
    p.sub_category,
    r.region,
    d.month_start;

-- 3. Complete product-region-month grid.
CREATE OR REPLACE VIEW vw_complete_analytics_cube AS
WITH months AS (
    SELECT DISTINCT month_start
    FROM dim_date
)
SELECT
    p.product_id,
    p.product_name,
    p.category,
    p.sub_category,
    r.region,
    m.month_start,
    COALESCE(a.transaction_count, 0) AS transaction_count,
    COALESCE(a.units_sold, 0) AS units_sold,
    COALESCE(a.revenue, 0) AS revenue,
    COALESCE(a.profit, 0) AS profit
FROM dim_product AS p
CROSS JOIN dim_region AS r
CROSS JOIN months AS m
LEFT JOIN vw_product_region_monthly AS a
    ON p.product_id = a.product_id
    AND r.region = a.region
    AND m.month_start = a.month_start;

-- 4. Verify cube totals.
SELECT
    COUNT(*) AS cube_rows,
    SUM(transaction_count) AS transactions,
    SUM(units_sold) AS units_sold,
    ROUND(SUM(revenue), 2) AS revenue,
    ROUND(SUM(profit), 2) AS profit
FROM vw_complete_analytics_cube;

-- 5. Preview the analytics cube.
SELECT *
FROM vw_complete_analytics_cube
ORDER BY product_id, region, month_start
LIMIT 100;