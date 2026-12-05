-- =====================================================================================
-- Real Estate Sales Intelligence – SQLite schema
-- Money columns are REAL (SQLite has no DECIMAL); always ROUND() when presenting.
-- Dates are stored as ISO-8601 TEXT ('YYYY-MM-DD' or 'YYYY-MM-DD HH:MM:SS').
-- Boolean flag_* columns are 0/1 integers.
-- =====================================================================================
PRAGMA foreign_keys = ON;

-- ---------- reference / dimension tables ------------------------------------------
CREATE TABLE property_types (
    property_type_id INTEGER PRIMARY KEY,
    type_name        TEXT NOT NULL UNIQUE
);

CREATE TABLE payment_methods (
    payment_method_id INTEGER PRIMARY KEY,
    method_name       TEXT NOT NULL UNIQUE
);

CREATE TABLE neighbourhoods (
    neighbourhood_id INTEGER PRIMARY KEY,
    name             TEXT NOT NULL,
    city             TEXT NOT NULL,
    state            TEXT NOT NULL CHECK (length(state) = 2)
);

CREATE TABLE agencies (
    agency_id   INTEGER PRIMARY KEY,
    agency_name TEXT NOT NULL,
    address     TEXT,
    city        TEXT NOT NULL,
    state       TEXT NOT NULL CHECK (length(state) = 2),
    zip_code    TEXT CHECK (length(zip_code) = 5),
    phone       TEXT
);

CREATE TABLE agents (
    agent_id       INTEGER PRIMARY KEY,
    first_name     TEXT NOT NULL,
    last_name      TEXT NOT NULL,
    email          TEXT NOT NULL UNIQUE,
    phone          TEXT,
    license_number TEXT NOT NULL UNIQUE
);

CREATE TABLE clients (
    client_id            INTEGER PRIMARY KEY,
    first_name           TEXT NOT NULL,
    last_name            TEXT NOT NULL,
    email                TEXT NOT NULL,
    phone                TEXT,
    created_at           TEXT NOT NULL,
    flag_duplicate_email INTEGER NOT NULL DEFAULT 0 CHECK (flag_duplicate_email IN (0, 1))
);

CREATE TABLE properties (
    property_id      INTEGER PRIMARY KEY,
    address          TEXT NOT NULL,
    city             TEXT NOT NULL,
    state            TEXT NOT NULL CHECK (length(state) = 2),
    zip_code         TEXT NOT NULL CHECK (length(zip_code) = 5),
    price            REAL NOT NULL CHECK (price > 0),          -- recorded property price (semantics not documented in source)
    property_type_id INTEGER NOT NULL REFERENCES property_types (property_type_id),
    created_at       TEXT NOT NULL
);

CREATE TABLE appraisers (
    appraiser_id   INTEGER PRIMARY KEY,
    first_name     TEXT NOT NULL,
    last_name      TEXT NOT NULL,
    license_number TEXT NOT NULL UNIQUE
);

CREATE TABLE inspectors (
    inspector_id   INTEGER PRIMARY KEY,
    first_name     TEXT NOT NULL,
    last_name      TEXT NOT NULL,
    license_number TEXT NOT NULL UNIQUE
);

-- ---------- bridge tables -----------------------------------------------------------
CREATE TABLE agent_agencies (
    agent_agency_id INTEGER PRIMARY KEY,
    agent_id        INTEGER NOT NULL REFERENCES agents (agent_id),
    agency_id       INTEGER NOT NULL REFERENCES agencies (agency_id),
    start_date      TEXT NOT NULL,
    end_date        TEXT,                                       -- NULL = open-ended tenure
    CHECK (end_date IS NULL OR end_date >= start_date)
);

CREATE TABLE property_neighbourhoods (
    property_neighbourhood_id INTEGER PRIMARY KEY,
    property_id               INTEGER NOT NULL REFERENCES properties (property_id),
    neighbourhood_id          INTEGER NOT NULL REFERENCES neighbourhoods (neighbourhood_id),
    assigned_date             TEXT NOT NULL
);

-- ---------- fact tables --------------------------------------------------------------
CREATE TABLE transactions (
    transaction_id                  INTEGER PRIMARY KEY,
    agent_id                        INTEGER NOT NULL REFERENCES agents (agent_id),
    client_id                       INTEGER NOT NULL REFERENCES clients (client_id),
    property_id                     INTEGER NOT NULL REFERENCES properties (property_id),
    payment_method_id               INTEGER NOT NULL REFERENCES payment_methods (payment_method_id),
    sale_price                      REAL NOT NULL CHECK (sale_price > 0),
    transaction_date                TEXT NOT NULL,
    flag_same_day_property_sale     INTEGER NOT NULL DEFAULT 0 CHECK (flag_same_day_property_sale IN (0, 1)),
    flag_sale_before_client_created INTEGER NOT NULL DEFAULT 0 CHECK (flag_sale_before_client_created IN (0, 1))
);

CREATE TABLE offers (
    offer_id                         INTEGER PRIMARY KEY,
    client_id                        INTEGER NOT NULL REFERENCES clients (client_id),
    property_id                      INTEGER NOT NULL REFERENCES properties (property_id),
    offer_amount                     REAL NOT NULL CHECK (offer_amount > 0),
    offer_date                       TEXT NOT NULL,
    status                           TEXT NOT NULL CHECK (status IN ('accepted','rejected','countered','submitted','withdrawn')),
    flag_offer_before_client_created INTEGER NOT NULL DEFAULT 0 CHECK (flag_offer_before_client_created IN (0, 1))
);

CREATE TABLE appraisals (
    appraisal_id    INTEGER PRIMARY KEY,
    property_id     INTEGER NOT NULL REFERENCES properties (property_id),
    appraiser_id    INTEGER NOT NULL REFERENCES appraisers (appraiser_id),
    appraisal_date  TEXT NOT NULL,
    appraised_value REAL NOT NULL CHECK (appraised_value > 0)
);

CREATE TABLE inspections (
    inspection_id   INTEGER PRIMARY KEY,
    property_id     INTEGER NOT NULL REFERENCES properties (property_id),
    inspector_id    INTEGER NOT NULL REFERENCES inspectors (inspector_id),
    inspection_date TEXT NOT NULL,
    result          TEXT NOT NULL CHECK (result IN ('passed','passed_with_notes','failed'))
);

CREATE TABLE repairs (
    repair_id        INTEGER PRIMARY KEY,
    property_id      INTEGER NOT NULL REFERENCES properties (property_id),
    repair_date      TEXT NOT NULL,
    cost             REAL NOT NULL CHECK (cost >= 0),
    description      TEXT,
    flag_future_date INTEGER NOT NULL DEFAULT 0 CHECK (flag_future_date IN (0, 1))
);

-- ---------- metadata tables (documentation lives next to the data) -----------------
CREATE TABLE data_quality_issues (
    check_name    TEXT NOT NULL,
    table_name    TEXT NOT NULL,
    column_name   TEXT,
    description   TEXT,
    affected_rows INTEGER,
    total_rows    INTEGER,
    pct_affected  REAL,
    severity      TEXT,
    treatment     TEXT
);

CREATE TABLE relationship_reliability (
    relationship TEXT NOT NULL,
    test         TEXT,
    result       TEXT,
    verdict      TEXT NOT NULL,
    consequence  TEXT
);

CREATE TABLE cleaning_log (
    step          INTEGER PRIMARY KEY,
    table_name    TEXT,
    column_name   TEXT,
    action        TEXT,
    rows_affected INTEGER,
    rationale     TEXT
);

-- ---------- indexes (all foreign keys + the main filter / group-by columns) ---------
CREATE INDEX idx_properties_type          ON properties (property_type_id);
CREATE INDEX idx_properties_city_state    ON properties (state, city);
CREATE INDEX idx_properties_created       ON properties (created_at);
CREATE INDEX idx_clients_created          ON clients (created_at);
CREATE INDEX idx_clients_email            ON clients (email);
CREATE INDEX idx_agent_agencies_agent     ON agent_agencies (agent_id);
CREATE INDEX idx_agent_agencies_agency    ON agent_agencies (agency_id);
CREATE INDEX idx_prop_neigh_property      ON property_neighbourhoods (property_id);
CREATE INDEX idx_prop_neigh_neigh         ON property_neighbourhoods (neighbourhood_id);
CREATE INDEX idx_txn_date                 ON transactions (transaction_date);
CREATE INDEX idx_txn_property             ON transactions (property_id);
CREATE INDEX idx_txn_agent                ON transactions (agent_id);
CREATE INDEX idx_txn_client               ON transactions (client_id);
CREATE INDEX idx_txn_payment              ON transactions (payment_method_id);
CREATE INDEX idx_offers_property          ON offers (property_id);
CREATE INDEX idx_offers_client            ON offers (client_id);
CREATE INDEX idx_offers_status            ON offers (status);
CREATE INDEX idx_offers_date              ON offers (offer_date);
CREATE INDEX idx_appraisals_property      ON appraisals (property_id, appraisal_date);
CREATE INDEX idx_appraisals_appraiser     ON appraisals (appraiser_id);
CREATE INDEX idx_inspections_property     ON inspections (property_id, inspection_date);
CREATE INDEX idx_inspections_inspector    ON inspections (inspector_id);
CREATE INDEX idx_repairs_property         ON repairs (property_id, repair_date);
