-- Top agents by sales value. Parameter :min_txns hides agents with very few sales.
-- Agent attribution comes only from transactions.agent_id (valid for 100% of sales). Agencies are NOT used.
SELECT a.agent_id, a.agent_name, a.txn_count AS transactions,
       ROUND(a.total_sales_value, 2) AS total_sales_value,
       ROUND(a.avg_sale_price, 2)    AS avg_sale_price,
       ROUND(100.0 * a.total_sales_value / (SELECT SUM(sale_price) FROM transactions), 3) AS share_of_total_sales_value_pct,
       RANK() OVER (ORDER BY a.total_sales_value DESC) AS value_rank
FROM v_agent_activity a
WHERE a.txn_count >= :min_txns
ORDER BY a.total_sales_value DESC
LIMIT 100;
