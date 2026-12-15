# Backup and restore

This is an operator procedure, not an automated destructive restore script. PostgreSQL and the upload volume are separate stores; a backup must capture a consistent pair. FAISS and BM25 are derived and rebuildable from persisted chunks, while original uploads are not recoverable from PostgreSQL alone.

## Before backup

1. Confirm `docker compose ps` is healthy and record the deployed image/revision and migration head.
2. For a consistent point-in-time copy, place the application in maintenance mode or stop frontend and backend writes. Keep PostgreSQL running. Do not run the backup while uploads/deletions are changing rows/files.
3. Choose a protected destination with enough free space. Treat both artifacts as sensitive user data; encrypt them at rest and restrict access.

## Create a backup

PowerShell example from the project root (replace the destination with a protected directory):

```powershell
$backupDir = "D:\DocuMindBackups\2026-12-14"
New-Item -ItemType Directory -Force $backupDir | Out-Null
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/documind.dump'
docker compose cp postgres:/tmp/documind.dump "$backupDir\documind.dump"
docker compose exec -T postgres rm -f /tmp/documind.dump
$archiveContainer = docker create -v documind_backend_upload_data:/source:ro alpine:3.20 tar -czf /tmp/uploads.tar.gz -C /source .
docker start $archiveContainer
docker cp "${archiveContainer}:/tmp/uploads.tar.gz" "$backupDir\uploads.tar.gz"
docker rm $archiveContainer
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --schema-only -f /tmp/schema.sql'
docker compose cp postgres:/tmp/schema.sql "$backupDir\schema.sql"
docker compose exec -T postgres rm -f /tmp/schema.sql
```

Ensure the PowerShell session has the same `POSTGRES_USER` and `POSTGRES_DB` values as the Compose deployment (or replace them with the configured non-secret names). The first command writes a PostgreSQL custom-format dump; the second archives the named upload volume read-only; the third records a human-readable schema snapshot. Verify exit codes and nonzero artifact sizes. Encrypt and copy the artifacts to separate protected backup storage. Record a checksum and retention date.

If the volume name was overridden, inspect `docker volume ls` and use the actual Compose volume name. Do not run a cleanup command against the source volume.

## Restore into a separate target

Test restores in an isolated environment first. The following commands target an explicitly named **empty restore database**; they do not drop or reset an existing database:

```powershell
docker compose exec -T postgres createdb -U $env:POSTGRES_USER documind_restore_test
docker compose cp "D:\DocuMindBackups\2026-12-14\documind.dump" postgres:/tmp/documind-restore.dump
docker compose exec -T postgres pg_restore -U $env:POSTGRES_USER -d documind_restore_test --no-owner --no-privileges /tmp/documind-restore.dump
$restoreVolume = "documind_restore_upload_$([guid]::NewGuid().ToString('N'))"
docker volume create $restoreVolume
docker run --rm -v "${restoreVolume}:/target" -v "D:\DocuMindBackups\2026-12-14:/backup:ro" alpine:3.20 tar -xzf /backup/uploads.tar.gz -C /target
```

Restore uploads into a fresh target volume for a rehearsal, not over the live volume. `pg_restore` restores the application data and schema; do not run `alembic upgrade` against a restored copy until you have inspected its current revision and intended upgrade. Validate row counts, migration head, file references, application login, owned document downloads, and scoped retrieval before cutover. Prefer restoring to a new database and new upload volume, then changing deployment configuration after review.

## Index recovery

FAISS and BM25 are derived indexes. After restoring the database and upload files, start one backend instance and allow its startup recovery to rebuild/reconcile indexes from persisted document/chunk records. Verify readiness and perform a small authenticated retrieval check. Do not copy an old FAISS index over a rebuilt one while the API is running.

## Recovery limits and retention

- Separate database and filesystem snapshots are only consistent if writes are quiesced or both are captured by a coordinated storage snapshot. Otherwise, an upload row may refer to a missing file or an orphan file may remain.
- The current application has no durable async processing queue. Interrupted synchronous ingestion is recovered by application startup logic; that behavior needs final PostgreSQL integration/restart verification.
- Schema downgrade is not a routine rollback strategy. Some migrations remove columns or data; review migration source and restore from a verified backup when rollback is needed.
- Define encrypted off-host retention, access policy, and restore-drill cadence based on the deployment's recovery objectives. No RPO/RTO is claimed here.
