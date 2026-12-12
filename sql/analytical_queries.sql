-- Total sales revenue
SELECT SUM(revenue) AS total_revenue
FROM analytics_dw.fact_sales;

-- Top selling products by quantity
SELECT
    p.product_name,
    SUM(f.quantity) AS total_units_sold,
    SUM(f.revenue) AS total_revenue
FROM analytics_dw.fact_sales AS f
JOIN analytics_dw.products_dim AS p
    ON f.product_id = p.product_id
GROUP BY p.product_name
ORDER BY total_units_sold DESC, total_revenue DESC
LIMIT 10;

-- Monthly revenue trend
SELECT
    d.year,
    d.month,
    d.month_name,
    SUM(f.revenue) AS monthly_revenue
FROM analytics_dw.fact_sales AS f
JOIN analytics_dw.date_dim AS d
    ON f.date = d.date
GROUP BY d.year, d.month, d.month_name
ORDER BY d.year, d.month;

-- Most active customers by order count
SELECT
    c.customer_id,
    c.name,
    COUNT(DISTINCT f.order_id) AS total_orders,
    SUM(f.revenue) AS total_spend
FROM analytics_dw.fact_sales AS f
JOIN analytics_dw.customers_dim AS c
    ON f.customer_id = c.customer_id
GROUP BY c.customer_id, c.name
ORDER BY total_orders DESC, total_spend DESC
LIMIT 10;

-- Category-wise sales performance
SELECT
    p.category,
    SUM(f.quantity) AS total_units_sold,
    SUM(f.revenue) AS total_revenue
FROM analytics_dw.fact_sales AS f
JOIN analytics_dw.products_dim AS p
    ON f.product_id = p.product_id
GROUP BY p.category
ORDER BY total_revenue DESC;

-- Next 30-day predicted revenue
SELECT
    SUM(predicted_revenue) AS predicted_next_30_day_revenue
FROM analytics_dw.revenue_forecast;

-- Next 30-day predicted orders
SELECT
    SUM(predicted_orders) AS predicted_next_30_day_orders
FROM analytics_dw.order_forecast;

-- Predicted category performance
SELECT
    category,
    predicted_revenue,
    predicted_quantity
FROM analytics_dw.category_forecast
ORDER BY predicted_revenue DESC;

-- Predicted product demand
SELECT
    product_name,
    predicted_quantity,
    predicted_revenue
FROM analytics_dw.product_forecast
ORDER BY predicted_quantity DESC, predicted_revenue DESC;
