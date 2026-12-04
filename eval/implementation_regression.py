"""Execute a sealed preparation or matched exposed comparison once, using isolated processes."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from eval import api_eval as ae
from eval import preflight as pf


def restrict_process(root, policy, index, environment):
    ae.configure(root)
    for key in ("QUANTIFY_REFERENCE_INDEX", "QUANTIFY_REFERENCE_INDEX_SHA256", *pf.QWEN_ENV_KEYS,
                *pf.GROUNDED_ENV_KEYS, *pf.SPAN_RELATION_ENV_KEYS):
        os.environ.pop(key, None)
    os.environ.update(environment)
    os.environ["QUANTIFY_RETRIEVAL_POLICY"] = policy
    if index:
        os.environ["QUANTIFY_REFERENCE_INDEX"] = index["path"]
        os.environ["QUANTIFY_REFERENCE_INDEX_SHA256"] = index["sha256"]
    ae._pin_evaluator_package()

    def allow_loopback_only(event, args):
        if event == "socket.connect":
            address = args[1]
            # Windows asyncio creates its wakeup socket pair over ephemeral loopback TCP.
            if not (isinstance(address, tuple) and address[0] in {"localhost", "127.0.0.1", "::1"}):
                raise PermissionError("isolated evaluation permits only loopback connections")
    sys.addaudithook(allow_loopback_only)


def check_modules(root, manifest, role):
    modules = ae.imported_module_fingerprints(root, pf.ROOT)
    files = manifest[role]["source"]
    evaluator = manifest["evaluator"]["files"]
    for name, info in modules.items():
        src = Path(info["path"])
        is_eval = name == "eval" or name.startswith("eval.")
        path = src.relative_to(pf.ROOT if is_eval else root).as_posix()
        if info["sha256"] != (evaluator if is_eval else files).get(path):
            raise RuntimeError(f"module identity mismatch for {name}")
    return modules


def normalized(endpoint, result):
    body = result["response"]
    if endpoint == "/analyze":
        return ae.normalize_analyze(body, result["trace"])
    output = dict(body)
    if endpoint == "/score":
        trace = result.get("trace") or {}
        clause = next((c for c in trace.get("clauses", []) if c.get("position") == 0), {})
        output["abstain_reason"] = (clause.get("outcome") or {}).get("abstain_reason")
    return output


def protected_runtime(repo):
    def cpu_float32(model):
        devices = {str(param.device) for param in model.parameters()}
        dtypes = {str(param.dtype) for param in model.parameters() if param.is_floating_point()}
        if devices != {"cpu"} or dtypes != {"torch.float32"}:
            raise RuntimeError("protected model is not on CPU float32")
        return {"device": "cpu", "dtype": "float32"}

    embedder = cpu_float32(repo._embedder.m)
    encoder = repo._encoder
    if hasattr(encoder, "sess"):
        providers = encoder.sess.get_providers()
        if providers != ["CPUExecutionProvider"]:
            raise RuntimeError("protected ONNX encoder is not CPU-only")
        encoder_settings = {"providers": providers, "weights": "int8"}
    else:
        encoder_settings = cpu_float32(encoder.model)
    return {"embedder": embedder, "encoder": encoder_settings}


def request_row(client, conn, example, endpoint, mode, first):
    from eval.scoring import score_example
    result = ae.api_request(client, conn, example, endpoint)
    scored = score_example(example, normalized(endpoint, result), allow_repeated_cases=endpoint == "/analyze")
    if result["http_status"] != 200:
        scored["passed"] = False
        scored.setdefault("critical_errors", []).append("http_failure")
    spend = result.get("spend") or {}
    if (spend.get("calls") or 0) != 0 or spend.get("cost_usd", 0) not in (None, 0, 0.0, "0"):
        raise RuntimeError("unexpected paid accounting in isolated run")
    import psutil
    memory = psutil.Process().memory_info()
    return {"process_rss_bytes": memory.rss, "process_peak_working_set_bytes": getattr(memory, "peak_wset", None),
            "id": example["id"], "group_id": example["group_id"], "task": example["task"],
            "lane": example.get("evaluation_lane"), "mechanism": example.get("mechanism"),
            "polarity": example.get("polarity"), "mode": mode, "endpoint": endpoint,
            "input_sha256": ae.digest(example["input"]), "expected": example["expected"],
            "first_request_in_mode": first, "score": scored, **result}


class _AssessorDiagnostics:
    """Local raw output file for an isolated, registered runner only."""
    def __init__(self, path):
        self.path = path
        self.path.touch(exist_ok=False)
        self.lock = threading.Lock()
        self.closed = False

    def for_request(self, mode, input_id, endpoint):
        def write(row):
            with self.lock:
                if not self.closed:
                    with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                        stream.write(json.dumps({"mode": mode, "id": input_id, "endpoint": endpoint, **row},
                                                ensure_ascii=True) + "\n")
        return write

    def close(self):
        with self.lock:
            self.closed = True


def worker(path, role):
    manifest = pf.verify(path)
    folder = path.parent
    root = Path(manifest[role]["root"])
    if manifest["split"] == "prepare-index" and role != "candidate":
        raise ValueError("preparation uses candidate code only")
    pf.write_new(folder / f"{role}-started.json", {"manifest": ae.file_hash(path), "role": role})
    policy = manifest["policy"] if role == "candidate" else "frozen"
    environment = manifest["environment"] if role == "candidate" else manifest["baseline_environment"]
    restrict_process(root, policy, manifest["prepared_index"] if role == "candidate" else None, environment)
    # The first application import is after the source, environment, input plan, model, DB and artifact checks.
    from api import main
    from api.repo import PgRepo
    from api.index import app
    from fastapi.testclient import TestClient
    from eval import preflight as pinned
    if Path(pinned.__file__).resolve() != Path(pf.__file__).resolve():
        raise RuntimeError("wrong evaluator tree")
    check_modules(root, manifest, role)
    conn = ae.isolated_connection()
    diagnostics = None
    try:
        if policy in {"grounded", "span_relation"}:
            diagnostics = _AssessorDiagnostics(folder / f"candidate-{policy.replace('_', '-')}-raw.jsonl")
        started = time.perf_counter()
        if manifest["split"] == "prepare-index":
            from api.litigation import load_published_analogies
            from api.reference_index import build
            from pipeline.models.embed import get_embedder
            index_path = folder / "index.npz"
            if index_path.exists():
                raise FileExistsError(index_path)
            metadata = build(load_published_analogies(conn), get_embedder("qwen3-0.6b"), index_path)
            result = {"sha256": ae.file_hash(index_path), "metadata": metadata,
                      "elapsed_s": time.perf_counter() - started}
            modules = check_modules(root, manifest, role)
            if ae.index_fingerprint(conn) != manifest["database_index"]:
                raise RuntimeError("database changed during index preparation")
            pf.verify(path)
            pf.write_new(folder / "index-receipt.json", {**result, "modules": modules})
            return
        examples, _ = pf.selected_examples(manifest["split"], manifest["ids"])
        progress = folder / f"{role}.jsonl"
        totals = {}
        protected = None
        with progress.open("x", encoding="utf-8") as stream:
            for mode in manifest["modes"]:
                repo = PgRepo(conn, embedder=None if mode == "embedding" else False)
                if mode == "keyword":
                    repo._encoder = False
                main._repo = repo
                count = 0
                with TestClient(app, raise_server_exceptions=False) as client:
                    for example in examples:
                        for endpoint in ae.endpoints_for(example):
                            if diagnostics is not None:
                                setattr(repo, f"_{policy}_diagnostics", diagnostics.for_request(mode, example["id"], endpoint))
                            row = request_row(client, conn, example, endpoint, mode, count == 0)
                            stream.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
                            stream.flush()
                            count += 1
                if mode == "embedding" and any(x["task"] != "contract_evidence_distinction" for x in examples):
                    if not repo._embedder or type(repo._embedder).__name__ != "Local":
                        raise RuntimeError("embedding mode did not load the selected local embedder")
                    if policy == "span_relation":
                        protected = protected_runtime(repo)
                totals[mode] = count
        modules = check_modules(root, manifest, role)
        if ae.index_fingerprint(conn) != manifest["database_index"]:
            raise RuntimeError("database changed during request plan")
        pf.verify(path)
        receipt = {"requests": totals, "seconds": time.perf_counter() - started,
                   "raw_sha256": ae.file_hash(progress), "modules": modules}
        if diagnostics is not None:
            diagnostics.close()
            receipt[f"{policy}_raw_sha256"] = ae.file_hash(diagnostics.path)
        if protected is not None:
            receipt["protected_runtime"] = protected
        pf.write_new(folder / f"{role}-complete.json", receipt)
    finally:
        if diagnostics is not None:
            diagnostics.close()
        conn.close()


def paired_report(folder, manifest):
    """Group results within endpoint/mode. A second endpoint never creates a new group."""
    from collections import defaultdict
    from statistics import mean
    def read(role):
        with (folder / f"{role}.jsonl").open(encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream]
        indexed = {(r["mode"], r["endpoint"], r["id"]): r for r in rows}
        if len(indexed) != len(rows):
            raise ValueError("duplicate exposure within arm")
        return indexed
    arms = {role: read(role) for role in ("baseline", "candidate")}
    expected = {(mode, endpoint, x["id"]) for mode in manifest["modes"]
                for x in manifest["plan"]["requests"] for endpoint in x["endpoints"]}
    if any(arm.keys() != expected for arm in arms.values()):
        raise ValueError("matched exposed requests differ from frozen plan")
    totals = defaultdict(list)
    diagnostics = []
    safety = []
    for key in sorted(expected):
        old, new = (arms[role][key] for role in ("baseline", "candidate"))
        if (old["expected"], old["input_sha256"], old["group_id"]) != (new["expected"], new["input_sha256"], new["group_id"]):
            raise ValueError("unmatched input or label bytes")
        totals[(key[0], key[1], new["lane"], new["group_id"])].append(
            (int(old["score"]["passed"]), int(new["score"]["passed"])))
        def errors(row):
            score = row["score"]
            return {f"{field}:{v}" for field in ("critical_errors", "wrong_reference_case_keys",
                    "forbidden_case_keys", "irrelevant_case_keys", "unjudged_case_keys") for v in score.get(field, [])}
        added = errors(new) - errors(old)
        if added:
            safety.append({"mode": key[0], "endpoint": key[1], "id": key[2], "added": sorted(added)})
        required = new["expected"].get("expected_reference_clause_ids", {})
        if not required:
            continue
        steps = [s for c in (new.get("trace") or {}).get("clauses", []) for s in c.get("steps", [])
                 if s.get("step") == "reviewed_reference_candidates"]
        for depth in (3, 6, 12):
            pairs = {(r["case_key"], r["clause_id"]) for s in steps for r in s["rows"]
                     if r["rank"] <= depth or (r.get("typed_rank") or depth + 1) <= depth}
            covered = [case for case, ids in required.items() if any((case, cid) in pairs for cid in ids)]
            diagnostics.append({"mode": key[0], "endpoint": key[1], "id": key[2], "depth": depth,
                                "observed": bool(steps), "required_cases": len(required),
                                "exact_eligible_hits": len(covered) if steps else None,
                                "all_required": len(covered) == len(required) if steps else None})
    grouped = defaultdict(list)
    for (mode, endpoint, lane, _group), pairs in totals.items():
        grouped[(mode, endpoint, lane)].append((mean(p[0] for p in pairs), mean(p[1] for p in pairs)))
    summary = [{"mode": mode, "endpoint": endpoint, "lane": lane, "groups": len(values),
                "baseline_success": mean(r[0] for r in values), "candidate_success": mean(r[1] for r in values),
                "paired_gain": mean(r[1] - r[0] for r in values)}
               for (mode, endpoint, lane), values in sorted(grouped.items())]
    return {"scope": "exposed development or validation only", "grouped": summary,
            "candidate_exact_reference_recall": diagnostics, "new_safety_errors": safety}


def execute(path):
    path = path.resolve()
    if path.name != "manifest.json" or path.parent != pf.run_dir(path.parent.name):
        raise ValueError("invalid isolated manifest path")
    pf.write_new(path.parent / "started.json", {"manifest": ae.file_hash(path)})
    try:
        manifest = pf.verify(path)
        pf.write_new(path.parent / "preflight.json", {"passed": True, "manifest": ae.file_hash(path)})
        roles = ("candidate",) if manifest["split"] == "prepare-index" else ("baseline", "candidate")
        for role in roles:
            # Separating processes prevents a cached candidate application/model from contaminating the other arm.
            with (path.parent / f"{role}.log").open("x", encoding="utf-8") as log:
                subprocess.run([sys.executable, "-B", "-m", "eval.implementation_regression",
                                "--manifest", str(path), "--worker", role], cwd=pf.ROOT,
                               stdout=log, stderr=subprocess.STDOUT, check=True)
        if manifest["split"] != "prepare-index":
            pf.write_new(path.parent / "paired.json", paired_report(path.parent, manifest))
        pf.write_new(path.parent / "complete.json", {"manifest": ae.file_hash(path), "roles": list(roles)})
    except Exception as exc:
        pf.write_new(path.parent / "failure.json", {"error": type(exc).__name__, "detail": str(exc)})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--worker", choices=["baseline", "candidate"], help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        if not (args.manifest.parent / "preflight.json").is_file() or not (args.manifest.parent / "started.json").is_file():
            raise ValueError("a worker requires a parent preflight")
        worker(args.manifest.resolve(), args.worker)
    else:
        execute(args.manifest)
