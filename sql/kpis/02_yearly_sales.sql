-- Sales by calendar year. The last year in the data is partial (is_partial_year = 1); its YoY growth is
-- suppressed (NULL) because comparing a partial year with a full year is misleading – see 04_ytd_like_for_like.sql.
WITH ranked AS (
    SELECT sale_year, sale_price,
           ROW_NUMBER() OVER (PARTITION BY sale_year ORDER BY sale_price) AS rn,
           COUNT(*)     OVER (PARTITION BY sale_year)                     AS cnt
    FROM v_transactions_enriched
),
medians AS (
    SELECT sale_year, AVG(sale_price) AS median_sale_price
    FROM ranked WHERE rn IN ((cnt + 1) / 2, (cnt + 2) / 2) GROUP BY sale_year
),
agg AS (
    SELECT sale_year,
           COUNT(*)                        AS transactions,
           SUM(sale_price)                 AS total_sales_value,
           AVG(sale_price)                 AS avg_sale_price,
           COUNT(DISTINCT year_month)      AS months_with_sales,
           MAX(transaction_date)           AS last_transaction_date
    FROM v_transactions_enriched GROUP BY sale_year
),
final AS (
    SELECT a.*, m.median_sale_price,
           CASE WHEN a.last_transaction_date < a.sale_year || '-12-31'
                 AND a.sale_year = (SELECT MAX(sale_year) FROM v_transactions_enriched) THEN 1 ELSE 0 END AS is_partial_year
    FROM agg a JOIN medians m USING (sale_year)
)
SELECT sale_year, transactions,
       ROUND(total_sales_value, 2) AS total_sales_value,
       ROUND(avg_sale_price, 2)    AS avg_sale_price,
       ROUND(median_sale_price, 2) AS median_sale_price,
       months_with_sales, is_partial_year,
       CASE WHEN is_partial_year = 1 THEN NULL
            ELSE ROUND(100.0 * (total_sales_value / LAG(total_sales_value) OVER (ORDER BY sale_year) - 1), 2) END AS yoy_sales_value_pct,
       CASE WHEN is_partial_year = 1 THEN NULL
            ELSE ROUND(100.0 * (transactions * 1.0 / LAG(transactions) OVER (ORDER BY sale_year) - 1), 2) END     AS yoy_transactions_pct
FROM final ORDER BY sale_year;
