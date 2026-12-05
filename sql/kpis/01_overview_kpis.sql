-- Headline KPIs (one row). Median uses the portable "middle row(s)" pattern because SQLite has no MEDIAN().
-- "total_sales_value" is the sum of sale_price; the data has no commission field, so agency revenue is NOT computed.
SELECT
    (SELECT COUNT(*) FROM properties)                                            AS total_properties,
    (SELECT COUNT(DISTINCT property_id) FROM transactions)                       AS properties_with_sales,
    (SELECT COUNT(*) FROM transactions)                                          AS total_transactions,
    (SELECT ROUND(SUM(sale_price), 2) FROM transactions)                         AS total_sales_value,
    (SELECT ROUND(AVG(sale_price), 2) FROM transactions)                         AS avg_sale_price,
    (SELECT ROUND(AVG(x), 2) FROM (
        SELECT sale_price AS x FROM transactions ORDER BY sale_price
        LIMIT 2 - (SELECT COUNT(*) FROM transactions) % 2
        OFFSET (SELECT (COUNT(*) - 1) / 2 FROM transactions)))                   AS median_sale_price,
    (SELECT ROUND(MIN(sale_price), 2) FROM transactions)                         AS min_sale_price,
    (SELECT ROUND(MAX(sale_price), 2) FROM transactions)                         AS max_sale_price,
    (SELECT ROUND(AVG(price), 2) FROM properties)                                AS avg_property_price,
    (SELECT ROUND(AVG(x), 2) FROM (
        SELECT price AS x FROM properties ORDER BY price
        LIMIT 2 - (SELECT COUNT(*) FROM properties) % 2
        OFFSET (SELECT (COUNT(*) - 1) / 2 FROM properties)))                     AS median_property_price,
    (SELECT COUNT(*) FROM clients)                                               AS total_clients,
    (SELECT COUNT(DISTINCT client_id) FROM transactions)                         AS clients_with_transactions,
    (SELECT COUNT(*) FROM agents)                                                AS total_agents,
    (SELECT COUNT(DISTINCT agent_id) FROM transactions)                          AS agents_with_transactions,
    (SELECT COUNT(*) FROM offers)                                                AS total_offers,
    (SELECT COUNT(*) FROM offers WHERE status = 'accepted')                      AS accepted_offers,
    (SELECT ROUND(100.0 * SUM(status = 'accepted') / COUNT(*), 2) FROM offers)   AS offer_acceptance_rate_pct,
    (SELECT ROUND(100.0 * SUM(status = 'accepted')
                  / SUM(status IN ('accepted', 'rejected')), 2) FROM offers)     AS offer_acceptance_rate_decided_pct,
    (SELECT MIN(transaction_date) FROM transactions)                             AS first_transaction_date,
    (SELECT MAX(transaction_date) FROM transactions)                             AS last_transaction_date;
