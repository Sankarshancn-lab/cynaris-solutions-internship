SELECT COUNT(*) AS line_count, COUNT(DISTINCT order_id) AS orders,
COUNT(DISTINCT customer_id) AS customers, SUM(quantity) AS units,
ROUND(SUM(sales),2) AS revenue, ROUND(SUM(profit),2) AS profit,
ROUND(SUM(sales)/NULLIF(COUNT(DISTINCT order_id),0),2) AS aov
FROM public.superstore;
