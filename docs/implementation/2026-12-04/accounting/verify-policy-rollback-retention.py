"""Verify actual PgRepo policy construction retains an additive spend ledger."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import uuid

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
OUTPUT = ROOT / "docs/implementation/2026-12-04/accounting/policy-rollback-retention.json"
CONTAINER = "quantify-accounting-20261204-sol"
PORT = 55634
MIGRATIONS = ROOT / "pipeline/db/migrations"
MIGRATION_FILES = ("0008_spend_event.sql", "0009_run_trace.sql", "0011_spend_attempt.sql")
SECRET_KEYS = (
    "OPENROUTER_API_KEY", "TYPESAFE_API_KEY", "AI_GATEWAY_API_KEY", "VERCEL_OIDC_TOKEN",
    "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "VOYAGE_API_KEY", "COHERE_API_KEY", "ISAACUS_API_KEY",
    "EMBED_API_URL", "EMBED_API_TOKEN",
)


def checked_dsn() -> str:
    inspected = json.loads(subprocess.check_output(
        ["docker", "inspect", CONTAINER], text=True, stderr=subprocess.DEVNULL
    ))[0]
    if inspected["State"]["Status"] != "running":
        raise RuntimeError("owned scratch PostgreSQL container is not running")
    bindings = inspected["NetworkSettings"]["Ports"]["5432/tcp"]
    binding = next((row for row in bindings or [] if row["HostPort"] == str(PORT)
                    and row["HostIp"] in ("127.0.0.1", "::1", "0.0.0.0", "")), None)
    if binding is None:
        raise RuntimeError("owned scratch PostgreSQL loopback port is not mapped as expected")
    env = dict(item.split("=", 1) for item in inspected["Config"]["Env"] if "=" in item)
    return make_conninfo(host="127.0.0.1", port=PORT, dbname=env["POSTGRES_DB"],
                         user=env["POSTGRES_USER"], password=env["POSTGRES_PASSWORD"], connect_timeout=3)


def schema_snapshot(conn) -> dict:
    objects = conn.execute("""
        SELECT c.relname, c.relkind, c.relrowsecurity, c.relforcerowsecurity,
               pg_get_viewdef(c.oid, true) AS definition
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname=current_schema() AND c.relname IN
          ('spend_event','run_trace','spend_attempt','spend_attempt_status','spend_attempt_activity',
           'spend_usage','spend_run','spend_daily')
        ORDER BY c.relname
    """).fetchall()
    columns = conn.execute("""
        SELECT table_name, ordinal_position, column_name, data_type, is_nullable, column_default
        FROM information_schema.columns WHERE table_schema=current_schema()
          AND table_name IN ('spend_event','run_trace','spend_attempt','spend_attempt_status',
                             'spend_attempt_activity','spend_usage','spend_run','spend_daily')
        ORDER BY table_name, ordinal_position
    """).fetchall()
    indexes = conn.execute("""
        SELECT tablename, indexname, indexdef FROM pg_indexes
        WHERE schemaname=current_schema() AND tablename IN ('spend_event','run_trace','spend_attempt')
        ORDER BY tablename,indexname
    """).fetchall()
    constraints = conn.execute("""
        SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid)
        FROM pg_constraint WHERE connamespace=current_schema()::regnamespace ORDER BY 1,2
    """).fetchall()
    return {"objects": objects, "columns": columns, "indexes": indexes, "constraints": constraints}


def data_snapshot(conn) -> dict:
    attempts = conn.execute("""
        SELECT run_id,attempt_id,route,stage,provider,model,deployment,state,reason,input_tokens,
               output_tokens,cost_usd,cost_basis,has_receipt FROM spend_attempt ORDER BY run_id,attempt_id
    """).fetchall()
    legacy = conn.execute("""
        SELECT id,run_id,route,provider,model,calls,input_tokens,output_tokens,cost_usd,cost_basis,deployment
        FROM spend_event ORDER BY id
    """).fetchall()
    run_totals = conn.execute("""
        SELECT run_id,calls,input_tokens,output_tokens,cost_usd,cost_basis FROM spend_run ORDER BY run_id
    """).fetchall()
    daily_totals = conn.execute("""
        SELECT day,provider,model,runs,calls,input_tokens,output_tokens,cost_usd,cost_basis
        FROM spend_daily ORDER BY day,provider,model
    """).fetchall()
    activity = conn.execute("""
        SELECT run_id,stage,attempts,pending_attempts,unknown_attempts,not_sent
        FROM spend_attempt_activity ORDER BY run_id,stage
    """).fetchall()
    return {"attempts": attempts, "legacy_receipts": legacy, "spend_run": run_totals,
            "spend_daily": daily_totals, "spend_attempt_activity": activity}


def child_probe(policy: str, schema: str, dsn: str) -> dict:
    code = r'''
import json, os, socket, sys
import psycopg
from api.repo import PgRepo
from pipeline import spend
dsn, schema, policy, port = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
allowed = {"127.0.0.1", "::1", "localhost"}
original_connect = socket.socket.connect
original_getaddrinfo = socket.getaddrinfo
def guarded_connect(sock, address):
    if not (isinstance(address, tuple) and address[0] in allowed and int(address[1]) == port):
        raise RuntimeError("loopback network guard blocked non-scratch connection")
    return original_connect(sock, address)
def guarded_getaddrinfo(host, *args, **kwargs):
    if host not in allowed:
        raise RuntimeError("loopback network guard blocked external name resolution")
    return original_getaddrinfo(host, *args, **kwargs)
socket.socket.connect = guarded_connect
socket.getaddrinfo = guarded_getaddrinfo
os.environ["QUANTIFY_RETRIEVAL_POLICY"] = policy
os.environ["SPEND_CAP_USD"] = "0"
with psycopg.connect(dsn, options="-csearch_path=" + schema, autocommit=True, connect_timeout=3) as conn:
    ledger = spend.Ledger(lambda: psycopg.connect(dsn, options="-csearch_path=" + schema,
                                                  autocommit=True, connect_timeout=3))
    repo = PgRepo(conn, embedder=False, spend_ledger=ledger)
    print(json.dumps({"policy": repo._reference_policy, "repo_class": type(repo).__name__,
                      "connection_autocommit": conn.autocommit, "retrieval_calls": 0,
                      "model_calls": 0, "http_calls": 0, "real_provider_sends": 0,
                      "feature_policy_constructor_completed": True}))
'''
    child_env = os.environ.copy()
    for key in SECRET_KEYS:
        child_env.pop(key, None)
    child_env.update({"PYTHON_DOTENV_DISABLED": "1", "SPEND_CAP_USD": "0",
                      "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "USE_HUB_KERNELS": "NO"})
    child_env.pop("HTTP_PROXY", None)
    child_env.pop("HTTPS_PROXY", None)
    child_env.pop("ALL_PROXY", None)
    completed = subprocess.run([sys.executable, "-c", code, dsn, schema, policy, str(PORT)], cwd=ROOT,
                               env=child_env, text=True, capture_output=True, timeout=45)
    if completed.returncode != 0:
        raise RuntimeError(f"fresh {policy} probe failed (exit {completed.returncode}); see captured stderr")
    return json.loads(completed.stdout.strip().splitlines()[-1])


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    dsn = checked_dsn()
    schema = "policy_retention_" + uuid.uuid4().hex
    source_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    source_digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with psycopg.connect(dsn, autocommit=True, connect_timeout=3) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        with psycopg.connect(dsn, options=f"-csearch_path={schema}", autocommit=True, connect_timeout=3) as conn:
            with conn.transaction():
                for filename in MIGRATION_FILES:
                    conn.execute((MIGRATIONS / filename).read_text(encoding="utf-8"))

            from pipeline import spend
            ledger = spend.Ledger(lambda: psycopg.connect(
                dsn, options=f"-csearch_path={schema}", autocommit=True, connect_timeout=3
            ))
            physical = spend.Attempt(str(uuid.uuid4()), str(uuid.uuid4()), "/score", "classification",
                                     "typesafe", "jev-1.14.0")
            assert ledger.reserve(physical) is True
            receipt = spend.Receipt("accounted", "usage", 23000, 0, __import__("decimal").Decimal("0.000966"),
                                    "list_price", True)
            assert ledger.settle(physical, receipt) == receipt
            legacy_run = str(uuid.uuid4())
            conn.execute("""
                INSERT INTO spend_event (run_id,route,provider,model,calls,input_tokens,output_tokens,cost_usd,cost_basis)
                VALUES (%s,'/score','typesafe','jev-1.14.0',1,7,2,0.000294,'list_price')
            """, (legacy_run,))
            before = {"schema": schema_snapshot(conn), "data": data_snapshot(conn)}
        initial = before

        probes = []
        comparisons = []
        for policy in ("qwen_joint", "frozen"):
            probes.append(child_probe(policy, schema, dsn))
            with psycopg.connect(dsn, options=f"-csearch_path={schema}", autocommit=True, connect_timeout=3) as conn:
                after = {"schema": schema_snapshot(conn), "data": data_snapshot(conn)}
            comparisons.append({"after_policy": policy, "schema_unchanged": after["schema"] == before["schema"],
                                "receipt_rows_and_view_totals_unchanged": after["data"] == before["data"]})
            before = after
        report = {
            "result": "PASS" if all(x["schema_unchanged"] and x["receipt_rows_and_view_totals_unchanged"]
                                    for x in comparisons) else "FAIL",
            "scope": "database retention across actual PgRepo policy construction only",
            "source_commit": source_commit,
            "helper_sha256": source_digest,
            "scratch_container": CONTAINER,
            "scratch_postgres_major": 16,
            "scratch_loopback_port": PORT,
            "schema": schema,
            "schema_and_receipts_retained_for_parent_review": True,
            "migrations_applied": MIGRATION_FILES,
            "simulated_cost_usd": str(receipt.cost_usd),
            "cost_is_simulated": True,
            "real_provider_sends": 0,
            "transport_cap_usd": 0,
            "dotenv_disabled": True,
            "api_eval_secrets_removed": list(SECRET_KEYS),
            "policy_probes": probes,
            "retention_comparisons": comparisons,
            "initial_snapshot": initial,
            "full_view_query_after_final_policy": before["data"],
        }
    OUTPUT.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps({"result": report["result"], "schema": schema, "output": str(OUTPUT),
                      "real_provider_sends": 0, "cost_is_simulated": True}, indent=2))


if __name__ == "__main__":
    main()
