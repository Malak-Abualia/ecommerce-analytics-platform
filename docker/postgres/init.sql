-- Bootstrap script executed once on first container start.
-- Creates the separate metadata database used by Airflow so that a single
-- Postgres instance can serve both the application warehouse and Airflow.
SELECT 'CREATE DATABASE airflow'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'airflow')\gexec

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS marts;
CREATE SCHEMA IF NOT EXISTS ops;

COMMENT ON SCHEMA raw IS 'Landing zone for extracted source data, loaded as-is.';
COMMENT ON SCHEMA staging IS 'dbt staging models: cleaned, typed, deduplicated.';
COMMENT ON SCHEMA marts IS 'dbt mart models: facts/dimensions for analytics consumption.';
COMMENT ON SCHEMA ops IS 'Pipeline operational metadata: run history, data quality results.';
