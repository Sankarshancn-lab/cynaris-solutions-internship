-- W1D2T1: Business Dimension JOINs

-- 1. Create a product dimension.
CREATE OR REPLACE TABLE dim_product AS
SELECT
    product_id,
    MIN(product_name) AS product_name,
    MIN(category) AS category,
    MIN(sub_category) AS sub_category
FROM order_items
GROUP BY product_id;

-- 2. Create a region dimension.
CREATE OR REPLACE TABLE dim_region AS
SELECT DISTINCT region
FROM order_items;

-- 3. INNER JOIN sales and product dimension.
CREATE OR REPLACE VIEW vw_sales_product AS
SELECT
    s.row_id,
    s.order_id,
    s.order_date,
    s.product_id,
    p.product_name,
    p.category,
    p.sub_category,
    s.region,
    s.sales,
    s.quantity,
    s.profit
FROM order_items AS s
INNER JOIN dim_product AS p
    ON s.product_id = p.product_id;

-- 4. LEFT JOIN to retain all regions.
CREATE OR REPLACE VIEW vw_region_performance AS
SELECT
    r.region,
    COUNT(s.row_id) AS transaction_count,
    COALESCE(SUM(s.quantity), 0) AS units_sold,
    ROUND(COALESCE(SUM(s.sales), 0), 2) AS revenue,
    ROUND(COALESCE(SUM(s.profit), 0), 2) AS profit
FROM dim_region AS r
LEFT JOIN order_items AS s
    ON r.region = s.region
GROUP BY r.region;

-- 5. Verify JOIN cardinality.
SELECT
    (SELECT COUNT(*) FROM order_items) AS source_rows,
    (SELECT COUNT(*) FROM vw_sales_product) AS joined_rows,
    (
        SELECT COUNT(DISTINCT row_id)
        FROM vw_sales_product
    ) AS unique_joined_rows;

-- 6. Identify inconsistent product descriptions.
SELECT
    product_id,
    COUNT(DISTINCT product_name) AS distinct_names,
    COUNT(DISTINCT category) AS distinct_categories,
    COUNT(DISTINCT sub_category) AS distinct_subcategories
FROM order_items
GROUP BY product_id
HAVING
    COUNT(DISTINCT product_name) > 1
    OR COUNT(DISTINCT category) > 1
    OR COUNT(DISTINCT sub_category) > 1;

-- 7. Regional performance.
SELECT *
FROM vw_region_performance
ORDER BY revenue DESC;