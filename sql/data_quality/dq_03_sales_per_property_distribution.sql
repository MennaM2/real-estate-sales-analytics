-- How many sales are recorded per property (a property sold many times is unusual and is documented as a limitation).
WITH per_prop AS (
    SELECT p.property_id, COUNT(t.transaction_id) AS sales
    FROM properties p LEFT JOIN transactions t ON t.property_id = p.property_id GROUP BY p.property_id
)
SELECT CASE WHEN sales = 0 THEN '0' WHEN sales = 1 THEN '1' WHEN sales <= 5 THEN '2-5'
            WHEN sales <= 10 THEN '6-10' WHEN sales <= 25 THEN '11-25' WHEN sales <= 100 THEN '26-100'
            ELSE '100+' END AS sales_per_property,
       MIN(sales) AS sort_key, COUNT(*) AS properties, SUM(sales) AS transactions,
       ROUND(100.0 * SUM(sales) / SUM(SUM(sales)) OVER (), 2) AS share_of_transactions_pct
FROM per_prop GROUP BY 1 ORDER BY sort_key;
