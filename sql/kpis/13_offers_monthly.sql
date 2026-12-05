-- Offer volume per month with accepted offers.
SELECT year_month,
       COUNT(*) AS offers,
       SUM(status = 'accepted') AS accepted,
       ROUND(SUM(offer_amount), 2) AS total_offer_amount
FROM v_offers_enriched GROUP BY year_month ORDER BY year_month;
