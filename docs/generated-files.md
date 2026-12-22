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
The file plan must contain only attachment operations. To create a document
and attach a file, first create the document, then run a separate file plan.

## Limits

- Four files per plan. 128 KiB per file, 256 KiB total.
- Selected existing documents only. No replacement, copying or deletion.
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
server-generated names. All attachment records and the receipt are committed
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
To reverse an applied file plan, use the receipt and remove only the listed
attachments in Notes v2. Automatic batch undo is not provided in this phase.

Real Podman, live PostgreSQL and production acceptance are required before
promotion. No new tables, dependencies or image changes are introduced.
