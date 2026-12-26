# Database Backup & Rollback Procedure (`DATABASE_BACKUP_AND_ROLLBACK.md`)

## Phase 9 Backup
- **Backup file**: `twiggy-genie\backups\twiggy_genie_backup_20261226_224606.db`
- **Verified contents**: 13 tables, `120` restaurants, `3,000` dishes, `PRAGMA foreign_key_check = []`.

## Creating a New Backup Before Migrations
```powershell
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
New-Item -ItemType Directory -Force -Path "twiggy-genie\backups" | Out-Null
Copy-Item "twiggy-genie\twiggy_genie.db" "twiggy-genie\backups\twiggy_genie_backup_$ts.db" -Force
```

## Rollback Procedure
1. Stop the backend server (`uvicorn`) so no connections hold locks on `twiggy_genie.db` (or its `-wal`/`-shm` sidecar files).
2. Remove stale WAL/SHM files only after stopping the server:
   ```powershell
   Remove-Item "twiggy-genie\twiggy_genie.db-wal", "twiggy-genie\twiggy_genie.db-shm" -ErrorAction SilentlyContinue
   ```
3. Restore the verified backup:
   ```powershell
   Copy-Item "twiggy-genie\backups\twiggy_genie_backup_20261226_224606.db" "twiggy-genie\twiggy_genie.db" -Force
   ```
4. Verify table counts and `PRAGMA foreign_key_check` before restarting the server.
