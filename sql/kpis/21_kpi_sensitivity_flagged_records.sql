-- Sensitivity of headline sales KPIs to the suspicious records flagged during cleaning.
SELECT scenario, transactions, ROUND(total_sales_value, 2) AS total_sales_value, ROUND(avg_sale_price, 2) AS avg_sale_price
FROM (
    SELECT 1 AS ord, 'All transactions' AS scenario, COUNT(*) AS transactions, SUM(sale_price) AS total_sales_value, AVG(sale_price) AS avg_sale_price FROM transactions
    UNION ALL
    SELECT 2, 'Excluding same-property same-day sales', COUNT(*), SUM(sale_price), AVG(sale_price) FROM transactions WHERE flag_same_day_property_sale = 0
    UNION ALL
    SELECT 3, 'Excluding sales dated before client record creation', COUNT(*), SUM(sale_price), AVG(sale_price) FROM transactions WHERE flag_sale_before_client_created = 0
    UNION ALL
    SELECT 4, 'Excluding both flags', COUNT(*), SUM(sale_price), AVG(sale_price) FROM transactions
    WHERE flag_same_day_property_sale = 0 AND flag_sale_before_client_created = 0
) ORDER BY ord;
