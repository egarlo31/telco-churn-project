-- Consolidated schema entry point for manual psql workflows.
--
-- The canonical DDL lives in database/migrations and is applied by Flyway
-- when the Spring Boot application starts. This file only includes those
-- migrations (\ir resolves paths relative to this file).
--
-- Usage (from the repository root):
--   psql -h localhost -p 5433 -U telco_app -d telco_churn -f database/schema.sql

\ir migrations/V1__create_core_schema.sql
\ir migrations/V2__add_indexes.sql
