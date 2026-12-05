-- Re-verifies referential integrity of the fact tables with anti-joins (expected result: 0 everywhere).
SELECT 'transactions.agent_id'          AS relationship, COUNT(*) AS orphan_rows FROM transactions t LEFT JOIN agents a          ON a.agent_id = t.agent_id                   WHERE a.agent_id IS NULL
UNION ALL SELECT 'transactions.client_id',         COUNT(*) FROM transactions t LEFT JOIN clients c         ON c.client_id = t.client_id                 WHERE c.client_id IS NULL
UNION ALL SELECT 'transactions.property_id',       COUNT(*) FROM transactions t LEFT JOIN properties p      ON p.property_id = t.property_id             WHERE p.property_id IS NULL
UNION ALL SELECT 'transactions.payment_method_id', COUNT(*) FROM transactions t LEFT JOIN payment_methods m ON m.payment_method_id = t.payment_method_id WHERE m.payment_method_id IS NULL
UNION ALL SELECT 'offers.client_id',               COUNT(*) FROM offers o LEFT JOIN clients c    ON c.client_id = o.client_id       WHERE c.client_id IS NULL
UNION ALL SELECT 'offers.property_id',             COUNT(*) FROM offers o LEFT JOIN properties p ON p.property_id = o.property_id   WHERE p.property_id IS NULL;
