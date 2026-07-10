#!/bin/bash

set -e
set -o pipefail

PROJECT_DIR="/home/neo/ecommerce"
BACKUP_DIR="$PROJECT_DIR/backups"

cd "$PROJECT_DIR"

# Load environment variables
set -a
source .env
set +a

TIMESTAMP=$(date +"%Y-%m-%d_%H-%M")
BACKUP_FILE="$BACKUP_DIR/$TIMESTAMP.sql.gz"

docker compose -f docker-compose.production.yml exec -T \
    -e PGPASSWORD="$DB_PASSWORD" \
    db \
    pg_dump -U "$DB_USER" "$DB_NAME" \
    | gzip > "$BACKUP_FILE"

# Delete backups older than 30 days
find "$BACKUP_DIR" -type f -name "*.sql.gz" -mtime +30 -delete

echo "Backup completed: $BACKUP_FILE"
