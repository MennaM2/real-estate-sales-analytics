-- =====================================================================================
-- Analytical views. All KPI / analytics queries read from these, so join logic and
-- date derivations are defined once.
-- =====================================================================================

-- One row per sale, enriched with property, location, type and payment-method context.
CREATE VIEW v_transactions_enriched AS
SELECT
    t.transaction_id,
    t.transaction_date,
    CAST(strftime('%Y', t.transaction_date) AS INTEGER) AS sale_year,
    CAST(strftime('%m', t.transaction_date) AS INTEGER) AS sale_month,
    strftime('%Y-%m', t.transaction_date)               AS year_month,
    t.sale_price,
    t.property_id,
    t.agent_id,
    t.client_id,
    p.city,
    p.state,
    p.price          AS property_price,
    p.created_at     AS property_created_at,
    pt.type_name     AS property_type,
    pm.method_name   AS payment_method,
    t.flag_same_day_property_sale,
    t.flag_sale_before_client_created
FROM transactions t
JOIN properties      p  ON p.property_id = t.property_id
JOIN property_types  pt ON pt.property_type_id = p.property_type_id
JOIN payment_methods pm ON pm.payment_method_id = t.payment_method_id;

-- One row per offer, enriched with property context.
CREATE VIEW v_offers_enriched AS
SELECT
    o.offer_id,
    o.offer_date,
    CAST(strftime('%Y', o.offer_date) AS INTEGER) AS offer_year,
    CAST(strftime('%m', o.offer_date) AS INTEGER) AS offer_month,
    strftime('%Y-%m', o.offer_date)               AS year_month,
    o.offer_amount,
    o.status,
    o.client_id,
    o.property_id,
    p.city,
    p.state,
    p.price        AS property_price,
    pt.type_name   AS property_type,
    o.offer_amount / p.price AS offer_to_property_price_ratio,
    o.flag_offer_before_client_created
FROM offers o
JOIN properties     p  ON p.property_id = o.property_id
JOIN property_types pt ON pt.property_type_id = p.property_type_id;

-- One row per property with its activity counts.
CREATE VIEW v_property_activity AS
SELECT
    p.property_id, p.city, p.state, p.price AS property_price, pt.type_name AS property_type,
    p.created_at,
    (SELECT COUNT(*)        FROM transactions t WHERE t.property_id = p.property_id) AS txn_count,
    (SELECT SUM(sale_price) FROM transactions t WHERE t.property_id = p.property_id) AS total_sales_value,
    (SELECT COUNT(*)        FROM offers o       WHERE o.property_id = p.property_id) AS offer_count
FROM properties p
JOIN property_types pt ON pt.property_type_id = p.property_type_id;

-- One row per agent with sales activity (agent-level only; agencies are not attributed).
CREATE VIEW v_agent_activity AS
SELECT
    a.agent_id,
    a.first_name || ' ' || a.last_name AS agent_name,
    COUNT(t.transaction_id)            AS txn_count,
    COALESCE(SUM(t.sale_price), 0)     AS total_sales_value,
    AVG(t.sale_price)                  AS avg_sale_price
FROM agents a
LEFT JOIN transactions t ON t.agent_id = a.agent_id
GROUP BY a.agent_id;
