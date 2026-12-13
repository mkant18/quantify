#!/usr/bin/env bash
# Postgres integration tier: runs every `postgres` / `accounting` test against an isolated, disposable
# pgvector database. It never touches the dev database (`quantify` on :5432); everything lives in
# `quantify_test` on a dedicated container (`quantify-pg-test`, 127.0.0.1:5433 by default). The export
# fixture (pipeline/tests/test_export_supabase.py) also needs two scratch databases on the same server,
# `quantify_export_src_scratch` and `quantify_export_dst_scratch`, reached as host `localhost`; they are
# created idempotently here and never point at `quantify_test` (the fixture drops schema public).
#
# Usage: scripts/test-postgres.sh [--gate-only] [extra pytest args...]
#        --gate-only          skip pytest; only seed the dev corpus and run Gate Rules 11 & 13
# Env:   QUANTIFY_TEST_PG_PORT   host port (default 5433). If something already serves pgvector there it is
#                                reused as-is; otherwise the container is started on it.
#        QUANTIFY_TEST_PG_STOP=1 remove the container when the run ends (default: leave it running for fast reruns)
#        QUANTIFY_TEST_PG_IMAGE  image (default pgvector/pgvector:pg16, same as infra/docker-compose.yml)
#        QUANTIFY_TEST_PG_GATE=0 skip the Gate Rules 11 & 13 provenance stage (it runs by default)
#        PYTHON                  interpreter (default .venv/bin/python or .venv/Scripts/python.exe)
#
# Gate Rules 11 & 13 (`pipeline/link/self_test.py --require-backend postgres` and `pipeline/link/analogy_probe.py`)
# run last, against `public` in the same disposable database, seeded by `scripts/seed-dev-corpus.py --reset`.
# Both must go through pgvector: the probe reports `null_similarity` when the keyword matcher answered instead, and
# the stage below fails on any non-zero value. The seeder's deterministic embedder (`--serve-embed`) is served on
# loopback only, so the query vector and the stored vectors live in one space with no provider, key or egress.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

gate_only=0
if [[ "${1:-}" == "--gate-only" ]]; then
  gate_only=1
  shift
fi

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
# The export fixture requires host exactly 'localhost' and a db name containing 'scratch' (see _assert_scratch_loopback).
EXPORT_SRC_DB="quantify_export_src_scratch" EXPORT_DST_DB="quantify_export_dst_scratch"
EXPORT_SRC_DSN="postgresql://${PG_USER}:${PG_PASS}@localhost:${PG_PORT}/${EXPORT_SRC_DB}"
EXPORT_DST_DSN="postgresql://${PG_USER}:${PG_PASS}@localhost:${PG_PORT}/${EXPORT_DST_DB}"

[[ "$PG_PORT" =~ ^[0-9]+$ ]] || { echo "error: QUANTIFY_TEST_PG_PORT must be a number, got '$PG_PORT'" >&2; exit 2; }

# Runs a snippet of Python against a DSN; exit 0 on success. Uses psycopg so no psql/pg_isready is required.
pg_py() { "$PYTHON_BIN" -I -c "$1" "${@:2}"; }

pg_ready() {
  pg_py 'import sys, psycopg; psycopg.connect(sys.argv[1], connect_timeout=2).close()' "$ADMIN_DSN" >/dev/null 2>&1
}

started_here=0
EMBED_PID=""
GATE_DIR=""
cleanup() {
  if [[ -n "$EMBED_PID" ]]; then
    kill "$EMBED_PID" 2>/dev/null || true
    wait "$EMBED_PID" 2>/dev/null || true
  fi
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

# Two scratch databases for the export fixture (same server, created idempotently, no extension: the fixture
# drops schema public, which would take a pgvector extension with it).
pg_py '
import sys, psycopg
from psycopg import sql
admin, names = sys.argv[1], sys.argv[2:]
with psycopg.connect(admin, autocommit=True, connect_timeout=5) as c:
    for name in names:
        if not c.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            c.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        print(f"scratch database {name} ready")
' "$ADMIN_DSN" "$EXPORT_SRC_DB" "$EXPORT_DST_DB"

# Both DSNs point at the isolated test DB, never the dev `quantify` DB. Tests create and drop their own
# scratch schemas (scratch, scratch_spend_*, trace_threads_*), so the pytest tier needs no migrations in public;
# the Gate Rules 11 & 13 stage below seeds public with scripts/seed-dev-corpus.py (which applies the migrations).
export DATABASE_URL="$TEST_DSN"
export QUANTIFY_TEST_ACCOUNTING_DSN="$TEST_DSN"
export QUANTIFY_TEST_EXPORT_SRC_DSN="$EXPORT_SRC_DSN"
export QUANTIFY_TEST_EXPORT_DST_DSN="$EXPORT_DST_DSN"

out="$(mktemp)"
trap 'rm -f "$out"; if [[ -n "$GATE_DIR" ]]; then rm -rf "$GATE_DIR"; fi; cleanup' EXIT
if [[ $gate_only -eq 0 ]]; then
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
else
  echo "gate-only run: pytest tier skipped"
fi

# --- Gate Rules 11 & 13: provenance graph against real pgvector ------------------------------------
if [[ "${QUANTIFY_TEST_PG_GATE:-1}" != "0" ]]; then
  GATE_DIR="$(mktemp -d)"
  echo "Gate Rules 11 & 13: seeding the dev corpus into ${TEST_DB}/public"
  "$PYTHON_BIN" scripts/seed-dev-corpus.py --database-url "$TEST_DSN" --reset | tee "$GATE_DIR/seed.json"

  # The fixture embedder answers POST /embeddings on loopback so the query vector matches the stored vectors.
  # Nothing leaves the machine and no key is read: this is the offline Gate Rule 11/13 fixture, not a provider.
  "$PYTHON_BIN" scripts/seed-dev-corpus.py --serve-embed --port 0 --port-file "$GATE_DIR/port" &
  EMBED_PID=$!
  for _ in $(seq 1 100); do [[ -s "$GATE_DIR/port" ]] && break; sleep 0.1; done
  [[ -s "$GATE_DIR/port" ]] || { echo "error: the deterministic embed service did not start" >&2; exit 1; }
  export EMBED_API_URL="http://127.0.0.1:$(cat "$GATE_DIR/port")"
  # The fixture embedder has its own cosine scale (not the hosted model's); pin the cut at the documented floor
  # (pipeline/link/thresholds.json floor_sim) so the wording families are compared, never the keyword fallback.
  export MATCH_MIN_SIM="${MATCH_MIN_SIM:-0.4}"

  "$PYTHON_BIN" -m pipeline.link.self_test --require-backend postgres > "$GATE_DIR/self_test.json"
  "$PYTHON_BIN" -m pipeline.link.analogy_probe > "$GATE_DIR/analogy_probe.json"
  kill "$EMBED_PID" 2>/dev/null || true; wait "$EMBED_PID" 2>/dev/null || true; EMBED_PID=""

  "$PYTHON_BIN" - "$GATE_DIR" <<'PY'
import json, sys
from pathlib import Path

dir = Path(sys.argv[1])
self_test = json.loads((dir / "self_test.json").read_text(encoding="utf-8"))
probe = json.loads((dir / "analogy_probe.json").read_text(encoding="utf-8"))
failures = []

# Rule 11: the deep self-test must run on Postgres, on pgvector matches, with an intact graph.
if self_test.get("repo") != "postgres":
    failures.append(f"self_test ran on {self_test.get('repo')!r}, not postgres")
if self_test.get("actual_backend") != "postgres":
    failures.append(f"self_test actual_backend is {self_test.get('actual_backend')!r}")
if self_test.get("synthetic_fallback"):
    failures.append("self_test used the synthetic fallback instead of seeded estimates")
if self_test.get("graph_dangling_edges") != 0:
    failures.append(f"graph_dangling_edges == {self_test.get('graph_dangling_edges')} (must be 0)")
if self_test.get("pg_top1_correct") != self_test.get("positive_total"):
    failures.append(f"pg_top1_correct == {self_test.get('pg_top1_correct')}/{self_test.get('positive_total')}")
if self_test.get("abstain_correct") != self_test.get("abstain_total"):
    failures.append(f"abstain_correct == {self_test.get('abstain_correct')}/{self_test.get('abstain_total')}")
no_similarity = [row for row in self_test.get("details", []) if row.get("similarity") is None]
if no_similarity:
    failures.append(f"{len(no_similarity)} self_test matches reported no similarity (abstained or keyword fallback)")

# Rule 13: the analogy probe must answer from the seeded wording families, never from keywords.
if probe.get("repo") != "postgres":
    failures.append(f"analogy_probe ran on {probe.get('repo')!r}, not postgres")
if probe.get("null_similarity") != 0:
    failures.append(f"null_similarity == {probe.get('null_similarity')} (must be 0)")
if probe.get("links_matched") != probe.get("links_total"):
    failures.append(f"links_matched == {probe.get('links_matched')}/{probe.get('links_total')}")
if probe.get("links_in_handled_types") != probe.get("links_total"):
    failures.append(f"links_in_handled_types == {probe.get('links_in_handled_types')}/{probe.get('links_total')}")
if probe.get("rejected_total") != 6:
    failures.append(f"rejected_total == {probe.get('rejected_total')}, the research package has 6 rejected clause ids")
if probe.get("rejected_matched", 0) + probe.get("rejected_abstained", 0) != probe.get("rejected_text_found"):
    failures.append("every rejected clause with retained text must be either matched or abstained")

print(json.dumps({
    "self_test": {k: self_test.get(k) for k in ("repo", "synthetic_fallback", "pg_top1_correct", "positive_total",
                                                "abstain_correct", "abstain_total", "graph_dangling_edges")},
    "analogy_probe": {k: probe.get(k) for k in ("repo", "links_total", "links_matched", "links_type_agree",
                                                "rejected_total", "rejected_text_found", "null_similarity")},
    "failures": failures,
}, indent=2))
if failures:
    print("error: Gate Rules 11 & 13 failed", file=sys.stderr)
    raise SystemExit(1)
print("Gate Rules 11 & 13 passed (null_similarity == 0, graph_dangling_edges == 0)")
PY
fi
