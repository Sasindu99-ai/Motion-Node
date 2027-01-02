#!/usr/bin/env bash
set -euo pipefail

# MotionNode PostgreSQL backup script.
# Reads credentials and paths from BACKUP_ENV_FILE (default: /etc/motionnode/backup.env).
# Never hardcode production passwords or remote hostnames in this script.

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
: "${BACKUP_DIR:=/var/backups/motionnode}"
: "${RETENTION_DAYS:=14}"

export PGHOST PGPORT PGDATABASE PGUSER PGPASSWORD

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DUMP_FILE="${BACKUP_DIR}/${PGDATABASE}_${TIMESTAMP}.dump"
SUM_FILE="${DUMP_FILE}.sha256"

echo "[$(date -u +%FT%TZ)] Starting pg_dump for database '${PGDATABASE}' -> ${DUMP_FILE}"
pg_dump --format=custom --no-owner --no-privileges --file="${DUMP_FILE}" "${PGDATABASE}"
chmod 600 "${DUMP_FILE}"

sha256sum "${DUMP_FILE}" > "${SUM_FILE}"
chmod 600 "${SUM_FILE}"
sha256sum --check "${SUM_FILE}"

# Prune expired local backups
find "${BACKUP_DIR}" -maxdepth 1 -type f \( -name "${PGDATABASE}_*.dump" -o -name "${PGDATABASE}_*.dump.sha256" \) -mtime +"${RETENTION_DAYS}" -delete

# Optional off-server sync hooks (configured strictly in server-local backup.env)
if [[ -n "${RCLONE_REMOTE:-}" ]]; then
    echo "[$(date -u +%FT%TZ)] Syncing backup to rclone remote..."
    rclone copy "${DUMP_FILE}" "${RCLONE_REMOTE}"
    rclone copy "${SUM_FILE}" "${RCLONE_REMOTE}"
elif [[ -n "${RSYNC_DEST:-}" ]]; then
    echo "[$(date -u +%FT%TZ)] Syncing backup via rsync..."
    rsync -az "${DUMP_FILE}" "${SUM_FILE}" "${RSYNC_DEST}"
fi

echo "[$(date -u +%FT%TZ)] Backup completed successfully: ${DUMP_FILE}"
