#!/usr/bin/env bash
# Create local database roles. Idempotent. Does not run Alembic.
set -euo pipefail

require_var() {
  local name="$1"
  if [[ -z "${!name:-}" ]]; then
    printf 'Missing required variable: %s\n' "${name}" >&2
    exit 1
  fi
}

require_var PB_MIGRATOR_PASSWORD
require_var PB_APP_RW_PASSWORD
require_var PB_SUPPORT_RO_PASSWORD

psql_args=(-v ON_ERROR_STOP=1)
psql_args+=(-U "${POSTGRES_USER:-postgres}")
psql_args+=(-d "${POSTGRES_DB:-portfoliobuilder}")
if [[ -n "${POSTGRES_HOST:-}" ]]; then
  psql_args+=(-h "${POSTGRES_HOST}")
fi
if [[ -n "${POSTGRES_PORT:-}" ]]; then
  psql_args+=(-p "${POSTGRES_PORT}")
fi
psql_args+=(-v "migrator_password=${PB_MIGRATOR_PASSWORD}")
psql_args+=(-v "app_password=${PB_APP_RW_PASSWORD}")
psql_args+=(-v "support_password=${PB_SUPPORT_RO_PASSWORD}")

psql "${psql_args[@]}" <<'SQL'
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pb_migrator') THEN
    CREATE ROLE pb_migrator WITH LOGIN NOSUPERUSER CREATEROLE NOCREATEDB BYPASSRLS;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pb_app_rw') THEN
    CREATE ROLE pb_app_rw WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pb_support_ro') THEN
    CREATE ROLE pb_support_ro WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
  END IF;
END
$$;

ALTER ROLE pb_migrator WITH LOGIN NOSUPERUSER CREATEROLE NOCREATEDB BYPASSRLS PASSWORD :'migrator_password';
ALTER ROLE pb_app_rw WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD :'app_password';
ALTER ROLE pb_support_ro WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD :'support_password';
ALTER ROLE pb_support_ro SET default_transaction_read_only = on;

GRANT CONNECT ON DATABASE portfoliobuilder TO pb_migrator, pb_app_rw, pb_support_ro;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO pb_migrator;
GRANT USAGE ON SCHEMA public TO pb_app_rw, pb_support_ro;
REVOKE CREATE ON SCHEMA public FROM pb_app_rw;
REVOKE CREATE ON SCHEMA public FROM pb_support_ro;

ALTER DEFAULT PRIVILEGES FOR ROLE pb_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO pb_app_rw;
ALTER DEFAULT PRIVILEGES FOR ROLE pb_migrator IN SCHEMA public
  GRANT SELECT ON TABLES TO pb_support_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE pb_migrator IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO pb_app_rw;
SQL
