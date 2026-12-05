-- How many purchases each registered client appears in (clients with 0 purchases included).
WITH per_client AS (
    SELECT c.client_id, COUNT(t.transaction_id) AS txns, COALESCE(SUM(t.sale_price), 0) AS value
    FROM clients c LEFT JOIN transactions t ON t.client_id = c.client_id GROUP BY c.client_id
)
SELECT CASE WHEN txns = 0 THEN '0'
            WHEN txns = 1 THEN '1'
            WHEN txns <= 5 THEN '2-5'
            WHEN txns <= 10 THEN '6-10'
            WHEN txns <= 20 THEN '11-20'
            ELSE '21+' END AS transactions_per_client,
       MIN(txns) AS sort_key,
       COUNT(*) AS clients,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_of_clients_pct,
       ROUND(SUM(value), 2) AS total_sales_value
FROM per_client GROUP BY 1 ORDER BY sort_key;
