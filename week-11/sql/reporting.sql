BEGIN;
CREATE TABLE IF NOT EXISTS public.order_lines (
 line_id integer PRIMARY KEY, order_key integer NOT NULL, customer_key integer NOT NULL,
 ordered_on date NOT NULL, region text NOT NULL, category text NOT NULL,
 sub_category text NOT NULL, segment text NOT NULL, sales numeric NOT NULL,
 profit numeric NOT NULL, discount numeric NOT NULL CHECK(discount BETWEEN 0 AND 1),
 quantity integer NOT NULL CHECK(quantity > 0)
);
TRUNCATE public.order_lines;
COPY public.order_lines FROM STDIN WITH (FORMAT csv);
-- LOAD_ROWS
\.
CREATE OR REPLACE VIEW public.retail_performance AS
SELECT *, EXTRACT(YEAR FROM ordered_on)::integer AS order_year,
       -LEAST(profit,0) AS gross_loss,
       CASE WHEN discount=0 THEN 'No discount' WHEN discount<=0.2 THEN 'Up to 20%' ELSE 'Over 20%' END AS discount_band
FROM public.order_lines;
REVOKE ALL ON public.order_lines FROM PUBLIC, analyst;
GRANT USAGE ON SCHEMA public TO analyst;
GRANT SELECT ON public.retail_performance TO analyst;
COMMIT;
