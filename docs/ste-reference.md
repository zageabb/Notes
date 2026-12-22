# STE vocabulary review (Phase 6A)

In Notes v3, open **Review → STE vocabulary check**. Import a reference that you
are entitled to store and process. Notes does not distribute an ASD-STE100
dictionary, convert the standard's PDF, verify its authenticity or certify
compliance. An owner must explicitly confirm import/replacement. The source
and issue are user declarations. The reference includes a SHA-256 digest and
revision number; replacing it invalidates the displayed report. Back up before
replacement. The private database and Notes backup include the imported
reference: protect these files in accordance with its licence.

The reference is UTF-8 JSON. For illustration only (not normative data):

```json
{
  "format": "notes-ste-reference-v1",
  "issue": "Synthetic example — not ASD-STE100",
  "source": "Example data",
  "entries": [
    {
      "word": "sample",
      "part_of_speech": "noun",
      "status": "allowed",
      "meaning": "Example only",
      "forms": ["samples"],
      "alternatives": []
    }
  ]
}
```

Each entry must contain these six fields: word, part_of_speech, status,
meaning, forms and alternatives. Use allowed or not_allowed for status.
Include exact forms rather than relying on automatic stemming. Multiple senses
may be represented by multiple entries; contradictory statuses require review.
Up to 30,000 entries, 5 MiB serialized data, and eight words per term/form.

Select a document, including an unsaved draft, and check its Markdown body.
Filter by finding, inspect the imported reference evidence and custom entry
status, or select a source position to locate a word. Matching is casefolded
NFKC with explicit forms; contiguous phrases are grouped, not silently omitted.
A custom phrase cannot override a reference word; custom approval is not
normative approval. No automatic edits occur. Results with no reference loaded
are identified as such, not labelled violations. Numbers/identifiers are
separate. Only literal matches are detected; context, capitalisation,
grammatical role and meaning are not verified. Markdown fences, indented
lines, inline code, destinations, URLs, comments and tags are conservatively
masked; unusual/nested markup can be over- or under-included. Report counts
are word occurrences, not a compliance percentage. Documents exceeding
100,000 characters, 10,000 tokens or 5 MiB report size must be split for review.
Document titles and attachments are not checked.

The optional assistant checkbox includes current saved document lexical
findings in the existing configured AI request (up to 30 distinct findings
and 6,000 characters of findings plus reference metadata). It is off by
default. Only matching alternatives, not the full reference, are supplied.
The assistant cannot modify the reference or document automatically; its
rewrite proposal must be reviewed and applied using the current approval flow.
AI is not needed for local checking. Phase 6B will add writing-rule checks and
contextual review; independent technical-author acceptance remains required.
