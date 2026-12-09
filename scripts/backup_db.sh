#!/usr/bin/env bash
set -euo pipefail

# Nightly PostgreSQL backup script for SutraKaksh (retains last 14 days).
# Usage via cron (02:00 IST):
#   0 2 * * * /opt/sutrakaksh/scripts/backup_db.sh >> /var/log/sutrakaksh_backup.log 2>&1

APP_DIR="${APP_DIR:-/opt/sutrakaksh}"
BACKUP_DIR="${BACKUP_DIR:-/opt/sutrakaksh/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="${BACKUP_DIR}/sutrakaksh_${TIMESTAMP}.sql.gz"

mkdir -p "${BACKUP_DIR}"
cd "${APP_DIR}"

docker compose -f docker-compose.prod.yml exec -T db \
  pg_dump -U "${POSTGRES_USER:-sutrakaksh}" "${POSTGRES_DB:-sutrakaksh}" | gzip > "${OUT_FILE}"

find "${BACKUP_DIR}" -type f -name "sutrakaksh_*.sql.gz" -mtime +"${RETENTION_DAYS}" -delete
echo "[$(date -Iseconds)] Backup saved: ${OUT_FILE}"
