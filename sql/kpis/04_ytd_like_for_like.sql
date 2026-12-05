-- Like-for-like comparison: every year is cut at the same calendar day (the last day present in the data),
-- so the partial last year can be compared fairly with earlier years.
WITH cutoff AS (SELECT strftime('%m-%d', MAX(transaction_date)) AS md FROM transactions),
agg AS (
    SELECT sale_year,
           COUNT(*)        AS transactions,
           SUM(sale_price) AS total_sales_value,
           AVG(sale_price) AS avg_sale_price
    FROM v_transactions_enriched, cutoff
    WHERE strftime('%m-%d', transaction_date) <= cutoff.md
    GROUP BY sale_year
)
SELECT sale_year,
       '01-01 to ' || (SELECT md FROM cutoff) AS calendar_window,
       transactions,
       ROUND(total_sales_value, 2) AS total_sales_value,
       ROUND(avg_sale_price, 2)    AS avg_sale_price,
       ROUND(100.0 * (transactions * 1.0 / LAG(transactions) OVER (ORDER BY sale_year) - 1), 2)          AS yoy_transactions_pct,
       ROUND(100.0 * (total_sales_value / LAG(total_sales_value) OVER (ORDER BY sale_year) - 1), 2)      AS yoy_sales_value_pct
FROM agg ORDER BY sale_year;
