-- ============================================================
-- SUPERSTORE INTELLIGENCE
-- SQLite Business Database Schema
-- ============================================================

CREATE TABLE order_items (
    row_id INTEGER PRIMARY KEY CHECK (row_id > 0),

    order_id TEXT NOT NULL
        CHECK (length(trim(order_id)) > 0),

    order_date TEXT NOT NULL
        CHECK (
            order_date GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
            AND date(order_date, '+0 days') IS NOT NULL
            AND date(order_date, '+0 days') = order_date
        ),

    ship_date TEXT NOT NULL
        CHECK (
            ship_date GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
            AND date(ship_date, '+0 days') IS NOT NULL
            AND date(ship_date, '+0 days') = ship_date
            AND ship_date >= order_date
        ),

    ship_mode TEXT NOT NULL
        CHECK (length(trim(ship_mode)) > 0),

    customer_id TEXT NOT NULL
        CHECK (length(trim(customer_id)) > 0),

    customer_name TEXT NOT NULL
        CHECK (length(trim(customer_name)) > 0),

    segment TEXT NOT NULL
        CHECK (length(trim(segment)) > 0),

    country TEXT NOT NULL
        CHECK (length(trim(country)) > 0),

    city TEXT NOT NULL
        CHECK (length(trim(city)) > 0),

    state TEXT NOT NULL
        CHECK (length(trim(state)) > 0),

    postal_code TEXT NOT NULL
        CHECK (length(trim(postal_code)) > 0),

    region TEXT NOT NULL
        CHECK (length(trim(region)) > 0),

    product_id TEXT NOT NULL
        CHECK (length(trim(product_id)) > 0),

    category TEXT NOT NULL
        CHECK (length(trim(category)) > 0),

    sub_category TEXT NOT NULL
        CHECK (length(trim(sub_category)) > 0),

    product_name TEXT NOT NULL
        CHECK (length(trim(product_name)) > 0),

    sales REAL NOT NULL
        CHECK (sales > 0),

    quantity INTEGER NOT NULL
        CHECK (quantity > 0),

    discount REAL NOT NULL
        CHECK (discount >= 0 AND discount <= 1),

    profit REAL NOT NULL

) STRICT;


-- ============================================================
-- BUSINESS QUERY INDEXES
-- ============================================================

CREATE INDEX idx_order_items_order_id
ON order_items (order_id);

CREATE INDEX idx_order_items_order_date
ON order_items (order_date);

CREATE INDEX idx_order_items_customer_id
ON order_items (customer_id);

CREATE INDEX idx_order_items_product_id
ON order_items (product_id);

CREATE INDEX idx_order_items_region_segment
ON order_items (region, segment);

CREATE INDEX idx_order_items_category_subcategory
ON order_items (category, sub_category);