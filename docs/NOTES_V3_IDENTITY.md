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
