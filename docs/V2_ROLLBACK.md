# Rehearsal and recovery: Notes v2 to v3

**Do not deploy development branches directly to production.** Phase 1 opt-in preview was separately approved and deployed at merge 225488316d803a7d29877f60de94f7416498015f; keep v2 root available and separately verify Phase 1.1 before deployment. The exact v2 source is retained as branch `v2-rollback` at `39006f3715f5bbfe68b2058383c0c052bcec2b9f`. Phase 1 is merged into main; v2 rollback is preserved. Verify the running production revision before any deployment; the branch preserves repository main, not an observed server checkout.

Phase 1 has no schema changes. A v3 note is still the v2 Markdown note, and the same metadata/attachments API is used. To return to v2 during the preview, save or discard edits and click **Notes v2**, or open the existing app root `/` (UDA: `/apps/notes/`). No restart or database restore is required. V3 is optional at `/v3` (UDA: `/apps/notes/v3`).

## Build an isolated development copy

From the feature checkout, install dependencies into a local virtual environment:
```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
cd frontend
npm ci --no-audit --no-fund
npm test
npm run build
cd ..
python -m pytest -q
```
Node 22+ is required; Node 24 is the tested build target. Use a test database/upload folder separate from the production store (do not reuse the registered port 5063). Example:
```sh
mkdir -p instance/v3-test/uploads
NOTES_HOST=127.0.0.1 NOTES_PORT=15063 \
NOTES_DATABASE_URI="sqlite:///$(pwd)/instance/v3-test/notes.db" \
NOTES_UPLOAD_FOLDER="$(pwd)/instance/v3-test/uploads" python app.py
```
Open http://127.0.0.1:15063/v3. This starts with a separate test database, not production notes.

## Production backup and rollback gate (future)

1. Verify actual checkout, configured DB/upload paths, instance directory, systemd/UDA config and running git revision. Record exact revision and back up runtime settings including any external paths. Do not commit private data.
2. In a maintenance window stop the Notes service and any other writers; confirm backup storage and free space. Copy the complete `instance/` directory and any separate database/upload directories (including SQLite sidecar files when present). Also retain a native SQLite consistent backup and an app ZIP export. Record hashes and verify the SQLite integrity and file counts on copies.
3. Restore a **copy** into an isolated checkout of the saved v2 revision. Test opening notes, attachments, search, revision history and startup. Never test restore by replacing live data.
4. Build and test v3 against a separate copy. Compare counts, content, tags, revisions and attachment hashes. Confirm the v2 interface is still functional in phase 1.
5. Only after explicit approval deploy the tested revision via UDA. Keep the old release and backup pinned.
6. For phase 1, reverting the frontend needs only the v2 root route. To roll back the code release, stop the service, make another backup, redeploy the recorded v2 revision through the existing deployment procedure and restart. Do not reset or erase uncommitted user files.
7. For later incompatible schema changes, **do not just point v2 at a v3 database**: verify downgrade support or restore the pre-v3 backup to a separate location. Preserve post-upgrade data and reconcile/export it before switching; restoring an older snapshot alone discards later edits.

## Independent acceptance checklist

- V2 root and all existing tests pass.
- Build and serve V3 root + UDA prefix; no CDN requests for the V3 preview.
- Create, save, reopen and search documents, switch notebooks without losing edits.
- Insert a table, code and Mermaid; verify preview and export Markdown source.
- Handle invalid Mermaid gracefully; retain source.
- Use a copy of v2 data; compare revisions and attachment bytes.
- AI proposal on A cannot apply to B, to an edited draft, or after stale revision.
- Cancel/reject proposal; no persistence until explicit save.
- Test screen resizing, keyboard accessibility, dark mode and legacy fallback.
- Record ForgeBridge test receipt separately; do not claim production acceptance from build success.

ForgeBridge: configure the existing approved Node+Python CI image with Python requirements installed and the exact frontend lockfile npm tarballs cached. Run `bash scripts/test-v3.sh` in the clean checkout; its npm installation is explicitly offline. If the worker lacks the prepared cache or Node, do not permit arbitrary Internet access or claim a pass; prepare a pinned image separately and rerun.

Repeatable local browser smoke (after the frontend build, with an installed Chromium or Chrome):
```sh
# With the Python venv activated and npm dependencies installed:
PLAYWRIGHT_CHROMIUM_EXECUTABLE=/path/to/chrome bash scripts/test-v3-browser.sh
```
The wrapper creates an isolated temporary database and upload folder, allocates a free loopback port, verifies create/save/reopen, tables, highlighted code, Mermaid **node labels**, and v2 fallback, then removes only its own temporary fixture directory. It never targets the production server. `NOTES_TEST_SCREENSHOT` optionally saves a screenshot of the synthetic document. `NOTES_TEST_CHROMIUM_NO_SANDBOX=1` is only for disposable trusted test containers where Chromium cannot use its sandbox, never general or production browsing.
