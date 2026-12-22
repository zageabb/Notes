# Notes v3 comparison acceptance (DEV-029H)

Run this in an isolated checkout with the normal Notes development dependencies installed. Do not run this against the production Notes library. No CI container update, UDA configuration change, live database or external model is required for the loopback fixture.

## 1. Regression and loopback acceptance

Use the existing Python environment, Node.js 22 and an installed Chromium browser. Build the frontend before the browser checks.

```bash
python -m pytest -q
(cd frontend && npm ci --no-audit --no-fund && npm test && npm run build)
export PLAYWRIGHT_CHROMIUM_EXECUTABLE=/usr/bin/chromium
bash scripts/test-v3-browser.sh
bash scripts/test-v3-comparison.sh
```

The first runner covers the wider workspace and simulated AI responses. The second creates a private temporary SQLite library, starts a loopback synthetic Ollama provider and serves the real Notes application through a simulated UDA prefix. It removes the fixture and stops both services at exit. It never uses the configured external model.

The second runner checks:
- bare backend requests and writes with missing approval marker or wrong Origin are refused;
- authenticated navigation and static assets work at the mounted prefix;
- real HTTP NDJSON rewrite and stop keep the saved original unchanged;
- incomplete proposals cannot be applied without review, and explicit server recovery survives closing the page;
- an updated source makes the prior recovery stale, with no content returned;
- history loads a previous revision without changing current metadata;
- selected donor changes apply only to the target draft, Save commits the selected changes and creates a recovery snapshot, and the donor remains unchanged;
- the stale server draft can be deleted and Notes v2 remains accessible.

The synthetic proxy is not Caddy or UDA, and the synthetic provider is not a language model. A passing result is not proof of either production integration. The runner does not test concurrent editing or multiuser sharing.

## 2. Independent UDA and live model checks

With authorization, create or use a separate disposable Notes instance with its own database, attachments and recovery directory. Use synthetic documents only. Configure its real UDA owner authentication and approved Ollama model according to the deployment instructions. Do not enable new features or change production settings to perform these checks.

- [ ] Verify the signed-in owner's access under the real HTTPS application prefix, the unauthenticated backend refusal and cross-origin write rejection.
- [ ] Create two test documents with headings, prose, a table, an equation, a code block and a Mermaid diagram.
- [ ] Ask the live model to rewrite one document. Check progressive output (or record a proxy buffering issue), original read-only protection, preview in each pane, independent scrolling, bidirectional sync, resize and fullscreen.
- [ ] Ask for a second rewrite of the proposal. Confirm its output is in Compare, not the chat sidebar. Stop a longer request before completion. Confirm the partial draft stays incomplete until approved.
- [ ] Save a server recovery draft, reload or reopen, recover it, then edit the original in a separate authorized view. Confirm stale recovery and stale application are blocked.
- [ ] Compare saved history and the second document. Select only one change and apply it, confirm the database is unchanged until Save, confirm the donor remains unchanged, and verify the prior revision. Try Save as new separately with attachments on the source and verify the attachment behavior documented in README.
- [ ] Check Markdown, DOCX and PDF export of an approved saved document, STE evidence review and Notes v2 fallback.
- [ ] Delete the disposable data and record results, tested commit, model, browser, proxy configuration and any limitations. Never include private document contents, authentication assertions or tokens in logs.

## 3. Acceptance record

DEV-029H adds this procedure and a runnable loopback test. The local reset environment supports the pure Python and TypeScript unit tests, but does not contain the installed Flask or frontend dependencies. The full browser runner, ForgeBridge exact-head CI passed for PR #43 (d9400b16ce7163648040ef754245b22d86b6dd3f), merged at 87dac35c0a44ad0bcf48c8cfb803c0127ec8db5e. Actual browser and UDA/live model results must be recorded separately. Leave parent DEV-029 acceptance open until the evidence exists.
