-- Sales performance by city (city of the property sold).
WITH ranked AS (
    SELECT city, state, sale_price,
           ROW_NUMBER() OVER (PARTITION BY city, state ORDER BY sale_price) AS rn,
           COUNT(*)     OVER (PARTITION BY city, state)                     AS cnt
    FROM v_transactions_enriched
),
med AS (SELECT city, state, AVG(sale_price) AS median_sale_price FROM ranked WHERE rn IN ((cnt+1)/2, (cnt+2)/2) GROUP BY city, state),
sales AS (
    SELECT city, state, COUNT(*) AS transactions, SUM(sale_price) AS total_sales_value, AVG(sale_price) AS avg_sale_price,
           COUNT(DISTINCT property_id) AS properties_sold
    FROM v_transactions_enriched GROUP BY city, state
),
props AS (SELECT city, state, COUNT(*) AS properties_listed FROM properties GROUP BY city, state)
SELECT s.city, s.state, p.properties_listed, s.properties_sold, s.transactions,
       ROUND(s.total_sales_value, 2) AS total_sales_value,
       ROUND(100.0 * s.total_sales_value / SUM(s.total_sales_value) OVER (), 2) AS share_of_sales_value_pct,
       ROUND(s.avg_sale_price, 2) AS avg_sale_price, ROUND(m.median_sale_price, 2) AS median_sale_price
FROM sales s JOIN med m USING (city, state) JOIN props p USING (city, state)
ORDER BY s.total_sales_value DESC;
