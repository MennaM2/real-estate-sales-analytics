-- Sales performance by property type (type of the property sold).
WITH ranked AS (
    SELECT property_type, sale_price,
           ROW_NUMBER() OVER (PARTITION BY property_type ORDER BY sale_price) AS rn,
           COUNT(*)     OVER (PARTITION BY property_type)                     AS cnt
    FROM v_transactions_enriched
),
med AS (SELECT property_type, AVG(sale_price) AS median_sale_price FROM ranked WHERE rn IN ((cnt+1)/2, (cnt+2)/2) GROUP BY property_type),
sales AS (
    SELECT property_type, COUNT(*) AS transactions, SUM(sale_price) AS total_sales_value, AVG(sale_price) AS avg_sale_price,
           COUNT(DISTINCT property_id) AS properties_sold
    FROM v_transactions_enriched GROUP BY property_type
),
props AS (SELECT property_type, COUNT(*) AS properties_listed, AVG(property_price) AS avg_property_price FROM v_property_activity GROUP BY property_type)
SELECT s.property_type, p.properties_listed, s.properties_sold, s.transactions,
       ROUND(s.total_sales_value, 2) AS total_sales_value,
       ROUND(100.0 * s.total_sales_value / SUM(s.total_sales_value) OVER (), 2) AS share_of_sales_value_pct,
       ROUND(s.avg_sale_price, 2) AS avg_sale_price, ROUND(m.median_sale_price, 2) AS median_sale_price,
       ROUND(p.avg_property_price, 2) AS avg_property_price
FROM sales s JOIN med m USING (property_type) JOIN props p USING (property_type)
ORDER BY s.total_sales_value DESC;
