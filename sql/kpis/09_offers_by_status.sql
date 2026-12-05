-- Offer pipeline by status. The offer-to-property-price ratio compares the offer with properties.price
-- (the recorded property price); the source does not say whether that is an asking price.
SELECT status,
       COUNT(*) AS offers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_of_offers_pct,
       ROUND(AVG(offer_amount), 2) AS avg_offer_amount,
       ROUND(AVG(offer_to_property_price_ratio), 3) AS avg_offer_to_property_price_ratio
FROM v_offers_enriched GROUP BY status ORDER BY offers DESC;
