#!/usr/bin/env bash
# Run a disposable PostgreSQL server on a private Unix socket; no external DB.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(id -u)" == 0 ]]; then
  echo "Run as an unprivileged CI worker, not root." >&2
  exit 1
fi
if command -v pg_config >/dev/null 2>&1; then
  export PATH="$(pg_config --bindir):$PATH"
fi
for cmd in initdb pg_ctl createdb; do
  command -v "$cmd" >/dev/null || { echo "Missing PostgreSQL executable: $cmd" >&2; exit 1; }
done
python -c 'import psycopg'
work="$(mktemp -d /tmp/notes-pg.XXXXXX)"
chmod 700 "$work"
cleanup() {
  if [[ -d "$work/data" ]]; then
    pg_ctl -D "$work/data" -m immediate stop >/dev/null 2>&1 || true
  fi
  rm -rf -- "$work"
}
trap cleanup EXIT
mkdir "$work/socket"
chmod 700 "$work/socket"
initdb -D "$work/data" -U notes_ci --auth-local=trust --auth-host=reject --no-locale --encoding=UTF8 >/dev/null
# Unix socket exclusively, with private filesystem permissions. No TCP server.
pg_ctl -D "$work/data" -l "$work/postgres.log" -o "-h '' -k $work/socket -c unix_socket_permissions=0700" -w start >/dev/null
createdb -h "$work/socket" -U notes_ci notes_test
export NOTES_TEST_POSTGRES_URI="postgresql+psycopg://notes_ci@/notes_test?host=$work/socket"
python -m pytest -q tests/test_postgresql_live.py
