-- ============================================================
-- CYNARIS SOLUTIONS INTERNSHIP
-- Week 1 | Day 3 | Task 2
-- Advanced SQL Window Functions
-- ============================================================

-- 1. Product revenue rankings by region
-- Fixed-point aggregation prevents floating-point ranking errors.

CREATE OR REPLACE VIEW vw_product_ranks AS
WITH product_revenue AS (
    SELECT
        region,
        product_id,
        SUM(CAST(sales AS DECIMAL(18, 4))) AS revenue
    FROM order_items
    GROUP BY region, product_id
)
SELECT
    region,
    product_id,
    revenue,
    ROW_NUMBER() OVER (
        PARTITION BY region
        ORDER BY revenue DESC, product_id ASC
    ) AS row_num,
    RANK() OVER (
        PARTITION BY region
        ORDER BY revenue DESC
    ) AS revenue_rank,
    DENSE_RANK() OVER (
        PARTITION BY region
        ORDER BY revenue DESC
    ) AS dense_rank
FROM product_revenue;


-- 2. Daily running revenue and seven-day moving average
-- The date spine includes days without sales.

CREATE OR REPLACE VIEW vw_daily_windows AS
WITH daily AS (
    SELECT
        CAST(order_date AS DATE) AS date_key,
        SUM(sales) AS revenue
    FROM order_items
    GROUP BY 1
),
spine AS (
    SELECT
        d.date_key,
        COALESCE(a.revenue, 0) AS revenue
    FROM dim_date AS d
    LEFT JOIN daily AS a USING (date_key)
)
SELECT
    date_key,
    revenue,
    SUM(revenue) OVER (
        ORDER BY date_key
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_revenue,
    AVG(revenue) OVER (
        ORDER BY date_key
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ) AS moving_avg_7d
FROM spine;


-- 3. Product revenue quartiles
-- Product ID provides deterministic ordering for revenue ties.

CREATE OR REPLACE VIEW vw_revenue_quartiles AS
WITH product_revenue AS (
    SELECT
        product_id,
        SUM(CAST(sales AS DECIMAL(18, 4))) AS revenue
    FROM order_items
    GROUP BY product_id
)
SELECT
    product_id,
    revenue,
    NTILE(4) OVER (
        ORDER BY revenue DESC, product_id ASC
    ) AS revenue_quartile
FROM product_revenue;


-- ============================================================
-- EXECUTE ANALYTICAL VIEWS
-- ============================================================

SELECT * FROM vw_product_ranks;
SELECT * FROM vw_daily_windows;
SELECT * FROM vw_revenue_quartiles;