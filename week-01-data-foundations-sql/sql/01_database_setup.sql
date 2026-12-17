-- ============================================================
-- Cynaris Solutions Internship
-- Week 1: Data Foundations & SQL
-- Task: W1D1T1 - SQL Environment and Dataset Verification
-- Database: SQLite
-- ============================================================

-- 1. Verify database integrity.
PRAGMA integrity_check;

-- 2. List available database tables.
SELECT name AS table_name
FROM sqlite_master
WHERE type = 'table'
ORDER BY name;

-- 3. Inspect the Superstore table schema.
PRAGMA table_info(order_items);

-- 4. Retrieve Superstore records.
SELECT *
FROM order_items;

-- 5. Verify the imported record count.
SELECT COUNT(*) AS total_records
FROM order_items;

-- 6. Validate core business metrics.
SELECT
    COUNT(*) AS total_order_lines,
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(DISTINCT customer_id) AS total_customers,
    COUNT(DISTINCT product_id) AS total_products,
    SUM(quantity) AS total_units_sold,
    ROUND(SUM(sales), 2) AS total_revenue,
    ROUND(SUM(profit), 2) AS total_profit
FROM order_items;

-- 7. Verify row identifier uniqueness.
SELECT
    COUNT(*) AS total_records,
    COUNT(DISTINCT row_id) AS unique_row_ids,
    COUNT(*) - COUNT(DISTINCT row_id) AS duplicate_row_ids
FROM order_items;

-- 8. Verify the available date range.
SELECT
    MIN(order_date) AS earliest_order_date,
    MAX(order_date) AS latest_order_date
FROM order_items;
-- 9. Inspect the Nifty 500 table schema.
PRAGMA table_info(nse500_companies);

-- 10. Retrieve all Nifty 500 companies.
SELECT *
FROM nse500_companies;

-- 11. Verify the Nifty 500 record count.
SELECT COUNT(*) AS total_companies
FROM nse500_companies;

-- 12. Verify unique symbols and ISIN codes.
SELECT
    COUNT(*) AS total_companies,
    COUNT(DISTINCT symbol) AS unique_symbols,
    COUNT(DISTINCT isin_code) AS unique_isin_codes
FROM nse500_companies;

-- 13. Analyze company distribution by industry.
SELECT
    industry,
    COUNT(*) AS company_count
FROM nse500_companies
GROUP BY industry
ORDER BY company_count DESC, industry;

-- 14. Verify both dataset row counts.
SELECT
    'Superstore' AS dataset,
    COUNT(*) AS total_records
FROM order_items

UNION ALL

SELECT
    'Nifty 500' AS dataset,
    COUNT(*) AS total_records
FROM nse500_companies;