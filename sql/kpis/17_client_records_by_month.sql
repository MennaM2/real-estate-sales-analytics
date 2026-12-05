-- Client records created per month (clients.created_at is a record-creation timestamp; it is NOT a reliable
-- first-purchase date – see relationship_reliability).
SELECT strftime('%Y-%m', created_at) AS year_month, COUNT(*) AS new_client_records,
       SUM(COUNT(*)) OVER (ORDER BY strftime('%Y-%m', created_at)) AS cumulative_client_records
FROM clients GROUP BY 1 ORDER BY 1;
