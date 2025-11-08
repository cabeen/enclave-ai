#!/bin/bash
set -e

# Backup script for Enclave AI databases

BACKUP_DIR="/mnt/data/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_NAME="enclave-ai-backup-$TIMESTAMP"
BACKUP_PATH="$BACKUP_DIR/$BACKUP_NAME"

echo "=== Enclave AI Backup ==="
echo "Timestamp: $TIMESTAMP"
echo "Backup location: $BACKUP_PATH"
echo ""

# Create backup directory
mkdir -p "$BACKUP_PATH"

# Backup MongoDB
echo "Backing up MongoDB..."
docker exec mongodb mongodump --out /dump --quiet
docker cp mongodb:/dump "$BACKUP_PATH/mongodb"
docker exec mongodb rm -rf /dump
echo "✓ MongoDB backup complete"

# Backup PostgreSQL
echo "Backing up PostgreSQL..."
docker exec postgres pg_dumpall -U postgres > "$BACKUP_PATH/postgres.sql"
echo "✓ PostgreSQL backup complete"

# Backup .env and configs
echo "Backing up configuration files..."
if [ -f "/opt/enclave-ai/docker/.env" ]; then
    cp /opt/enclave-ai/docker/.env "$BACKUP_PATH/env.backup"
fi
if [ -d "/opt/enclave-ai/docker" ]; then
    cp -r /opt/enclave-ai/docker/*.yml "$BACKUP_PATH/" 2>/dev/null || true
fi
echo "✓ Configuration backup complete"

# Create archive
echo "Creating compressed archive..."
cd "$BACKUP_DIR"
tar -czf "${BACKUP_NAME}.tar.gz" "$BACKUP_NAME"
rm -rf "$BACKUP_NAME"
echo "✓ Archive created: ${BACKUP_NAME}.tar.gz"

# Calculate size
SIZE=$(du -h "${BACKUP_NAME}.tar.gz" | cut -f1)
echo "✓ Backup size: $SIZE"

# Cleanup old backups (keep last 7 days)
echo "Cleaning up old backups (keeping last 7 days)..."
find "$BACKUP_DIR" -name "enclave-ai-backup-*.tar.gz" -mtime +7 -delete
REMAINING=$(ls -1 "$BACKUP_DIR"/enclave-ai-backup-*.tar.gz 2>/dev/null | wc -l)
echo "✓ Backups remaining: $REMAINING"

echo ""
echo "=== Backup Complete ==="
echo "Backup file: $BACKUP_DIR/${BACKUP_NAME}.tar.gz"
echo ""
echo "TODO: Implement S3 upload for off-site backup"
echo "  Example: aws s3 cp $BACKUP_DIR/${BACKUP_NAME}.tar.gz s3://your-bucket/backups/"
