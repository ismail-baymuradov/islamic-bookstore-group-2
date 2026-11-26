#!/bin/bash
# Provision a non-superuser login for the trusted web application.
(
  set -eu
  : "${APP_DB_PASSWORD:?APP_DB_PASSWORD must be set}"
  psql -X -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv app_password APP_DB_PASSWORD
BEGIN;
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bookstore_web') THEN
        CREATE ROLE bookstore_web LOGIN;
    END IF;
END $$;
ALTER ROLE bookstore_web WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS INHERIT PASSWORD :'app_password';
GRANT bookstore_app TO bookstore_web;
COMMIT;
SQL
)
