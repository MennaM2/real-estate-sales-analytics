-- Distribution of client e-mail providers.
SELECT substr(email, instr(email, '@') + 1) AS email_domain, COUNT(*) AS clients,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_of_clients_pct
FROM clients GROUP BY 1 ORDER BY clients DESC;
