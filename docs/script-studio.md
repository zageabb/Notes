# Python Script Studio — Phase 8A

Open Notes v3 → Review → **Python Script Studio**. Select saved documents
(maximum 12) and an existing notebook/section destination for any created or
moved documents. Editing is local, and no AI is required. Open or save .py
files to keep reusable scripts on your own device, or save immutable versions in the [script library](script-library.md).

## Document SDK

The initial runtime accepts a deliberately bounded **subset of Python syntax**.
It interprets an allowlisted AST with inert data only, not arbitrary Python
bytecode, and does not use eval, exec, imports, subprocesses, external packages,
filesystem or network access. This is not a security claim about running
general-purpose Python; that remains a separate isolated-runner increment.

- `documents`: selected active documents, in selection order, each with
  `id`, `title` and `content`. No attachment bodies, other library data,
  database objects or service credentials.
- `create(title, content)`: propose a new Markdown document in the selected
  destination.
- `update(id, title=..., content=..., move=True)`: propose one update per
  selected document. All keyword fields are optional; omit unchanged fields.
  Movement requires a selected destination.
- Assignments to ordinary variable names; `for` over documents or bounded
  lists; `if` / `else`; simple scalar comparisons and Boolean expressions;
  addition of strings or integers; scalar list/tuple literals; indexing and
  simple slices; simple f-strings without formatting/conversion; `len`, `str`.
- String methods: `strip`, `lstrip`, `rstrip`, `lower`, `upper`,
  `casefold` (no arguments); `replace(old, new)`; `split()` or
  `split(separator)`; `splitlines()`; `join(values)`; `startswith(text)`,
  `endswith(text)`. No arbitrary attribute access, functions, package imports,
  while loops, comprehensions, mutation of document dictionaries or deletion.

### Examples

Normalise a phrase across selected documents, retaining all other text:

```python
for doc in documents:
    new_body = doc["content"].replace("OLD TERM", "NEW TERM")
    if new_body != doc["content"]:
        update(doc["id"], content=new_body)
```

Create a Markdown report (choose a destination first):

```python
body = "# Selected documents\n"
for doc in documents:
    body = body + f"\n- {doc['title']}\n"
create("Document register", body)
```

Move selected documents and prefix titles:

```python
for doc in documents:
    update(doc["id"], title="Reviewed - " + doc["title"], move=True)
```

## Preview and approval

Approve running the script against the selected data. This generates only an
immutable plan, reusing the existing document-operation transaction boundary.
Compare the original and proposed titles, bodies and destinations. Only
explicit approval of that exact plan digest commits all changes. A changed
source or destination invalidates the plan. No partial writes or execution
at apply time; scripts cannot silently change documents. Existing document
revisions and attachments are preserved; document-only undo is available
when unchanged.

Up to 12,000 source characters, 1,000 AST nodes, 4,000 evaluated steps,
4 million text-work units, 64 variables, 512 list items, 48,000 intermediate
text characters. Existing plan limits apply: 20 operations, 24,000 characters
per output document, 120,000 total; 20 pending plans and 20-minute expiry.
Oversized operations are rejected, not truncated. The plan records runtime
version and script SHA-256, not the script source. Applied receipts retain
provenance; terminal plan payloads are scrubbed as before.

## AI drafting

Expand **Draft script with AI** and enter instructions. The explicit send
button submits the instructions and static SDK guidance to the configured
model, not selected document contents or titles. It replaces the editor with
an untrusted draft. The user reviews, edits and approves local preview
separately; generated scripts never run automatically. Unsupported syntax
or failed preview can be corrected manually. Real-model usefulness depends
on the selected model; test before use on important documents.

## Optional isolated execution (Phase 8B)

Phase 8B implements an opt-in rootless Podman runtime for general Python,
imports and staged selected document values, with separate containment and
explicit approval. It is disabled until independently accepted. See
[isolated runner](isolated-python.md). The Phase 8C script catalogue supports both runtimes. Phase 8D adds [generated file attachments](generated-files.md) for the isolated runtime. The bounded runtime and v2 remain unchanged; no new dependencies or CI image changes.
