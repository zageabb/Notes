#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${PLAYWRIGHT_CHROMIUM_EXECUTABLE:?Set to installed Chromium/Chrome executable}"
# Keep the server and all mutations isolated in a newly allocated temp directory.
# Port is allocated by the OS inside the fixture, not the live Notes server.
tmp="$(mktemp -d)"
server=""
cleanup() { if [ -n "$server" ]; then kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; fi; rm -rf "$tmp"; }
trap cleanup EXIT
NOTES_TEST_FIXTURE="$tmp" python -u - <<'PY' >"$tmp/server.log" 2>&1 &
import os
from pathlib import Path
from werkzeug.serving import make_server
from notes_app import create_app
# Synthetic model response for the isolated operation-plan test only.
import notes_app.ai_operations as operations
operations.ollama_generate = lambda prompt, **kwargs: '{"operations":[{"action":"section_create","name":"AI browser section"}]}' if 'Create synthetic section.' in prompt else '{"operations":[{"action":"create","title":"AI operation browser fixture","content":"Synthetic generated document"}]}'
root=Path(os.environ["NOTES_TEST_FIXTURE"])
app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{root / 'notes.db'}","UPLOAD_FOLDER":str(root / "uploads")})
server=make_server("127.0.0.1",0,app)
(root / "port").write_text(str(server.server_port))
server.serve_forever()
PY
server=$!
for i in $(seq 1 40); do [ -s "$tmp/port" ] && break; sleep 1; done
if [ ! -s "$tmp/port" ]; then cat "$tmp/server.log"; exit 1; fi
export NOTES_TEST_URL="http://127.0.0.1:$(cat "$tmp/port")"
node frontend/tests/browser-smoke.mjs
