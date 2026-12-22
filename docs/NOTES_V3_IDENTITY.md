# Notes v3 identity and workspace access

## Phase 2A — owner-only UDA boundary (opt-in)

Reuse UDA's authenticated portal; do not copy its user database or credentials.
The UDA repository's `proxy_config.py` forwards `X-UDA-User` and
`X-UDA-Groups` from `/auth/check`. It also supports a per-application
`proxy_assertion` header sourced from Caddy's environment. Notes accepts only
the configured owner email, a matched assertion and an actual loopback peer.
Forwarded client IPs are not trusted. Groups are deliberately not used to grant
access. All routes (including v2, v3, static legacy images, attachments, search,
AI, exports and imports) are behind this guard, except the minimal GET/HEAD
`/api/health`. No identities or data are exposed by health. Absent or invalid
credentials fail closed. Other UDA users receive 403, even if allowed to open
Notes by UDA.

Browser API writes and model discovery require a non-simple
`X-Notes-Request: 1` header, exact configured Origin when supplied and same-origin
fetch metadata when supplied; Notes does not enable CORS. This prevents
cross-origin form submissions and cross-origin browser fetches. It is not an
isolation boundary against other applications on the same origin. Keep the
portal's sibling applications trusted; use a dedicated origin or enforce
equivalent isolation before enabling multiuser access. In owner mode responses
are no-store, nosniff, frame-denied and same-origin resource protected;
attachments and legacy uploaded images download rather than execute inline.
The v2 interface uses the locally built Mermaid asset instead of the CDN in
this mode (without it diagrams are unavailable in v2).

### Activation prerequisites (not performed by this PR)

1. Back up and rehearse recovery on a synthetic or authorised isolated instance,
   including both v2/v3 and private uploads. Confirm UDA currently returns the
   verified account email in its identity response and replaces client-supplied
   identity headers rather than forwarding them. Confirm the Notes upstream is
   reached from loopback and port 5063 is inaccessible from untrusted networks.
2. Generate a unique high-entropy URL-safe secret (at least 32 characters,
   e.g. 32 random bytes encoded base64url). Set it in Caddy's protected
   environment and the Notes service environment as `NOTES_UDA_ASSERTION`.
   Do not store it in Git, browsers, logs or the UDA registry.
   The Notes registry's existing UDA assertion mechanism uses:
   ```json
   {"proxy_assertion":{"header":"X-Notes-Proxy-Assertion","environment":"NOTES_UDA_ASSERTION"}}
   ```
   Caddy must replace, not append, this header after successful portal auth.
3. Set `NOTES_UDA_OWNER` to the exact intended verified portal account email,
   and `NOTES_PUBLIC_ORIGIN` to the HTTPS origin only (no path or slash).
   Set `NOTES_AUTH_MODE=uda-owner` only after the steps below are completed.
   Bad configuration stops app startup; missing or incorrect credentials block
   all protected requests. Default `legacy` leaves existing behaviour unchanged.
4. **Deployment integration blocker:** current UDA health/restart hook anonymously
   checks `/`, `/v3` and assets. Those must now return 401 without credentials.
   Do not switch production mode until registered health probes use
   `/api/health` and the deployment hook has a protected, identity-aware
   verification workflow through the actual proxy (without putting the
   owner assertion in command arguments or granting a health bypass).
5. Independent acceptance: use two synthetic UDA accounts; verify unauthenticated
   clients, spoofed identity/assertion, wrong owner, direct LAN access and
   cross-origin forms cannot access/mutate anything. Verify owner root/UDA
   v2/v3, search, import, save, revision, export and download; exercise Caddy
   header replacement, group removal and session revocation. Check actual
   browser requests, deployment and rollback. Test same-origin restrictions and
   protect the shared origin from untrusted sibling apps. The app's test client
   cannot validate the installed proxy, account revocation, or browser behaviour.
6. Never roll back to pre-gate code while assuming the owner restriction remains
   in force. First disable external ingress or enforce equivalent owner
   restriction at the portal, then restore the intended code/configuration.
   The owner gate introduces no schema change and preserves the v2 data model.

## Phase 2B onward — private workspace ACL

- Keep UDA as identity provider; map verified identities to stable internal
  account IDs. Establish a policy for renaming/reassigning UDA emails before
  sharing documents. No automatic elevation from UDA groups or a first visitor.
- Use additive workspace, membership and ownership mappings. Migrate legacy
  notes, notebooks, tags and attachments into one private owner workspace in
  an explicit backup-backed transaction, never into a shared global library.
  Revisions inherit their parent document's access.
- Centralize permission-aware queries before ranking or returning metadata,
  counts, FTS/LIKE results, exports or AI context. Verify target workspace
  membership for imports, copies, moves and new notes, and all attachment and
  revision access. Roles: owner/admin, editor, reviewer and viewer; deny by
  default, including background tasks and cached content. Scope exports to
  authorised workspace; separate global administrative backup.
- Keep the owner-only guard until route-by-route ACL tests cover every data
  access path including v2. Do not expose unrestricted legacy routes as a
  fallback when the ACL mode is enabled. A compatibility rollback in shared
  mode requires access isolation plus a data/export recovery rehearsal.
- Add concurrency-safe revision checks, audit and revocation tests before
  enabling workspace invitations. Login/revocation, trusted proxy and
  cross-origin browser acceptance remain mandatory; concurrent co-authoring
  is a later phase.

## Phase 2B.1 — private workspace adoption

This first implementation adds account, workspace and role-membership tables
and a nullable notebook workspace ID. Sections, notes and their attachments
and revisions inherit the notebook's ownership; no duplicate document content
or independent folder ownership. Tags and settings are still single-owner global
data and must be scoped or separated before admission of additional members.

Legacy mode and existing note creation remain unchanged **until** an explicit
owner provisioning action. The default legacy upgrade creates empty ownership
tables and a nullable workspace column only. There is no first-visitor claim,
no password copy, no UDA group elevation and no automatic assignment to a
second user.

After fulfilling every Phase 2A proxy/health/browser prerequisite:
1. Stop all other Notes code/processes that could access the same database.
   Verify a *current* database/attachment/config backup and rehearse on a copy.
   Do not provision on a live instance until explicitly authorised.
2. In Notes v3 while authenticated as the configured verified UDA owner,
   choose **Set up workspace**, read the warning, confirm the backup and click
   **Provision private workspace**. The equivalent authenticated API is
   POST /api/v3/workspace/bootstrap with JSON confirm=true, using the normal
   browser request marker. The endpoint is unavailable in legacy mode.
3. In one serialized SQLite transaction validate every notebook, parent chain
   and current document location (including Trash/Archive), create one local
   account, one private workspace and one owner membership, and assign all
   notebooks. Existing content IDs, files and revision rows stay unchanged.
   Invalid or inconsistent hierarchy prevents provisioning rather than silently
   repairing ownership. Retrying a successful adoption returns the existing
   workspace; a failed transaction rolls back all ownership records.
4. New notebooks inherit that workspace. Existing root/section movement,
   imports, notebook deletion and v2 interface still use the same library.
   Backup ZIP includes private account identity, workspace, membership and
   notebook ownership metadata; treat the backup as private.
5. A provisioned library requires the same verified owner and owner mode on
   restart. Neither reverting to legacy nor changing the configured owner
   will unlock it. A running same-version legacy process also rejects protected
   requests after provisioning. Older binaries cannot enforce ownership: isolate
   the service before any rollback, and use a compatible backup/reconciliation.
   Do not edit the account email in the database or reassign it in UDA. A future
   audited rebind mechanism is required to change verified account identifiers.

### Independent acceptance

- Verify legacy startup/migration and no owner provisioning in legacy mode.
- Use a copy of the actual library with one owner UDA account and another
  account; check the latter cannot see the status, bootstrap or any data/API.
- Check the backup checkbox requirement, cancel, successful explicit
  provisioning, duplicate request, reopen/restart, preserved note/section
  counts, history, attachments, search, exports, AI context and v2 interface.
- Rehearse failed provisioning, invalid configuration on restart and rollback.
  Confirm actual owner-authenticated deployment health checks, proxy header
  replacement and session revocation. This phase does not alter UDA registry
  configuration or activate owner mode.

### Phase 2B.2 — PostgreSQL compatibility first

See [database migration and acceptance](NOTES_POSTGRESQL.md).

### Phase 2B.3 — route-by-route ACL and workspace sharing

Do not create additional accounts/workspaces or invitations in 2B.1. Future
work must establish workspace-aware query paths, per-workspace Inbox/notebook
and tag naming, workspace-level settings and scoped exports, stable account
rebind/revocation policy and server-enforced role permissions for every v2/v3
route, background operation, file and AI context before admitting members.
Cross-workspace moves require both source and target authorization, preserving
the section subtree and owner audit. Multiuser remains false throughout 2B.1.


#### Phase 2B.3A — enforce workspace query boundaries while owner-only

The verified owner request binds the adopted workspace ID server-side. Client
identifiers do not select a workspace. Notebook ownership constrains sections,
notes, note-derived attachments/revisions and visible tag lists. Scoped lookups
are used for reads, edits, section and notebook operations, AI retrieval and
document exports. SQLite FTS filters workspace before its ranking limit.
Legacy/unadopted owner requests retain their existing behavior.

The provisional capability policy explicitly maps each current route; a new
unmapped endpoint is denied by default in owner mode. Owner has all capabilities;
admin can read/edit/organize/use AI, editor can read/edit/use AI, reviewer and
viewer can read. Permanent purge, legacy v2 shell/static assets, workspace
adoption, global AI settings/model discovery and ZIP backup remain owner-only.
Review comments and role-specific interfaces are not implemented. The owner gate
still denies every other principal; the policy is not a multiuser entry point.

The ZIP contains visible document records and associated files; ownership
metadata remains administrative and global in the single-owner design. A full
offline database and file backup is still required for recovery. Global notebook
and tag naming, settings, legacy image ownership, account lifecycle, invitations,
role changes/revocation, cross-workspace transfer and auditing require further
work before enabling other users. No schema change or production activation.

#### Phase 2B.3B.1 — planned member roles and audit

After private workspace adoption, the owner can open Private workspace and
prepare intended members (administrator/editor/reviewer/viewer), amend a role,
or withdraw a plan. Every change requires explicit confirmation and the latest
event ID; conflicting edits require refresh. The event history includes owner
account ID, UTC timestamp, prior role and intended role. The UI shows the latest
50 events and up to 100 distinct planned identities; the backup ZIP contains
the complete workspace audit stream. Withdrawn entries remain in history.

These records are not members or invitations. They neither provision accounts
nor participate in authentication or permission checks. The existing owner
gate remains unchanged; all other verified UDA principals still receive 403.
Do not activate sharing until settings/naming, assets, membership lifecycle,
revocation and independent proxy/browser/real PostgreSQL acceptance are ready.
The new table is additive; keep a full offline backup before deployment. Old
versions do not understand the access-plan audit, so preserve the full database
and reconcile changes before any version rollback.
