-- Monthly transactions and sales value with a trailing 3-month average.
-- is_partial_month = 1 for the last month of data if it ends before the calendar month end.
WITH monthly AS (
    SELECT year_month,
           COUNT(*)        AS transactions,
           SUM(sale_price) AS total_sales_value,
           AVG(sale_price) AS avg_sale_price
    FROM v_transactions_enriched GROUP BY year_month
)
SELECT year_month, transactions,
       ROUND(total_sales_value, 2) AS total_sales_value,
       ROUND(avg_sale_price, 2)    AS avg_sale_price,
       ROUND(AVG(transactions)      OVER (ORDER BY year_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 1) AS transactions_3m_avg,
       ROUND(AVG(total_sales_value) OVER (ORDER BY year_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS sales_value_3m_avg,
       CASE WHEN year_month = (SELECT strftime('%Y-%m', MAX(transaction_date)) FROM transactions)
             AND (SELECT MAX(transaction_date) FROM transactions)
                 < date((SELECT strftime('%Y-%m', MAX(transaction_date)) FROM transactions) || '-01', '+1 month', '-1 day')
            THEN 1 ELSE 0 END AS is_partial_month
FROM monthly ORDER BY year_month;
