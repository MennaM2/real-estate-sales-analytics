-- Acceptance rates by offer year.
--   acceptance_rate_all_pct     = accepted / all offers
--   acceptance_rate_decided_pct = accepted / (accepted + rejected)   (excludes offers still open or withdrawn / countered)
SELECT offer_year,
       COUNT(*) AS offers,
       SUM(status = 'accepted') AS accepted,
       SUM(status = 'rejected') AS rejected,
       ROUND(100.0 * SUM(status = 'accepted') / COUNT(*), 2) AS acceptance_rate_all_pct,
       ROUND(100.0 * SUM(status = 'accepted') / SUM(status IN ('accepted','rejected')), 2) AS acceptance_rate_decided_pct
FROM v_offers_enriched GROUP BY offer_year ORDER BY offer_year;
