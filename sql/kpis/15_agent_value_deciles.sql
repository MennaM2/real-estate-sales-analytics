-- Concentration of sales value across agents who closed at least one sale: agents split into 10 equal groups
-- (decile 1 = highest-value agents).
WITH per_agent AS (
    SELECT agent_id, COUNT(*) AS txns, SUM(sale_price) AS value FROM transactions GROUP BY agent_id
),
bucketed AS (SELECT *, NTILE(10) OVER (ORDER BY value DESC) AS decile FROM per_agent)
SELECT decile,
       COUNT(*)                                   AS agents,
       SUM(txns)                                  AS transactions,
       ROUND(SUM(value), 2)                       AS total_sales_value,
       ROUND(100.0 * SUM(value) / SUM(SUM(value)) OVER (), 2) AS share_of_sales_value_pct,
       ROUND(100.0 * SUM(SUM(value)) OVER (ORDER BY decile) / SUM(SUM(value)) OVER (), 2) AS cumulative_share_pct
FROM bucketed GROUP BY decile ORDER BY decile;
