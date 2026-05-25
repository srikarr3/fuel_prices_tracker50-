-- ==============================================================================
-- INDIA DAILY FUEL PRICE TRACKER - POSTGRESQL SCHEMA DESIGN
-- ==============================================================================

-- 1. Table to store raw fuel prices collected daily
CREATE TABLE IF NOT EXISTS raw_fuel_prices (
    id SERIAL PRIMARY KEY,
    city VARCHAR(100) NOT NULL,
    state VARCHAR(100) NOT NULL,
    petrol_price NUMERIC(8, 2) NOT NULL,
    diesel_price NUMERIC(8, 2) NOT NULL,
    scraped_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Index on scraped_date for high-performance time-series filtering
CREATE INDEX IF NOT EXISTS idx_fuel_scraped_date ON raw_fuel_prices (scraped_date);

-- Index on city for faster joins and queries
CREATE INDEX IF NOT EXISTS idx_fuel_city ON raw_fuel_prices (city);

-- Composite Unique Constraint to support idempotent UPSERT (ON CONFLICT) loading
-- This prevents duplicate entries if the pipeline runs multiple times for the same date
ALTER TABLE raw_fuel_prices DROP CONSTRAINT IF EXISTS uq_city_date;
ALTER TABLE raw_fuel_prices ADD CONSTRAINT uq_city_date UNIQUE (city, scraped_date);


-- 2. Table to monitor and log pipeline run executions
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id SERIAL PRIMARY KEY,
    status VARCHAR(50) NOT NULL,            -- 'SUCCESS', 'FAILED', 'PARTIAL'
    records_loaded INTEGER DEFAULT 0 NOT NULL,
    run_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    error_message TEXT
);

-- Index on status and run_timestamp for operational monitoring
CREATE INDEX IF NOT EXISTS idx_pipeline_run_time ON pipeline_runs (run_timestamp DESC);
