-- The 20 properties with the most recorded sales, and their min/max sale price.
SELECT t.property_id, p.city, p.state, ROUND(p.price, 2) AS property_price, COUNT(*) AS sales,
       ROUND(MIN(t.sale_price), 2) AS min_sale_price, ROUND(MAX(t.sale_price), 2) AS max_sale_price
FROM transactions t JOIN properties p ON p.property_id = t.property_id
GROUP BY t.property_id ORDER BY sales DESC LIMIT 20;
