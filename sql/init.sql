CREATE TABLE IF NOT EXISTS gold_monthly_revenue (
    year_month   VARCHAR(7),
    region       VARCHAR(100),
    revenue      NUMERIC(14, 2),
    order_count  INTEGER,
    PRIMARY KEY (year_month, region)
);

CREATE TABLE IF NOT EXISTS gold_top_products (
    product_id     VARCHAR(50),
    product_name   VARCHAR(255),
    total_quantity INTEGER,
    total_revenue  NUMERIC(14, 2),
    PRIMARY KEY (product_id)
);

CREATE TABLE IF NOT EXISTS gold_order_facts (
    order_id     VARCHAR(20),
    customer_id  INTEGER,
    region       VARCHAR(100),
    product_id   VARCHAR(50),
    product_name VARCHAR(255),
    order_date   DATE,
    quantity     INTEGER,
    unit_price   NUMERIC(10, 2),
    revenue      NUMERIC(14, 2)
);
