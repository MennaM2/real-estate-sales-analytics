-- Sales performance by state (state of the property sold).
WITH ranked AS (
    SELECT state, sale_price,
           ROW_NUMBER() OVER (PARTITION BY state ORDER BY sale_price) AS rn,
           COUNT(*)     OVER (PARTITION BY state)                     AS cnt
    FROM v_transactions_enriched
),
med AS (SELECT state, AVG(sale_price) AS median_sale_price FROM ranked WHERE rn IN ((cnt+1)/2, (cnt+2)/2) GROUP BY state),
sales AS (
    SELECT state, COUNT(*) AS transactions, SUM(sale_price) AS total_sales_value, AVG(sale_price) AS avg_sale_price,
           COUNT(DISTINCT property_id) AS properties_sold, COUNT(DISTINCT city) AS cities
    FROM v_transactions_enriched GROUP BY state
)
SELECT s.state, s.cities, s.properties_sold, s.transactions,
       ROUND(s.total_sales_value, 2) AS total_sales_value,
       ROUND(100.0 * s.total_sales_value / SUM(s.total_sales_value) OVER (), 2) AS share_of_sales_value_pct,
       ROUND(s.avg_sale_price, 2) AS avg_sale_price, ROUND(m.median_sale_price, 2) AS median_sale_price
FROM sales s JOIN med m USING (state)
ORDER BY s.total_sales_value DESC;
