-- Distribution of sale prices in fixed bands.
WITH banded AS (
    SELECT sale_price,
           CASE WHEN sale_price <  250000 THEN '1) < 250k'
                WHEN sale_price <  500000 THEN '2) 250k - 500k'
                WHEN sale_price <  750000 THEN '3) 500k - 750k'
                WHEN sale_price < 1000000 THEN '4) 750k - 1M'
                WHEN sale_price < 1500000 THEN '5) 1M - 1.5M'
                WHEN sale_price < 2000000 THEN '6) 1.5M - 2M'
                ELSE '7) 2M+' END AS price_band
    FROM transactions
)
SELECT price_band, COUNT(*) AS transactions,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_of_transactions_pct,
       ROUND(SUM(sale_price), 2) AS total_sales_value,
       ROUND(100.0 * SUM(sale_price) / SUM(SUM(sale_price)) OVER (), 2) AS share_of_sales_value_pct
FROM banded GROUP BY price_band ORDER BY price_band;
