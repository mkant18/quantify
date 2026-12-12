"""Local-only, real HTTP entry-point evaluation against an explicitly selected source tree.

Never imports an application's modules before selecting its source root. Logs go to
temporary PostgreSQL tables; all permanent tables are transaction-read-only.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.machinery
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import types
from urllib.parse import urlparse

EVAL_ROOT = Path(__file__).resolve().parent.parent
BASELINE_COMMIT = "f6beb004bfc341d42141e69137edaac0b8828177"
DEFAULT_MODES = ("embedding", "type_only", "keyword")
APPLICATION_PATHS = ("api", "pipeline", "web/src", "pyproject.toml", "uv.lock", "api/requirements.txt",
                     "web/package.json", "web/package-lock.json")
LOCK_FIELDS = ("tag", "source_root", "head", "source_sha256", "configuration", "index", "models",
               "runner_sha256", "evaluator_sha256", "application_modules", "split", "modes",
               "example_ids_sha256", "request_plan_sha256", "example_count")
SECRETS = ("OPENROUTER_API_KEY", "TYPESAFE_API_KEY", "AI_GATEWAY_API_KEY", "VERCEL_API_GATEWAY_KEY", "VERCEL_OIDC_TOKEN",
           "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "VOYAGE_API_KEY", "COHERE_API_KEY", "ISAACUS_API_KEY",
           "EMBED_API_URL", "EMBED_API_TOKEN")
SETTINGS = {"HF_HOME": "M:/Coding_Projects/quantify/data/hf_cache",
            "QUANTIFY_DATA_DIR": "M:/Coding_Projects/quantify/data",
            "LOCAL_EMBED_MODEL": "Qwen/Qwen3-Embedding-0.6B", "PATTERN_VERSION": "1",
            "MATCH_MIN_SIM": "0.6", "SPEND_CAP_USD": "0", "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1", "USE_HUB_KERNELS": "NO", "PYTHON_DOTENV_DISABLED": "1"}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def source_files(root):
    files = []
    for directory, suffixes in (("api", {".py"}), ("pipeline", {".py", ".sql"}),
                                ("web/src", {".ts", ".tsx", ".css"})):
        files += [p for p in (root / directory).rglob("*") if p.is_file() and p.suffix in suffixes
                  and "__pycache__" not in p.parts and "tests" not in p.parts]
    files += [root / p for p in APPLICATION_PATHS if (root / p).is_file()]
    return {p.relative_to(root).as_posix(): file_hash(p) for p in sorted(set(files))}


def evaluator_files(eval_root=EVAL_ROOT):
    """Hash shared evaluator code, cohort inputs, and the complete retained research pack."""
    eval_dir = eval_root / "eval"
    files = [p for p in eval_dir.rglob("*.py") if p.is_file()
             and "__pycache__" not in p.parts]
    for name in ("manifest.json", "cohort.json", "new_queries.json", "full_contracts.json"):
        path = eval_dir / name
        if path.is_file():
            files.append(path)
    research = eval_root / "docs" / "research" / "litigation-2026-12-03"
    if research.is_dir():
        files.extend(p for p in research.rglob("*") if p.is_file())
    return {p.relative_to(eval_root).as_posix(): file_hash(p) for p in sorted(set(files))}


def evaluator_fingerprint(eval_root=EVAL_ROOT):
    files = evaluator_files(eval_root)
    return {"files": files, "sha256": digest(files), "runner_sha256": files.get("eval/api_eval.py")}


def parse_modes(value):
    modes = tuple(part.strip() for part in value.split(","))
    if not modes or any(not mode for mode in modes) or len(set(modes)) != len(modes):
        raise ValueError("Modes must be a nonempty comma-separated list without duplicates")
    if any(mode not in DEFAULT_MODES for mode in modes):
        raise ValueError(f"Modes must be selected from {', '.join(DEFAULT_MODES)}")
    return modes


def endpoints_for(example):
    return ["/lookup"] if example["task"] == "contract_evidence_distinction" else ["/score", "/analyze"]


def final_protocol(provenance, examples, modes=DEFAULT_MODES, tag=None):
    """Build a final-test lock entry from source provenance and the active test IDs, without answer content."""
    mode_tuple = tuple(modes)
    if tag not in ("baseline", "candidate"):
        raise ValueError("Final protocol tag must be baseline or candidate")
    if mode_tuple != DEFAULT_MODES:
        raise ValueError(f"Final protocol requires the fixed mode order: {', '.join(DEFAULT_MODES)}")
    ids = [example["id"] for example in examples]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Final protocol requires a nonempty unique example set")
    plan = [{"id": example["id"], "task": example["task"], "endpoints": endpoints_for(example)}
            for example in examples]
    entry = {field: provenance[field] for field in (
        "source_root", "head", "source_sha256", "configuration", "index", "models",
        "runner_sha256", "evaluator_sha256", "application_modules"
    )}
    entry.update({"tag": tag, "split": "test", "modes": list(mode_tuple),
                  "example_ids_sha256": digest(ids), "request_plan_sha256": digest(plan),
                  "example_count": len(ids)})
    return entry


def protocol_examples(eval_root=EVAL_ROOT):
    """Verify the cohort ledger, then expose only test IDs/tasks before the final lock is accepted."""
    eval_dir = eval_root / "eval"
    manifest = json.loads((eval_dir / "manifest.json").read_text(encoding="utf-8"))
    ledger = json.loads((eval_dir / "cohort.json").read_text(encoding="utf-8"))
    manifest_sha = hashlib.sha256((eval_dir / "manifest.json").read_bytes()).hexdigest()
    if ledger.get("historical_manifest_sha256") != manifest_sha:
        raise RuntimeError("Cohort ledger does not match its historical manifest")
    # Group construction reads review provenance but does not derive expected outputs.
    from eval.prepare_cohort import build_cohort
    if ledger != build_cohort():
        raise RuntimeError("Cohort ledger changed; regenerate and review grouping before evaluation")
    originals = {row["id"]: row for row in manifest["examples"]}
    retained = sorted({entry["canonical_id"] for entry in ledger["entries"]
                       if entry["effective_split"] == "test" and entry["id"] == entry["canonical_id"]})
    rows = [{"id": example_id, "task": originals[example_id]["task"]} for example_id in retained]
    if not rows:
        raise RuntimeError("The protected final cohort is empty")
    return rows


def verify_final_protocol(expected, actual):
    for field in LOCK_FIELDS:
        if expected.get(field) != actual.get(field):
            raise RuntimeError(f"Final test lock mismatch: {field}")


def final_marker_path(tag, eval_root=EVAL_ROOT):
    if tag not in ("baseline", "candidate"):
        raise ValueError("Final protocol tag must be baseline or candidate")
    return eval_root / "eval" / "results" / f"final-{tag}.started"


def validate_source_tag(root, tag):
    """Accept baseline claims only for the immutable base with a clean application tree."""
    if tag not in ("baseline", "candidate"):
        raise ValueError("Tag must be baseline or candidate")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if tag == "baseline":
        if head != BASELINE_COMMIT:
            raise RuntimeError(f"Baseline source must be {BASELINE_COMMIT}; got {head}")
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=all", "--", *APPLICATION_PATHS],
            cwd=root, text=True,
        ).strip()
        if dirty:
            raise RuntimeError("Baseline application tree must be clean")
    return head


def _pin_evaluator_package():
    """Pin namespace-package imports to the shared evaluator tree, not the selected source tree."""
    for name in tuple(sys.modules):
        if name == "eval" or name.startswith("eval."):
            del sys.modules[name]
    package = types.ModuleType("eval")
    package.__path__ = [str(EVAL_ROOT / "eval")]
    package.__package__ = "eval"
    package.__spec__ = importlib.machinery.ModuleSpec("eval", loader=None, is_package=True)
    package.__spec__.submodule_search_locations = package.__path__
    sys.modules["eval"] = package


def imported_module_fingerprints(root, eval_root=EVAL_ROOT):
    """Assert origins and hash the actual local API, pipeline, and evaluator modules in use."""
    result = {}
    for name, module in sorted(sys.modules.items()):
        if not (name == "api" or name.startswith("api.") or name == "pipeline" or name.startswith("pipeline.")
                or name == "eval" or name.startswith("eval.")):
            continue
        path = getattr(module, "__file__", None)
        if not path:
            continue
        resolved = Path(path).resolve()
        expected_root = eval_root / "eval" if name == "eval" or name.startswith("eval.") else root
        if not resolved.is_relative_to(expected_root.resolve()):
            raise RuntimeError(f"Unexpected module origin for {name}: {resolved}")
        if resolved.is_file() and resolved.suffix == ".py":
            result[name] = {"path": str(resolved), "sha256": file_hash(resolved)}
    return result


def configure(root):
    for key in SECRETS:
        os.environ.pop(key, None)
    for key in ("VERCEL", "VERCEL_DEPLOYMENT_ID", "VERCEL_URL"):
        os.environ.pop(key, None)
    os.environ.update(SETTINGS)
    # No .env/provider credentials are copied into either evaluation checkout.
    os.environ["DATABASE_URL"] = "postgresql://quantify:quantify@localhost:5432/quantify"
    for entry in (str(root), str(EVAL_ROOT)):
        while entry in sys.path:
            sys.path.remove(entry)
    sys.path.insert(0, str(EVAL_ROOT))
    sys.path.insert(0, str(root))


def isolated_connection():
    import psycopg
    from pipeline import config
    if urlparse(config.DATABASE_URL).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError("Evaluation requires a loopback database")
    conn = psycopg.connect(config.DATABASE_URL, autocommit=True)
    # No permanent sequence defaults: a local log must not advance a public sequence.
    conn.execute("CREATE TEMP TABLE spend_event AS SELECT * FROM public.spend_event WITH NO DATA")
    conn.execute("ALTER TABLE spend_event ALTER COLUMN at SET DEFAULT now()")
    conn.execute("CREATE TEMP TABLE run_trace (LIKE public.run_trace INCLUDING DEFAULTS)")
    conn.execute("SET default_transaction_read_only = on")
    assert conn.execute("SHOW transaction_read_only").fetchone()[0] == "on"
    return conn


def index_fingerprint(conn):
    tables = ("clause_pattern", "clause_pattern_member", "estimate", "analogous_litigation_evidence",
              "contract_litigation_evidence", "contract_litigation_research")
    result = {}
    from psycopg import sql
    for table in tables:
        if conn.execute("SELECT to_regclass(%s)", ("public." + table,)).fetchone()[0]:
            rows = conn.execute(sql.SQL("SELECT row_to_json(t)::text FROM public.{} t ORDER BY row_to_json(t)::text")
                                .format(sql.Identifier(table))).fetchall()
            result[table] = {"rows": len(rows), "sha256": digest(rows)}
    rows = conn.execute("""SELECT ci.id, ci.text, ci.embedding::text FROM clause_instance ci
        WHERE ci.id IN (SELECT clause_id FROM analogous_litigation_evidence
                        UNION SELECT clause_instance_id FROM clause_pattern_member)
        ORDER BY ci.id""").fetchall()
    result["indexed_reference_clauses"] = {"rows": len(rows), "sha256": digest(rows)}
    return result


def model_fingerprints(source_root=None, data_root=None):
    project = Path(source_root or EVAL_ROOT).resolve()
    data = Path(data_root or SETTINGS["QUANTIFY_DATA_DIR"]).resolve()
    full_encoder = data / "derived" / "models" / "legal-bert-base-cuad"
    onnx_encoder = project / "api" / "models" / "legal-bert-cuad-int8"
    if full_encoder.is_dir():
        encoder_backend, encoder_root, encoder_anchor = "full_precision", full_encoder, data
    elif (onnx_encoder / "model.onnx").is_file():
        encoder_backend, encoder_root, encoder_anchor = "onnx", onnx_encoder, project
    else:
        encoder_backend, encoder_root, encoder_anchor = "missing", None, data
    embedder_root = data / "hf_cache" / "hub" / "models--Qwen--Qwen3-Embedding-0.6B" / "snapshots"
    files = {}
    for label, directory, anchor in (("encoder", encoder_root, encoder_anchor),
                                     ("embedder", embedder_root, data)):
        if not directory or not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                files[f"{label}/{path.relative_to(anchor).as_posix()}"] = file_hash(path)
    refs = data / "hf_cache" / "hub" / "models--Qwen--Qwen3-Embedding-0.6B" / "refs"
    if refs.is_dir():
        for path in sorted(refs.rglob("*")):
            if path.is_file():
                files[f"embedder_refs/{path.relative_to(data).as_posix()}"] = file_hash(path)
    identity = {"encoder_backend": encoder_backend, "embedder_model": SETTINGS["LOCAL_EMBED_MODEL"],
                "files": files}
    return {**identity, "sha256": digest(identity)}


def api_request(client, conn, ex, endpoint):
    metered = ex["task"] != "contract_evidence_distinction"
    before_rows = conn.execute("SELECT run_id FROM run_trace").fetchall() if metered else []
    before_ids = {str(row[0]) for row in before_rows}
    start = time.perf_counter()
    if ex["task"] == "contract_evidence_distinction":
        response = client.get(f"/contracts/{ex['input']['contract_id']}/litigation")
    else:
        response = client.post(endpoint, json={"text": ex["input"]["text"]})
    elapsed = round((time.perf_counter() - start) * 1000, 3)
    try:
        body = response.json()
    except ValueError:
        body = {"detail": response.text}
    after_rows = conn.execute("SELECT run_id, trace FROM run_trace").fetchall() if metered else []
    inserted = [row for row in after_rows if str(row[0]) not in before_ids]
    if not isinstance(body, dict):
        body = {"detail": body}
    spend = body.get("spend") if isinstance(body.get("spend"), dict) else None
    response_trace = body.get("trace") if isinstance(body.get("trace"), dict) else None
    run_id = (spend or {}).get("run_id") or body.get("run_id") or (response_trace or {}).get("run_id")
    row = next((item for item in inserted if str(item[0]) == str(run_id)), None) if run_id else None
    correlation = "matched_run_id" if row else "response_only" if response_trace else (
        "single_new_row" if len(inserted) == 1 else "missing" if not inserted else "ambiguous")
    if not row and not run_id and len(inserted) == 1:
        row = inserted[0]
    trace = response_trace or (row[1] if row and isinstance(row[1], dict) else None)
    trace_run_id = (trace or {}).get("run_id") if isinstance(trace, dict) else None
    if run_id and row and str(row[0]) != str(run_id):
        trace, trace_run_id, correlation = None, None, "run_id_mismatch"
    elif row and trace_run_id and str(row[0]) != str(trace_run_id):
        trace, trace_run_id, correlation = None, None, "run_id_mismatch"
    trace_valid = (isinstance(trace, dict) and isinstance(trace.get("run_id"), str)
                   and isinstance(trace.get("clauses"), list))
    trace_status = "not_applicable" if not metered else "captured" if trace_valid else "missing"

    spend_run_id = (spend or {}).get("run_id") or run_id or (str(row[0]) if row else None)
    spend_rows, ledger_status = [], "not_applicable" if not metered else "missing"
    if metered and spend_run_id:
        ledger = conn.execute(
            "SELECT provider, model, calls, input_tokens, output_tokens, cost_usd, cost_basis "
            "FROM spend_event WHERE run_id = %s::uuid", (spend_run_id,),
        ).fetchall()
        columns = ("provider", "model", "calls", "input_tokens", "output_tokens", "cost_usd", "cost_basis")
        spend_rows = [dict(zip(columns, values)) for values in ledger]
        ledger_status = "captured" if spend_rows else (
            "no_paid_calls" if spend and spend.get("calls") == 0 else "ledger_empty_unconfirmed")
    spend_status = ("not_applicable" if not metered else "captured" if spend is not None else
                    "ledger_fallback" if spend_rows else "missing")
    spend_completeness = ((spend or {}).get("cost_complete") if spend is not None else None)
    completeness_status = ("not_applicable" if not metered else "complete" if spend_completeness is True else
                           "incomplete" if spend_completeness is False else
                           "legacy_unreported" if spend is not None else "missing")
    retrieval_ms = None
    if trace_valid:
        retrieval_ms = sum(s.get("ms", 0) for c in trace.get("clauses", [])
                           for s in c.get("steps", []) if isinstance(s, dict) and s.get("step") == "precedent_retrieval")
    return {"http_status": response.status_code, "request_ms": elapsed, "response": body, "trace": trace,
            "trace_status": trace_status, "trace_correlation": correlation,
            "trace_row_written": None if not metered else bool(row), "trace_run_id": trace_run_id,
            "spend": spend, "spend_run_id": spend_run_id, "spend_status": spend_status,
            "spend_completeness_status": completeness_status,
            "spend_ledger_status": ledger_status, "spend_rows": spend_rows, "retrieval_ms": retrieval_ms}


def normalize_analyze(body, trace):
    """Fail closed on absent/malformed clauses and preserve every precedent occurrence."""
    errors, precedent_errors, flagged_types, precedents, outcomes = [], [], [], [], []
    clauses = body.get("clauses") if isinstance(body, dict) else None
    if not isinstance(clauses, list) or not clauses:
        return {"matched": None, "clause_types": [], "clause_type": None, "abstain_reason": None,
                "precedents": None, "allow_repeated_cases": True,
                "response_shape_errors": ["missing_or_empty_clauses"],
                "precedent_shape_errors": []}
    trace_clauses = trace.get("clauses") if isinstance(trace, dict) and isinstance(trace.get("clauses"), list) else []
    trace_by_position = {entry.get("position"): entry for entry in trace_clauses if isinstance(entry, dict)}
    for index, clause in enumerate(clauses):
        if not isinstance(clause, dict):
            errors.append(f"clause_{index}_not_object")
            continue
        flag = clause.get("flag")
        if not isinstance(flag, dict):
            errors.append(f"clause_{index}_missing_flag_object")
            outcomes.append({"matched": None, "abstain_reason": None})
            continue
        matched = flag.get("matched")
        if type(matched) is not bool or clause.get("matched") is not matched:
            errors.append(f"clause_{index}_matched_shape_or_consistency")
        clause_type = flag.get("clause_type")
        if matched is True:
            if not isinstance(clause_type, str) or not clause_type:
                errors.append(f"clause_{index}_missing_type")
            else:
                flagged_types.append(clause_type)
        position = clause.get("position", index)
        traced = trace_by_position.get(position, {})
        outcome = traced.get("outcome") if isinstance(traced.get("outcome"), dict) else {}
        outcomes.append({"matched": matched, "clause_type": clause_type,
                         "abstain_reason": outcome.get("abstain_reason")})
        if "precedents" not in flag:
            values = []
        else:
            values = flag.get("precedents")
            if not isinstance(values, list):
                precedent_errors.append(f"clause_{index}_precedents_not_list")
                continue
        keys = [value.get("case_key") for value in values if isinstance(value, dict)]
        if len(keys) != len(values):
            precedent_errors.append(f"clause_{index}_precedent_not_object")
        if any(not isinstance(key, str) for key in keys):
            precedent_errors.append(f"clause_{index}_precedent_missing_case_key")
        key_values = [key for key in keys if isinstance(key, str)]
        if len(key_values) != len(set(key_values)):
            precedent_errors.append(f"clause_{index}_duplicate_case")
        precedents.extend(values)
    bad_shape = bool(errors)
    abstain_reason = outcomes[0].get("abstain_reason") if len(outcomes) == 1 and outcomes else None
    return {"matched": None if bad_shape else bool(flagged_types),
            "clause_types": flagged_types, "clause_type": flagged_types[0] if flagged_types else None,
            "abstain_reason": abstain_reason,
            "precedents": None if bad_shape or precedent_errors else precedents,
            "allow_repeated_cases": True, "response_shape_errors": errors,
            "precedent_shape_errors": precedent_errors, "clause_outcomes": outcomes}


def run(args):
    root = Path(args.source_root).resolve()
    modes = parse_modes(args.modes)
    if args.limit is not None and args.limit <= 0:
        raise ValueError("--limit must be a positive integer")
    if args.split == "test" and args.limit is not None:
        raise ValueError("--limit is forbidden for the protected final test")
    if args.split == "test" and modes != DEFAULT_MODES:
        raise ValueError(f"Final test requires the fixed mode order: {', '.join(DEFAULT_MODES)}")
    head = validate_source_tag(root, args.tag)
    configure(root)
    _pin_evaluator_package()
    from fastapi.testclient import TestClient
    from api import main
    from api.repo import PgRepo
    from eval.prepare_cohort import load_examples
    from eval.scoring import score_example
    assert Path(main.__file__).resolve().is_relative_to(root), main.__file__
    src = source_files(root)
    conn = isolated_connection()
    index = index_fingerprint(conn)
    evaluation = evaluator_fingerprint()
    provenance = {"source_root": str(root), "head": head,
                  "source_files": src, "source_sha256": digest(src), "configuration": SETTINGS,
                  "index": index, "models": model_fingerprints(root), "runner_sha256": evaluation["runner_sha256"],
                  "evaluator_files": evaluation["files"], "evaluator_sha256": evaluation["sha256"],
                  "permanent_data_read_only": True, "logging": "connection-local temporary tables",
                  "provider_credentials": "removed", "api_module": str(Path(main.__file__).resolve())}
    provenance["application_modules"] = imported_module_fingerprints(root)
    if args.split == "test":
        if not args.lock:
            raise RuntimeError("Final test requires a reviewed --lock")
        protocol_rows = protocol_examples()
        actual_protocol = final_protocol(provenance, protocol_rows, modes, args.tag)
        lock = json.loads(Path(args.lock).read_text(encoding="utf-8"))
        verify_final_protocol(lock.get(args.tag, {}), actual_protocol)
        marker = final_marker_path(args.tag)
        marker.parent.mkdir(parents=True, exist_ok=True)
        with marker.open("x", encoding="utf-8") as f:
            json.dump({"tag": args.tag, "lock_sha256": digest(lock),
                       "protocol_sha256": digest(actual_protocol)}, f, sort_keys=True)
        # Derive expected labels and expose the test inputs only after the protocol lock is accepted.
        examples = load_examples(args.split)
        if [(e["id"], e["task"]) for e in examples] != [(e["id"], e["task"]) for e in protocol_rows]:
            raise RuntimeError("Loaded final examples differ from the locked test IDs/tasks")
    else:
        examples = load_examples(args.split)
        if args.limit is not None:
            examples = examples[:args.limit]
    results = []
    shared_embedder = shared_encoder = None
    for mode in modes:
        r = PgRepo(conn, embedder=False if mode != "embedding" else shared_embedder)
        if mode == "keyword":
            r._encoder = False
        elif shared_encoder is not None:
            r._encoder = shared_encoder
        main._repo = r
        with TestClient(main.app, raise_server_exceptions=False) as client:
            for ex in examples:
                endpoints = endpoints_for(ex)
                for endpoint in endpoints:
                    result = api_request(client, conn, ex, endpoint)
                    body = result["response"]
                    if endpoint == "/analyze":
                        output = normalize_analyze(body, result["trace"])
                    else:
                        output = dict(body) if isinstance(body, dict) else body
                        if endpoint == "/score" and isinstance(output, dict):
                            clauses = result["trace"].get("clauses", []) if isinstance(result["trace"], dict) else []
                            first = next((item for item in clauses if isinstance(item, dict) and item.get("position") == 0), {})
                            outcome = first.get("outcome") if isinstance(first.get("outcome"), dict) else {}
                            output["abstain_reason"] = outcome.get("abstain_reason")
                    scored = score_example(ex, output, allow_repeated_cases=endpoint == "/analyze")
                    if result["http_status"] != 200:
                        scored["passed"] = False
                        scored["critical_errors"].append("http_failure")
                    results.append({"id": ex["id"], "group_id": ex["group_id"], "task": ex["task"],
                                    "lane": ex.get("evaluation_lane"), "mode": mode, "endpoint": endpoint,
                                    "first_request_in_mode": not any(x["mode"] == mode for x in results),
                                    "expected": ex["expected"], "score": scored, **result})
        if mode == "embedding" and not r._embedder:
            raise RuntimeError("Embedding mode did not load the required local model")
        if mode != "keyword" and not r._encoder:
            raise RuntimeError("Required local classifier did not load")
        shared_embedder = r._embedder if mode == "embedding" else shared_embedder
        shared_encoder = r._encoder if mode != "keyword" else shared_encoder
        print(f"{args.tag} {args.split} {mode}: {len(results)} requests", flush=True)
    provenance["permanent_index_unchanged"] = index_fingerprint(conn) == index
    provenance["temporary_trace_rows"] = conn.execute("SELECT count(*) FROM run_trace").fetchone()[0]
    provenance["loaded_modules"] = imported_module_fingerprints(root)
    conn.close()
    out = {"tag": args.tag, "split": args.split, "provenance": provenance, "requests": results}
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(f"Saved {path}; permanent index unchanged={provenance['permanent_index_unchanged']}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source-root", required=True)
    p.add_argument("--split", choices=["dev", "val", "test"], required=True)
    p.add_argument("--tag", choices=["baseline", "candidate"], required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--modes", default=",".join(DEFAULT_MODES))
    p.add_argument("--limit", type=int)
    p.add_argument("--lock")
    run(p.parse_args())
