#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${PLAYWRIGHT_CHROMIUM_EXECUTABLE:?Set to installed Chromium/Chrome executable}"
test -f static/v3/manifest.json || { echo "Build frontend first (npm run build in frontend)."; exit 1; }
tmp="$(mktemp -d)"
server=""
cleanup() {
    if [ -n "$server" ]; then kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
mkdir -m 700 "$tmp/fixture"
NOTES_COMPARISON_FIXTURE="$tmp/fixture" PYTHONPATH="$PWD" python -u scripts/comparison_fixture.py >"$tmp/server.log" 2>&1 &
server=$!
for i in $(seq 1 40); do
    [ -s "$tmp/fixture/port" ] && break
    kill -0 "$server" 2>/dev/null || break
    sleep 1
done
if [ ! -s "$tmp/fixture/port" ]; then cat "$tmp/server.log"; exit 1; fi
export NOTES_COMPARE_TEST_URL="http://127.0.0.1:$(cat "$tmp/fixture/port")/apps/notes/"
node frontend/tests/comparison-integration.mjs
