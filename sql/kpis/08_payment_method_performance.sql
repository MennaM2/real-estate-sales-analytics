-- Sales by payment method.
WITH ranked AS (
    SELECT payment_method, sale_price,
           ROW_NUMBER() OVER (PARTITION BY payment_method ORDER BY sale_price) AS rn,
           COUNT(*)     OVER (PARTITION BY payment_method)                     AS cnt
    FROM v_transactions_enriched
),
med AS (SELECT payment_method, AVG(sale_price) AS median_sale_price FROM ranked WHERE rn IN ((cnt+1)/2, (cnt+2)/2) GROUP BY payment_method)
SELECT t.payment_method,
       COUNT(*) AS transactions,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_of_transactions_pct,
       ROUND(SUM(t.sale_price), 2) AS total_sales_value,
       ROUND(100.0 * SUM(t.sale_price) / SUM(SUM(t.sale_price)) OVER (), 2) AS share_of_sales_value_pct,
       ROUND(AVG(t.sale_price), 2) AS avg_sale_price, ROUND(m.median_sale_price, 2) AS median_sale_price
FROM v_transactions_enriched t JOIN med m USING (payment_method)
GROUP BY t.payment_method ORDER BY transactions DESC;
