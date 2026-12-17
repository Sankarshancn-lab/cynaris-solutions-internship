CREATE OR REPLACE VIEW vw_kpi_region AS SELECT region, SUM(sales) revenue, AVG(sales) avg_line_sales, COUNT(*) line_count, COUNT(DISTINCT order_id) orders FROM order_items GROUP BY region;
CREATE OR REPLACE VIEW vw_top_products AS SELECT product_id, SUM(quantity) units FROM order_items GROUP BY product_id ORDER BY units DESC, product_id LIMIT 10;
-- Low revenue means below the mean segment revenue.
CREATE OR REPLACE VIEW vw_low_segments AS SELECT segment, SUM(sales) revenue FROM order_items GROUP BY segment HAVING SUM(sales) < (SELECT AVG(revenue) FROM (SELECT SUM(sales) revenue FROM order_items GROUP BY segment) t);
CREATE OR REPLACE VIEW vw_kpi_monthly AS SELECT * FROM vw_monthly_revenue;
SELECT * FROM vw_kpi_region; SELECT * FROM vw_top_products; SELECT * FROM vw_low_segments; SELECT * FROM vw_kpi_monthly;
