#!/usr/bin/env bash
set -euo pipefail

# MotionNode PostgreSQL restore script (confirmation-gated).
# Usage:
#   BACKUP_ENV_FILE=/etc/motionnode/backup.env ./restore_postgres.sh <path-to-dump> --confirm-restore

DUMP_FILE="${1:-}"
CONFIRM_FLAG="${2:-}"

if [[ -z "${DUMP_FILE}" || ! -f "${DUMP_FILE}" ]]; then
    echo "ERROR: Usage: $0 <path-to-dump-file> --confirm-restore" >&2
    exit 2
fi

if [[ "${CONFIRM_FLAG}" != "--confirm-restore" ]]; then
    echo "ERROR: Refusing destructive restore without explicit --confirm-restore flag." >&2
    exit 2
fi

BACKUP_ENV_FILE="${BACKUP_ENV_FILE:-/etc/motionnode/backup.env}"
if [[ -f "${BACKUP_ENV_FILE}" ]]; then
    # shellcheck disable=SC1090
    source "${BACKUP_ENV_FILE}"
fi

: "${PGHOST:=127.0.0.1}"
: "${PGPORT:=5432}"
: "${PGDATABASE:?PGDATABASE must be set in ${BACKUP_ENV_FILE} or environment}"
: "${PGUSER:?PGUSER must be set in ${BACKUP_ENV_FILE} or environment}"
: "${PGPASSWORD:?PGPASSWORD must be set in ${BACKUP_ENV_FILE} or environment}"

export PGHOST PGPORT PGDATABASE PGUSER PGPASSWORD

SUM_FILE="${DUMP_FILE}.sha256"
if [[ -f "${SUM_FILE}" ]]; then
    echo "[$(date -u +%FT%TZ)] Verifying SHA-256 checksum..."
    sha256sum --check "${SUM_FILE}"
else
    echo "WARNING: No checksum sidecar found at ${SUM_FILE}; skipping checksum verification." >&2
fi

echo "[$(date -u +%FT%TZ)] Restoring '${DUMP_FILE}' into database '${PGDATABASE}'..."
pg_restore \
    --clean \
    --if-exists \
    --no-owner \
    --no-privileges \
    --dbname="${PGDATABASE}" \
    "${DUMP_FILE}"

TABLE_COUNT="$(psql --tuples-only --no-align --command="SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';")"
echo "[$(date -u +%FT%TZ)] Restore completed. Public tables count: ${TABLE_COUNT}"
