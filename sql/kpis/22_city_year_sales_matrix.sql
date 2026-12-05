-- Sales value and transactions by city and year (input for the city x year heatmap).
SELECT city, sale_year, COUNT(*) AS transactions, ROUND(SUM(sale_price), 2) AS total_sales_value
FROM v_transactions_enriched GROUP BY city, sale_year ORDER BY city, sale_year;
