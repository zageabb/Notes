# Phase 8C — reusable Python scripts

Use Review → Python Script Studio → Saved script library. Enter source in the
existing editor and save with a name, category and description. Search and load
scripts, choose a historical version, edit and save a new version or save as a
separate script. Save is storage only; it does not execute or check syntax.
Archive by saving a version with Archive selected; restore by loading a version
and saving a new active version. History is retained. Limits are 60 scripts per
workspace, 30 immutable versions per script, 12,000 source characters.
A concurrent update rejects stale saves rather than overwriting the latest.

The loaded version's exact source, SHA-256 and runtime are checked on preview;
editing the source or runtime detaches it from the saved version. A saved
preview records script ID and version in the same approval-bound operation plan
and audit receipt. An archived script cannot be previewed as a saved version.
Selecting the isolated runtime still requires independently accepted and enabled
Podman configuration. A separate approval is required to apply the exact
previewed operations; no code is rerun on apply. Existing plan discard/undo
rules apply.

## AI

The opt-in checkbox enables recommendations from the latest active version.
Explicitly send the task and eligible names, descriptions, categories, IDs,
versions and runtimes to the configured AI. Never put secrets in metadata or
instructions. Source and document bodies are not included. The model may only
recommend one eligible ID or no match; changed or archived entries are rejected.
Load the recommendation explicitly, inspect the source and approve preview as
normal. The model cannot save, run, apply or silently alter the catalogue.

## Persistence and recovery

Two additive tables (notes_saved_script and notes_saved_script_version) support
SQLite and PostgreSQL; workspace bootstrap adopts existing legacy scripts with
the library. Backups include source and all versions; SQL migration validates
history, workspace and source digests. Use private storage for backups.
Owner-only API follows existing authentication and CSRF policy. Legacy mode
retains its existing trusted-network assumptions. No additional users activated.
No new dependencies, production container changes or v2 routing changes.

## API

- GET/POST /api/v3/scripts/library — list metadata or create.
- GET/POST /api/v3/scripts/library/{id} — detail or append with expected_version.
- GET /api/v3/scripts/library/{id}/versions/{version} — historical source.
- POST /api/v3/scripts/library/recommend — instruction and confirm_send.
- Existing preview endpoints accept optional saved_script containing id/version.

Generated file and attachment promotion remains Phase 8D, separate from this
catalogue; real isolated runner acceptance is still required.
