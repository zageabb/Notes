# AI document operations — Phase 7A

Open Notes v3 → Review → **AI document operations**. Select up to eight
active saved documents (the current document is selected initially, if
available in navigation). Choose an existing notebook or nested section
if the operation creates or moves documents. Enter instructions, and
explicitly approve sending the selected document bodies, titles, identifiers,
locations and instruction to the configured model. No attachments, other
notes, external tools or database credentials are included.

The model proposes a JSON batch of at most twelve operations. It may:

- create Markdown documents in the selected destination;
- rename, replace the complete Markdown body of, or move selected documents;
- combine these operations across multiple selected documents.

It cannot choose unselected documents or another destination, delete files,
move sections, alter dictionaries or execute code. Those additional operations
are separate future increments. Documents in Archive/Trash and unassigned
documents without a valid notebook are not eligible. Limits are eight sources,
24,000 characters per body, 80,000 combined source/proposal characters and
4,000 instruction characters. Oversized sources are rejected rather than
silently truncated. These are batch safety limits, not model context guarantees.

The server validates the batch and stores a private immutable proposal with a
SHA-256 digest. Review the original and proposed content, source and destination
paths, and all operations. Explicitly approve the entire plan, or discard it.
Applying changes commits **one atomic transaction**, not one request per note.
The server rechecks the whole selected source snapshot and destination path
under its existing structure-write lock, including during plan generation.
A stale source or renamed/moved destination requires a fresh plan. No
operations are executed by the model. Retrying an already applied approval
returns the original result without duplicate creation.

A plan expires after 20 minutes. Pending plans can be reopened from recent
history; there is a maximum of 20 pending plans. Applied/discarded proposals
drop their payload and keep a receipt (document IDs, operation, title and
recovery revision for updates). Expired payloads are withheld and cleared when
discarded or on subsequent successful plan generation. The private database
stores the pending Markdown; protect backups appropriately. The portable
Notes ZIP contains audit receipts rather than pending bodies. Owner adoption
invalidates legacy pending plans. No multiuser admission is enabled.

Each changed existing document gets a forced pre-change revision with its
former title, body, location and tags. Existing attachments and other metadata
remain attached to the document ID; newly created documents are independent and
have no copied attachments. Use existing Notes v2 revision history to recover
an existing document, or move a newly created document to Trash. A whole-batch
undo button, semantic equivalence verification, section operations, and
model-assisted merging/splitting with source archival are future work.

No CI container/dependency change. The additive plan table is supported by
SQLite and the PostgreSQL schema initialization/offline migration; backup
before deploying. Test with actual configured model and a recovered copy
before independent production acceptance.
