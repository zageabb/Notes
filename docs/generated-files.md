# Phase 8D — Generated files

## Prerequisites

Use the isolated Python runtime only after the administrator completes the
[rootless Podman acceptance tests](isolated-python.md) and enables the runtime.
The bounded Python runtime cannot generate files. No container changes are
necessary for the file protocol. Available Python packages depend on the
approved image.

## Generate a file

1. Open Review → Python Script Studio.
2. Select Isolated Python and one or more existing documents.
3. Enter the script. For example:

```python
import csv
import io

for doc in documents:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Document ID", "Character count"])
    writer.writerow([doc["id"], len(doc["content"])])
    attach(doc["id"], "report.csv", output.getvalue())
```

4. Approve the script preview.
5. Examine the target document, file name, byte count and SHA-256 digest.
   For a text file, open Review file text. To review the exact bytes,
   select Download file for review. Do not open an untrusted file.
6. Select the approval checkbox. Select Apply approved plan.
7. Use the attachment link in the result. The result identifies each
   attachment and its digest.

The script can use `attach(note_id, filename, data)` with UTF-8 text or bytes.
It can also read bytes from its own temporary files. No host path is accepted.
Phase 8F permits a combined plan. Select a destination and use the reference
returned by create, merge or split to attach files to the new output:

```python
output = create("Inspection report", "# Results")
attach(output, "results.csv", "Item,Status\n1,Pass\n")
```

You can also update selected documents and attach files to them in the same
plan. Review all document changes and files before one approval.

## Limits

- Four files per plan. 128 KiB per file, 256 KiB total.
- Selected existing documents or references to earlier new outputs only. No file replacement, copying or deletion. Maximum 20 operations in total.
- Text: TXT, MD, CSV, JSON, LOG. Valid UTF-8, no NUL characters.
- Binary: PDF, DOCX, XLSX, PPTX, PNG, JPG, JPEG, WEBP.
- Binary files are opaque downloads. No format certification, malware scan,
  or binary text extraction is provided. Inspect files in a safe viewer.
- A file name must contain only the allowed ASCII letters, digits, spaces,
  underscores, dots and hyphens, with an allowed extension. No path separators.
- The existing 20-minute approval lifetime and runner output limits apply.

## Storage and recovery

The pending plan stores the exact file bytes in base64, the size and SHA-256.
No upload file or attachment record exists before approval. The digest covers
the full proposal. Apply checks the selected document snapshots again and
does not execute the script again. It writes only new private files, with
server-generated names. All document changes, attachment records and the receipt are committed
in one database transaction. The file bytes and directory entries are synced
before that transaction commits. Text is searchable after approval.

If preparation fails, the transaction rolls back and new files are removed
where possible. If the process stops before the database commit, a private
unreferenced file can remain. Retrying the same pending plan verifies the
file bytes before reuse; it never overwrites a different file. If commit
status is uncertain, reopen the plan before retrying. A completed plan
returns its original receipt. The administrator can remove unreferenced
script-prefixed files from a verified backup copy after checking all
attachment records and pending plans. Never delete an upload directory.

Discard an unapplied plan to remove the staged bytes from its active database
record. Database journals and backups can retain old data. Keep backups
private. Applied files are included in normal backups and SQL migration.
## Undo a file plan (Phase 8E)

1. Open Review → Python Script Studio → Recent operation plans.
2. Open the applied file plan. Review the attachment names and SHA-256 values.
3. Select the undo approval checkbox. Select Undo approved batch.

The server checks all attachment IDs, document IDs, server file names, sizes,
and file hashes before it removes any attachment record. The same checks
protect the receipt download link from reuse of an attachment ID. Undo
removes only the generated attachment records in one database transaction.
It does not change document text, location, revisions, or other attachments.
If any generated attachment or file is missing or different, undo stops.
This also works for Phase 8D receipts that still have their original files.

After a confirmed commit, the server removes the exact private files.
It does not remove files during an uncertain database commit. If a removal
fails, the receipt shows that cleanup is pending. Approve Retry file cleanup
to attempt removal again. Changed or unsafe files stay in storage for
administrator review. A successfully undone receipt does not provide a
download link. This is removal, not a file restore or redo operation.
Keep a backup if you need the removed files later.

Real Podman, live PostgreSQL and production acceptance are required before
promotion. No new tables, dependencies or image changes are introduced.

## Combined plan undo (Phase 8F)

The same approval restores updated documents, moves created documents to
Trash and detaches the generated files. If any affected document or location
has changed, or a generated file is missing or different, the entire undo
is blocked. File removal and retry follow the same procedure as Phase 8E.
