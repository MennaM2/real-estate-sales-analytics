-- Acceptance rates by type of property the offer was made on.
SELECT property_type,
       COUNT(*) AS offers,
       SUM(status = 'accepted') AS accepted,
       SUM(status = 'rejected') AS rejected,
       ROUND(100.0 * SUM(status = 'accepted') / COUNT(*), 2) AS acceptance_rate_all_pct,
       ROUND(100.0 * SUM(status = 'accepted') / SUM(status IN ('accepted','rejected')), 2) AS acceptance_rate_decided_pct
FROM v_offers_enriched GROUP BY property_type ORDER BY offers DESC;
