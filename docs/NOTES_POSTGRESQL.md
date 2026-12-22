# Phase 2B.2 — PostgreSQL database compatibility and rehearsal

Decision: keep SQLite for standalone/default installations and existing
production until an approved migration. Prefer PostgreSQL for the eventual
multiuser server; keep files and uploads outside the database. No live migration
or owner activation is part of this implementation.

## Runtime

Install the optional driver profile in the Notes virtual environment:
```sh
python -m pip install -r requirements-postgresql.txt
```
Set the service's protected environment variable
`NOTES_DATABASE_URI=postgresql+psycopg://...` (use an actual dedicated
database and restricted application account; never commit credentials).
SQLite continues to use existing requirements and defaults. PostgreSQL creates
the current schema in an empty dedicated schema using a transaction and advisory
lock. It rejects incomplete or mismatched columns, types, PKs and FKs rather
than attempting a destructive generic schema upgrade. Explicit migrations will
be required for later schema changes. Current runtime needs DDL privileges for
initial schema creation/index check; separate migration/runtime roles and
database-level row security are future ACL/hardening work, not enabled here.

IDs use PostgreSQL BIGINT and SQLite INTEGER. The PostgreSQL branch uses
transaction-scoped advisory locks to serialize library structural writes;
concurrent document mutation is conservative in this increment. Search uses
`simple` PostgreSQL text configuration, a GIN expression index, native ranking
and scope-before-limit; fallback uses case-insensitive literal/attachment
matching. SQLite FTS5 remains unchanged. Tokenization, ranking and prefix
matching are not identical. PostgreSQL's native text-search size/lexeme limits
and nonrepresentable source strings must be assessed on an isolated copy.
Do not introduce pgvector or row-level security before the basic migration
and permission boundaries are accepted.

## Copy procedure (offline rehearsal first)

1. Verify Phase 2B.1 deployed/compatible on a **copy**, and take a current
   consistent SQLite backup and matching uploads. Do not point the migration
   at a running application database; use its verified backup. Keep legacy
   static images, settings, UDA config and asset releases in the full backup.
2. Validate offline with the current code (no PG connection or write):
   ```sh
   python -m notes_app.migrate_postgres --source /path/to/backup/notes.db --uploads /path/to/backup/uploads
   ```
   The source is opened read-only. SQLite integrity, schema, typed values,
   foreign keys, hierarchy, ownership and file existence/sizes are validated.
   Attachment SHA-256 digests are calculated; compare against the verified
   backup manifest separately if available. The helper intentionally refuses
   NUL text, orphans, invalid dates/IDs or incompatible schema; fix only
   in an isolated copy with explicit review.
3. Provision a dedicated empty PostgreSQL database/schema with a non-superuser
   account. Do not launch Notes against it before import (startup would
   initialise it). Set `NOTES_MIGRATION_TARGET_URI` securely in the shell
   environment, not in Git or shell history. Then:
   ```sh
   python -m notes_app.migrate_postgres --source /path/to/backup/notes.db --uploads /path/to/backup/uploads --apply
   ```
   The tool checks the target has no tables/views/sequences, creates schema,
   inserts explicit IDs, resets identity sequences, compares all copied
   values and counts, and commits once. Failure rolls back target DDL/data;
   sequences belong to the newly created schema. No source files or
   attachments are modified and no target data is overwritten.
4. Point a separate rehearsal Notes process at the resulting PG database and
   a copied upload directory. If workspace ownership was provisioned, use
   the same verified owner configuration; never disable owner restrictions.
   Verify note/section/attachment/revision/tag/workspace counts, content,
   original IDs, new IDs, search including scope, import, moves, revision
   restore, backups, AI context and the v2/v3 UI. Run both SQLite and PG
   acceptance tests. Keep the original SQLite database and upload backup.
5. Production cutover requires explicit approval, a fresh consistent backup,
   pause writes/stop the service, repeat copy into a clean dedicated target,
   compare counts and file hashes, update only protected deployment
   configuration and run UDA health and browser acceptance. Keep both
   DB configurations recoverable. Do not switch back to SQLite after
   PostgreSQL writes without a separately validated reconciliation/export;
   reverse migration is not implemented. A pre-write rollback can restore
   the source and original configuration. Record every gate in DEVELOPMENT.md.

## ForgeBridge

Existing Notes CI 1.1 remains unchanged; the optional driver is separate
from the dependency list that the offline CI image verifies. Ordinary
`pytest` runs SQLite regression and source migration dry-run tests and
skips three live PostgreSQL tests unless an explicit isolated test URI is set.
Never count these skips as PostgreSQL acceptance.

A new *approved* integration image/plan will need PostgreSQL server binaries
(initdb, pg_ctl, createdb) and the optional psycopg 3 wheel/dependencies
preinstalled; no access to the production database or network is necessary.
The entry point is:
```sh
bash scripts/test-postgresql.sh
```
It creates a temporary cluster with a private Unix socket (no TCP),
synthetic notes, randomly named test schemas, and shuts down/removes
the cluster. Run as the unprivileged ForgeBridge worker, not root; ensure
/tmp is writable and sufficiently sized for the PostgreSQL data directory.
The existing 512 MB container image limit and tmpfs capacity must be
independently tested before selecting a replacement image. No image
building, image approval or registry changes have been performed.

For an existing **disposable** PG test database with name beginning
`notes_test`, explicit `NOTES_TEST_POSTGRES_URI` may also be supplied to
`python -m pytest -q tests/test_postgresql_live.py`; the tests create and
drop only their own random schemas. Do not use production.


Phase 2B.3B.1 adds only the access-plan audit table. PostgreSQL startup validates
the pre-existing schema under its schema lock before adding this one table.
The new live regression covers this upgrade and the owner-only staged roster.
For SQLite-to-PostgreSQL copying, migrate an isolated backup to the current
Notes schema first, so the full audit table can be validated and copied.
