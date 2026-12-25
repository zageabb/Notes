# Notes Roadmap

## v2.0.0 — implemented

- [x] preserve/migrate v1 notes
- [x] three-pane responsive workspace
- [x] resizable side panes
- [x] notebooks and tags
- [x] pinned/favourite/archive/Trash views
- [x] Markdown preview and Mermaid support
- [x] FTS5 search + fallback
- [x] multi-format attachments and text extraction
- [x] autosave
- [x] revision history and restore
- [x] Ollama setup/model discovery/test
- [x] current/all-notes AI chat
- [x] review-first AI skills and proposals
- [x] Markdown note export
- [x] complete ZIP backup
- [x] dark/light theme
- [x] health endpoint and tests

## v2.1 — knowledge layer

- [ ] embedding-backed semantic search with lexical/semantic hybrid ranking
- [ ] explicit `[[Wiki Links]]` and backlinks
- [ ] similarity-based Related Notes cards
- [ ] AI-proposed note links with Apply/Reject
- [ ] tag management/merge screen
- [ ] notebook rename/reorder/archive
- [ ] richer revision diff view instead of snapshot preview only
- [ ] offline-bundled Mermaid rather than CDN delivery
- [ ] image paste/clipboard capture
- [ ] drag/drop multiple attachments
- [ ] import Markdown folders and ZIP notebook packages
- [ ] restore workflow for complete backup ZIPs

## v2.2 — capture/research integrations

- [ ] General Search research action that saves cited Markdown into Notes
- [ ] URL/web clipping with retrieval date and source metadata
- [ ] Whisper voice-note/transcription integration
- [ ] EML/MSG extraction using the shared document tooling
- [ ] optional localLLM GGUF provider alongside Ollama
- [ ] optional Context Studio send/copy action

## production hardening before Internet exposure

- [ ] optional authentication and roles
- [ ] CSRF protection for browser mutations
- [ ] restrictive trusted-host/CORS deployment profile
- [ ] malware scanning option for uploads
- [ ] managed migration ledger and rollback tooling
- [ ] automated retained SQLite + attachment backups

## v3 — technical authoring and collaboration
- [x] Phase 1 opt-in React workspace — deployed and verified; see DEVELOPMENT.md.
- [ ] Phase 1.1 fixed workspace and notebook tree — DEV-006, merged and CI passed; browser/deployment acceptance pending.
- [ ] Phase 1.2 import Markdown files as editable documents — DEV-007, merged and CI passed; browser/deployment acceptance pending.
- [ ] Phase 1.3: recursive sections, movement, rename, section import/search/AI — DEV-009, merged and CI passed; independent deployment acceptance pending.
- [ ] Phase 2A: optional UDA owner gate and request-origin protection — DEV-008; integration and activation acceptance pending.
- [ ] Phase 2B.1: explicit private owner workspace adoption, stable account and membership — DEV-010, merged and CI passed; activation acceptance pending.
- [ ] Phase 2B.2: PostgreSQL compatibility, offline migration and real integration acceptance — DEV-011.
- [ ] Phase 2B.3A: workspace-scoped query and explicit route capability foundation — DEV-012, CI passed and merged; independent acceptance pending.
- [ ] Phase 2B.3B.1: owner-managed future access plan and audit — DEV-013, CI passed and merged; independent acceptance pending.
- [ ] DEFERRED by user — Phase 2B.3B onward: per-workspace naming/settings, file isolation, membership administration, sharing, revocation and audit; keep other users blocked until all paths are scoped and independently accepted.
- [ ] Phase 3A: structured Markdown table editor — DEV-014, CI passed and merged; independent acceptance pending.
- [ ] Phase 3B: technical block editor, local equation preview and Graphviz source — DEV-015, CI passed and merged; independent acceptance pending.
- [ ] Structured rich editor, graphical Graphviz rendering and format adapters; rich table merge/split remain later.
- [ ] Phase 3D.1: inline TeX preview with explicit delimiters and source export fallback — DEV-031, CI passed and merged; independent acceptance pending.
- [ ] Phase 3C.1: packaged Knowledge Library and built-in reference context — DEV-016, CI passed and merged; independent acceptance pending.
- [ ] Phase 4A.1: saved-document HTML, DOCX and PDF export — DEV-017; CI passed and merged; independent acceptance pending.
- [ ] Phase 4A.2: graphical Mermaid/equation/linked PNG/JPEG export and page profiles — DEV-018; CI passed and merged; independent acceptance pending.
- [ ] Phase 4A.3.1: rendered inline equation pictures in formatted HTML/Word/PDF — DEV-032, CI passed and merged; independent acceptance pending.
- [ ] Phase 4A.3 onward: editable/native technical graphics, reusable custom templates and full output parity; Graphviz rendering and DiagramBridge integration subject to separate acceptance.
- [ ] Phase 3D.2: simple strikethrough and definition-list preview/export — DEV-033, CI passed and merged; independent acceptance pending.
- [ ] Phase 3D.3: read-only task-list preview and status-preserving exports — DEV-034, CI passed and merged; independent acceptance pending.
- [ ] DEV-004: complete Markdown fixture and preview/export parity; optional interactive draft-bound task toggling and remaining extended Markdown parity remain.
- [ ] Phase 3D.4: static numbered Markdown footnotes across preview and exports — DEV-035, CI passed and merged; independent acceptance pending.
- [ ] Phase 3D.5: extended inline formatting — DEV-036, CI passed and merged; independent acceptance pending.
- [ ] Phase 3D.6: static labelled Markdown callouts — DEV-037, CI passed and merged; independent acceptance pending.
- [ ] Phase 3D.7: collapsible details/summary preview with expanded exports — DEV-038, CI passed and merged; independent acceptance pending.
- [ ] Phase 3D.8: generated contents list and explicit print breaks — DEV-039, CI passed and merged; independent acceptance pending.
- [ ] Phase 3D.9: pane-scoped clickable contents and standalone HTML anchors — DEV-040, CI passed and merged; independent acceptance pending.
- [ ] Phase 3D.10: native Word contents fields and PDF bookmarks/internal links — DEV-041, CI passed and merged; independent acceptance pending.
- [ ] Phase 3D.11: bounded source-controlled document metadata and file properties — DEV-042, CI passed and merged; independent acceptance pending.
- [ ] Phase 4A.4.1: reusable built-in export profiles, cover and branding/footer options — DEV-043, CI passed and merged; independent acceptance pending.
- [ ] Phase 4A.4.2A: browser-local named profiles, defaults and portable validated JSON — DEV-044, CI passed and merged; independent acceptance pending.
- [ ] Phase 4A.4.2B: custom colours, fonts, body size, cover alignment and live style sample — DEV-045, CI passed and merged; independent acceptance pending.
- [x] Phase 4A.4.2C: revision-bound full-document PDF print-layout preview — DEV-046, ForgeBridge passed and PR #59 merged; independent acceptance pending.
- [x] Phase 4A.4.2D: per-export corporate logo and cover summary — DEV-047, ForgeBridge passed and PR #60 merged; independent acceptance pending.
- [x] Phase 4A.4.2E: reusable corporate branding and cover summary in named profiles — DEV-048, ForgeBridge passed and PR #61 merged; independent acceptance pending.
- [x] Phase 4A.4.2F: cover layout variants and subtitle — DEV-049, ForgeBridge passed and PR #62 merged; independent acceptance pending.
- [x] Phase 4A.4.2G: running headers and footers — DEV-050, ForgeBridge passed and PR #63 merged; independent acceptance pending.
- [ ] Phase 4A.4.2H: private server template library — DEV-051, ForgeBridge passed and merged; independent acceptance pending.
- [ ] Phase 4A.4.2I: reusable Markdown document templates — DEV-052, ForgeBridge passed and merged; independent acceptance pending.
- [ ] Phase 4A.4.2J: private server content templates — DEV-053, ForgeBridge passed and merged; independent acceptance pending.
- [ ] Phase 4A.4.2K: content template/export profile association — DEV-054, focused tests passed; CI/independent acceptance pending.
- [ ] AI-assisted template authoring and sharing.
- [ ] Phase 4A.4.2I onward: template authoring, future multiuser sharing and independent visual/deployment acceptance.
- [ ] DEV-005: searchable built-in and custom Knowledge Library, scoped versioned articles, contextual help and citation-backed AI retrieval.
- [ ] Phase 5A: library/document custom dictionary, abbreviations and approved AI terminology — DEV-019, CI/acceptance pending.
- [ ] Phase 6A: authorised ASD-STE100 local reference import and deterministic vocabulary checker with exact word offsets and review statuses.
- [ ] Phase 6B: STE writing rules, POS/meaning review and AI-assisted proposals; no certification claim.
- [ ] AI document operations and approval-bound revisions.
- [ ] Phase 8A: bounded Python-syntax Script Studio and SDK, preview/approval/undo; independent acceptance pending.
- [ ] Phase 8B: optional isolated general-purpose Python runner, selected-document staging and expanded SDK; real rootless Podman acceptance and enablement pending.
- [ ] Phase 8C: persistent script catalogue/versioning and metadata-only AI recommendations — DEV-026, CI passed and merged; independent acceptance pending.
- [ ] Phase 8D: generated file plans for selected documents — DEV-027, CI passed and merged; independent runtime acceptance pending.
- [ ] Phase 8E: generated file receipt-bound undo and retryable cleanup — DEV-028, CI passed and merged; independent acceptance pending.
- [ ] Phase 8F: combined document/attachment plans — DEV-030, CI passed and merged; independent acceptance pending.
- [ ] DEV-029A: comparison workspace foundation, CI passed and merged; independent acceptance pending.
- [ ] DEV-029B: Save as new and opt-in tab-local recovery — CI passed and merged; independent acceptance pending.
- [ ] DEV-029C: selective line-level changes and heading alignment — CI passed and merged; independent acceptance pending.
- [ ] DEV-029D: live streaming rewrite, stop and partial draft review — CI passed and merged; independent acceptance pending.
- [ ] DEV-029E: historical comparisons and selective content recovery — CI passed and merged; independent acceptance pending.
- [ ] DEV-029F: explicit server draft recovery — CI passed and merged; independent acceptance pending.
- [ ] DEV-029G: comparison of different documents — CI passed and merged; independent acceptance pending.
- [ ] DEV-029H: loopback comparison regression fixture and technical-fence preservation — CI passed and merged; full browser and independent UDA/model acceptance pending.
- [ ] Larger file outputs and file restore/redo.
- [ ] Sharing and comments; optional real-time co-authoring.
- [ ] Independent compatibility, migration and rollback acceptance before promotion.

Phase 6A is merged and ForgeBridge passed; independent acceptance remains pending. Phase 6B is merged and ForgeBridge passed; it adds selected review aids and AI proposals; full normative rule coverage, precise counting and contextual linguistic verification remain future work.
See [STE reference format and lexical review](docs/ste-reference.md).

Phase 7A merged after ForgeBridge success. Phase 7B adds recursive section operations, non-destructive merges/splits and conditional document-only undo; automatic section-batch undo and model-assisted archival remain future work. Phase 7B merged after ForgeBridge success. Phase 8A adds bounded Python-syntax Script Studio; general-purpose isolated Python (8B), script catalogue and advanced SDK remain future work. See [AI document operations](docs/ai-document-operations.md).

Phase 8A merged after ForgeBridge success. Phase 8B runner is implemented but disabled pending independent Podman acceptance; no CI or production container update.
