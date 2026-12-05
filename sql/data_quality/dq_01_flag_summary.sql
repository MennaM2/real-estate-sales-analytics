-- Number of records carrying each cleaning flag.
SELECT 'transactions' AS table_name, 'flag_same_day_property_sale' AS flag, SUM(flag_same_day_property_sale) AS flagged_rows, COUNT(*) AS total_rows FROM transactions
UNION ALL SELECT 'transactions', 'flag_sale_before_client_created', SUM(flag_sale_before_client_created), COUNT(*) FROM transactions
UNION ALL SELECT 'offers', 'flag_offer_before_client_created', SUM(flag_offer_before_client_created), COUNT(*) FROM offers
UNION ALL SELECT 'clients', 'flag_duplicate_email', SUM(flag_duplicate_email), COUNT(*) FROM clients
UNION ALL SELECT 'repairs', 'flag_future_date', SUM(flag_future_date), COUNT(*) FROM repairs;
