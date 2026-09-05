
#!/bin/bash

set -e
set -o pipefail

PROJECT_DIR="/home/neo/ecommerce"
BACKUP_DIR="$PROJECT_DIR/backups"

cd "$PROJECT_DIR"

# Create backup directory if it does not exist
mkdir -p "$BACKUP_DIR"

# Load production environment variables
set -a
source .env.production
set +a

# Generate timestamped backup filename
TIMESTAMP=$(date +"%Y-%m-%d_%H-%M")
BACKUP_FILE="$BACKUP_DIR/$TIMESTAMP.sql.gz"

echo "Starting PostgreSQL backup..."

# Create compressed PostgreSQL backup
docker compose -f docker-compose.production.yml exec -T \
    -e PGPASSWORD="$DB_PASSWORD" \
    db \
    pg_dump \
    -U "$DB_USER" \
    "$DB_NAME" \
    | gzip > "$BACKUP_FILE"

# Delete backups older than 30 days
find "$BACKUP_DIR" \
    -type f \
    -name "*.sql.gz" \
    -mtime +30 \
    -delete

echo "Backup completed successfully:"
echo "$BACKUP_FILE"