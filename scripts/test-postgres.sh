#!/usr/bin/env bash
# Postgres integration tier: runs every `postgres` / `accounting` test against an isolated, disposable
# pgvector database. It never touches the dev database (`quantify` on :5432); everything lives in
# `quantify_test` on a dedicated container (`quantify-pg-test`, 127.0.0.1:5433 by default).
#
# Usage: scripts/test-postgres.sh [extra pytest args...]
# Env:   QUANTIFY_TEST_PG_PORT   host port (default 5433). If something already serves pgvector there it is
#                                reused as-is; otherwise the container is started on it.
#        QUANTIFY_TEST_PG_STOP=1 remove the container when the run ends (default: leave it running for fast reruns)
#        QUANTIFY_TEST_PG_IMAGE  image (default pgvector/pgvector:pg16, same as infra/docker-compose.yml)
#        PYTHON                  interpreter (default .venv/bin/python or .venv/Scripts/python.exe)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON:-}"
if [[ -z "$PYTHON_BIN" ]]; then
  if [[ -x .venv/bin/python ]]; then
    PYTHON_BIN=".venv/bin/python"
  elif [[ -f .venv/Scripts/python.exe ]]; then
    PYTHON_BIN=".venv/Scripts/python.exe"
  else
    echo "error: no Python found. Create .venv (uv sync) or set PYTHON=/path/to/python." >&2
    exit 2
  fi
fi

CONTAINER="quantify-pg-test"
IMAGE="${QUANTIFY_TEST_PG_IMAGE:-pgvector/pgvector:pg16}"
PG_PORT="${QUANTIFY_TEST_PG_PORT:-5433}"
PG_USER="quantify" PG_PASS="quantify" TEST_DB="quantify_test"
HOST="127.0.0.1"  # test_spend.py insists the accounting DSN host is literally 127.0.0.1 or ::1
ADMIN_DSN="postgresql://${PG_USER}:${PG_PASS}@${HOST}:${PG_PORT}/postgres"
TEST_DSN="postgresql://${PG_USER}:${PG_PASS}@${HOST}:${PG_PORT}/${TEST_DB}"

[[ "$PG_PORT" =~ ^[0-9]+$ ]] || { echo "error: QUANTIFY_TEST_PG_PORT must be a number, got '$PG_PORT'" >&2; exit 2; }

# Runs a snippet of Python against a DSN; exit 0 on success. Uses psycopg so no psql/pg_isready is required.
pg_py() { "$PYTHON_BIN" -I -c "$1" "${@:2}"; }

pg_ready() {
  pg_py 'import sys, psycopg; psycopg.connect(sys.argv[1], connect_timeout=2).close()' "$ADMIN_DSN" >/dev/null 2>&1
}

started_here=0
cleanup() {
  if [[ "${QUANTIFY_TEST_PG_STOP:-}" == "1" && $started_here -eq 1 ]]; then
    docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

if pg_ready; then
  echo "using existing Postgres on ${HOST}:${PG_PORT} (database ${TEST_DB} only; no other database is touched)"
else
  command -v docker >/dev/null 2>&1 || { echo "error: nothing serves Postgres on ${HOST}:${PG_PORT} and docker is not installed. Install Docker or point QUANTIFY_TEST_PG_PORT at a pgvector server." >&2; exit 1; }
  docker info >/dev/null 2>&1 || { echo "error: docker daemon is not reachable (start Docker Desktop / dockerd)." >&2; exit 1; }
  if docker ps -a --format '{{.Names}}' | grep -qx "$CONTAINER"; then
    # HostConfig (not `docker port`) so a stopped container reports its configured binding too.
    published="$(docker inspect -f '{{with index .HostConfig.PortBindings "5432/tcp"}}{{(index . 0).HostIp}}:{{(index . 0).HostPort}}{{end}}' "$CONTAINER" 2>/dev/null || true)"
    if [[ "$published" != "${HOST}:${PG_PORT}" ]]; then
      echo "error: container $CONTAINER exists but publishes '${published:-nothing}', not ${HOST}:${PG_PORT}. Remove it (docker rm -f $CONTAINER) or set QUANTIFY_TEST_PG_PORT." >&2
      exit 1
    fi
    echo "starting existing container $CONTAINER"
    docker start "$CONTAINER" >/dev/null
  else
    echo "creating container $CONTAINER ($IMAGE on ${HOST}:${PG_PORT})"
    # tmpfs data dir: disposable, fast, and nothing persists between container lifetimes.
    docker run -d --name "$CONTAINER" \
      -e POSTGRES_USER="$PG_USER" -e POSTGRES_PASSWORD="$PG_PASS" -e POSTGRES_DB="$TEST_DB" \
      -p "${HOST}:${PG_PORT}:5432" --tmpfs /var/lib/postgresql/data \
      "$IMAGE" -c fsync=off -c synchronous_commit=off -c full_page_writes=off >/dev/null
    started_here=1
  fi
  echo -n "waiting for Postgres"
  for _ in $(seq 1 60); do
    if pg_ready; then ready=1; break; fi
    echo -n "."; sleep 1
  done
  echo
  [[ "${ready:-0}" == "1" ]] || { echo "error: Postgres did not become ready within 60s (docker logs $CONTAINER)" >&2; exit 1; }
fi

# Ensure the isolated test database exists and has pgvector installed in `public`. The `db` fixture does
# CREATE EXTENSION inside a rolled-back scratch schema; with the extension already in public, `vector`
# resolves through search_path and nothing leaks.
pg_py '
import sys, psycopg
from psycopg import sql
admin, test, name = sys.argv[1:4]
with psycopg.connect(admin, autocommit=True, connect_timeout=5) as c:
    if not c.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
        c.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
with psycopg.connect(test, autocommit=True, connect_timeout=5) as c:
    c.execute("CREATE EXTENSION IF NOT EXISTS vector")
    got = c.execute("SELECT extversion FROM pg_extension WHERE extname = %s", ("vector",)).fetchone()
    print(f"database {name} ready, pgvector {got[0]}")
' "$ADMIN_DSN" "$TEST_DSN" "$TEST_DB"

# Both DSNs point at the isolated test DB, never the dev `quantify` DB. Tests create and drop their own
# scratch schemas (scratch, scratch_spend_*, trace_threads_*), so public needs no migrations.
export DATABASE_URL="$TEST_DSN"
export QUANTIFY_TEST_ACCOUNTING_DSN="$TEST_DSN"

out="$(mktemp)"
trap 'rm -f "$out"; cleanup' EXIT
status=0
"$PYTHON_BIN" -m pytest -q -m "(postgres or accounting) and not legacy_local and not live" "$@" 2>&1 | tee "$out" || status=${PIPESTATUS[0]}
if [[ $status -ne 0 ]]; then
  echo "error: postgres tier failed (pytest exit $status)" >&2
  exit "$status"
fi
# A skip hides a DB test that did not run; this tier exists to make that impossible.
if grep -Eq '[0-9]+ skipped' "$out"; then
  echo "error: postgres tier must not skip tests:" >&2
  grep -E '[0-9]+ skipped' "$out" >&2
  exit 1
fi
if ! grep -Eq '[0-9]+ passed' "$out"; then
  echo "error: postgres tier ran no passing tests" >&2
  exit 1
fi
echo "postgres tier passed against ${HOST}:${PG_PORT}/${TEST_DB}"
