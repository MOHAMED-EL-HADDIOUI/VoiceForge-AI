#!/usr/bin/env bash
set -euo pipefail

OUT_DIR="${1:-artifacts/backups}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"

PGHOST="${PGHOST:-localhost}"
PGPORT="${PGPORT:-5432}"
PGUSER="${PGUSER:-voiceforge}"
PGDATABASE="${PGDATABASE:-voiceforge}"

mkdir -p "$OUT_DIR"
OUT_FILE="$OUT_DIR/voiceforge_${TIMESTAMP}.sql.gz"

echo "Creating PostgreSQL backup: $OUT_FILE"
pg_dump --host "$PGHOST" --port "$PGPORT" --username "$PGUSER" --dbname "$PGDATABASE" \
  --format=plain --no-owner --no-privileges \
  | gzip -9 > "$OUT_FILE"

echo "Backup complete: $OUT_FILE"
