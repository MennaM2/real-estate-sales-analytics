-- Properties by the year they were created in the system, with recorded price.
SELECT CAST(strftime('%Y', created_at) AS INTEGER) AS created_year,
       COUNT(*) AS properties,
       ROUND(AVG(price), 2) AS avg_property_price,
       ROUND(MIN(price), 2) AS min_property_price,
       ROUND(MAX(price), 2) AS max_property_price
FROM properties GROUP BY 1 ORDER BY 1;
