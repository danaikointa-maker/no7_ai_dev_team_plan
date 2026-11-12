# Development PostgreSQL backup and restore

These helpers are **development-only** and target the PostgreSQL service in `infra/compose.yaml` (`no7` database, `no7` role). They do not back up Redis, Compose volumes, `.env`, or any Proxmox host configuration. They are not a production backup solution.

## Prerequisites

1. Run the Compose stack in the dedicated Linux VM with the development `.env` configured and the PostgreSQL service healthy.
2. Install the Python development dependencies (`python -m pip install -r requirements-dev.lock`).
3. Run commands from the repository root. The helpers invoke the configured Compose file and `.env`; they do not accept passwords on the command line.

## Create a backup

```sh
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py backup
```

The default destination is `backups/no7-<UTC timestamp>.dump`. Supply `--output /path/to/protected/location/no7.dump` to choose another destination. Files are custom-format `pg_dump` archives, validated with `pg_restore --list` before publication, then created atomically with mode `0600` (the parent directory is created with mode `0700`); an existing destination is never overwritten. If archive validation fails, the incomplete temporary dump is discarded. Every `pg_dump`/`pg_restore` invocation has a 300-second timeout, so a stuck client fails the command instead of hanging the operator session; partial dumps are still discarded. The repository ignores `/backups/` because dump files can contain personal, project, and audit data.

The utility does not encrypt backups. Keep them on a protected local disk for development; do not put them in Git, email, or an unapproved cloud folder. Production-like backups require a separately approved encryption, retention, off-site storage, and access-control design.

## Verify an existing dump

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py verify backups/no7-<timestamp>.dump
```

`verify` is the cheap check to run before trusting a dump (for example before a restore drill or before
copying it to an archive). It refuses symlinks and non-regular files, refuses an empty file, refuses a file
that is not a `PGDMP` custom-format archive, refuses a dump readable by group or others (mode must be `0600`),
and only then runs `pg_restore --list` inside the container. The local checks run first, so a truncated or
over-shared file fails without starting a container. It never modifies either the dump or the database.

## Prove the dump restores (drill)

`verify` proves the archive is readable. It does not prove the data comes back. The drill does, without ever
writing to the live database:

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py restore-drill --backup backups/no7-<timestamp>.dump
```

The drill starts with the same cheap local checks as `verify` — a regular file, not a symlink, mode `600`,
non-empty, `PGDMP` magic — and refuses before it drops or creates anything, so an over-shared or truncated dump
never reaches a scratch database.

The steps, in order: read row counts from the live database (`tenants`, `projects`, `audit_logs`), drop any
stale scratch database named `no7_restore_drill`, create it, `pg_restore` the dump into **it** with
`--exit-on-error --single-transaction`, count the same three tables in the scratch database, read the Alembic
revision (`alembic_version`) on both sides, then drop the scratch database again — including when the restore
failed, so the next run never starts from a half state.
The live database is only read. Matching counts are not enough: a dump taken before a migration can carry the
same rows and still restore a schema the running code cannot use, so the drill compares the revision too.
It exits `1` when the counts differ **or** when `schema_matched` is false, and it refuses to run against an
empty database, because an empty restore "matching" an empty source proves nothing. A revision that cannot be
read (no `alembic_version` table) is reported as `null` and counts as a mismatch, never as a pass.

Record the counts next to the dump path — or let the drill write them down for you:

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py restore-drill \
  --backup backups/no7-<timestamp>.dump --report backups/drill-<timestamp>.json
```

`--report` writes one JSON object: `report_version`, `tool`, `recorded_at` (UTC, seconds), `backup` (the dump
path), `database` and `scratch_database`, the `live` and `restored` counts for all three tables, `live_revision`
and `restored_revision` (the Alembic revisions, or `null` when unreadable), `schema_matched` and `matched`.
The file is created with mode `0600` and `O_EXCL`, so it is never overwritten: a second run with the same path
fails with exit `2` and says why, which keeps earlier evidence intact. A mismatch is recorded too (the command
still exits `1`) — evidence that the backup did not reproduce the database is exactly what must be kept, not
hidden. Keep both the dump and the report outside Git: `/backups/` is git-ignored, and the report names the
dump that contains personal data.

## Inventory the dump directory (read-only)

`verify` checks one dump and starts a container. Before trusting a directory of dumps, look at all of them at
once:

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py list-backups \
  --directory backups --older-than-days 30
```

It lists `*.dump` regular files and reports, per file, what would stop a drill or leak data: a dump readable by
group or others (mode must be `600`), a file that does not start with `PGDMP`, a file that cannot be read, and a
`*.dump` symlink pointing somewhere else. It also names the `oldest` and `newest` dump and every dump at least
`--older-than-days` old (default `30`). It starts no container, reads five bytes per file and writes nothing.

Add `--json` to print the same inventory as one JSON object (`report_version`, `tool`, `read_only: true`, the
counts and the four problem lists plus `problems`); the exit code still carries the verdict, and nothing else is
printed, so a script can parse stdout without filtering.

Exit `1` means one of the four real problems above was found and the dumps should not be trusted until it is
fixed; an old dump only appears under `stale` and is not a failure, because how long to keep dumps is a policy
nobody has decided yet (ADR-006). A directory that does not exist yet is reported as empty, not as an error.

## Validate and restore

Validation is non-destructive and is the default:

```sh
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py restore backups/no7-<timestamp>.dump
```

This runs `pg_restore --list` inside the Compose PostgreSQL container. It does not prove the archive can be fully restored or that an application can use the restored database.

A restore drops/recreates objects in the development database. The command requires both an explicit apply switch and exact database confirmation:

```sh
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py restore backups/no7-<timestamp>.dump --apply --confirm-database no7
```

Only run this against a disposable/development stack after verifying the database target and the backup contents. Never point it at a production database. The tool's confirmation is a guard against accidental use, not an authorization system.

The apply step runs `pg_restore --clean --if-exists --exit-on-error --single-transaction`, so a failure halfway through rolls back and leaves the development database as it was instead of dropped and half-restored. That is only possible because the migrations build no `CONCURRENTLY` indexes; a migration that needs one would have to be restored outside this helper.

## Verification boundary

Unit tests mock the Compose commands and verify archive validation, atomic backup behavior, file permissions, refusal to overwrite, the restore confirmation gate, and timeout handling for dump, validation and restore. The full backup/restore drill has **not** been run in this sandbox because Docker/Compose is absent. Before any pilot, perform and document a backup followed by an actual restore and application health check in the approved Proxmox staging VM; separately design production backup/encryption/retention controls.
