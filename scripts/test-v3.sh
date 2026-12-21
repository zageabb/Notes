#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m compileall -q app.py notes_app tests
python -m pytest -q
cd frontend
npm ci --offline --no-audit --no-fund
npm test
npm run build
