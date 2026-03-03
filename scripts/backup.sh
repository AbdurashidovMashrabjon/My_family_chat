#!/bin/bash
# Daily PostgreSQL backup
# Add to crontab: 0 2 * * * /path/to/backup.sh
set -e

BACKUP_DIR="/opt/familychat/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/db_$TIMESTAMP.sql.gz"

mkdir -p "$BACKUP_DIR"

# Dump database
docker compose exec -T postgres pg_dump \
  -U "${POSTGRES_USER:-familychat}" \
  "${POSTGRES_DB:-familychat}" | gzip > "$BACKUP_FILE"

echo "Backup created: $BACKUP_FILE ($(du -sh "$BACKUP_FILE" | cut -f1))"

# Optional: upload to S3
# aws s3 cp "$BACKUP_FILE" "s3://your-backup-bucket/familychat/db/"

# Keep only last 30 days
find "$BACKUP_DIR" -name "db_*.sql.gz" -mtime +30 -delete
echo "Old backups cleaned up"
