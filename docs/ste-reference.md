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

## Phase 6B: writing profiles and AI rewrite

Choose **Procedural** or **Descriptive** in Review → STE vocabulary check.
The same source snapshot supplies lexical and writing findings, with
independent tabs and exact source selections. The writing profile is selected
by the author; the application does not infer it for mixed documents.

The initial review aids use the public Issue 9 numerical targets in
[ASD-STE100, Part 1, sections 5 and 6](https://www.asd-ste100.org/assets/files/ASD-STE100_ISSUE9.pdf):
20/25 words for procedural/descriptive sentences, respectively, and six
sentences per descriptive paragraph (5.1, 6.3, 6.6). The application uses an
approximate token and sentence counter, **not** the complete standard's word
counting method. Ordinary punctuation, common abbreviations, decimal numbers,
paragraph breaks and simple list items are handled heuristically. Headings
and detected pipe tables retain vocabulary review but are excluded from
writing metrics. Unusual Markdown, nested lists, continuation lines, technical
notations and abbreviations can produce false positives or omissions.
The 1,000-result display limit is explicit, with total counts retained.

The contextual checks flag possible passive constructions, procedural opening
words with only non-verb imported senses, possible second actions after
"and" where the imported dictionary lists a verb, and multiple imported
POS/meaning senses. They are **review candidates**, not confirmed rule
violations or contextual POS tagging. The full rules and authoritative
dictionary are not bundled. No safety-critical content or semantic equivalence
is certified. Use the authorized standard and a qualified technical reviewer.

For AI assistance, explicitly approve sending the saved body and matching
reference evidence to the configured AI, then request **Propose STE rewrite**.
This dedicated route rejects stale source or deleted notes and refuses bodies
over 18,000 characters rather than sending a truncated document. It sends
only the current body, bounded matching lexical evidence (up to 60 distinct
matches / 12,000 characters), and up to 30 writing findings. No attachments,
other notes or entire reference pack are included. The model produces a
complete Markdown proposal; before/after checks use the same reference and
custom-term snapshot. Numeric changes and detected excluded-Markdown changes
are flagged, but these are not a complete integrity check.

Inspect the original and proposed body, findings and warnings. Explicitly
acknowledge the review and apply to the draft; save separately to commit a
revision. The proposal is bound to the original note revision and draft.
Rejecting it leaves content unchanged. The model has no direct write access.
The local checker works without a model or network. Real model outputs and
authorized-reference acceptance remain independent tests.
