"""Seal and run the registered constrained-Qwen structural decoder gate."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from eval import implementation_qwen_prefill as prefill, preflight as pf
from pipeline.models import grounded_constrained as arm
from pipeline.models.grounded_constraint_protocol import RATIONALE

DECODER_PREREG = "docs/implementation/2026-12-04/fast-policy/qwen-decoder-prereg-01.md"
PREFILL_RUN = "qwen-prefill-cuda-01"
PREFILL_SEAL = "qwen-prefill-seal-01"
RECEIPT_NAME = "qwen-decoder-receipt.json"
QUALIFICATION = pf.EVIDENCE / "fast-policy" / RECEIPT_NAME
SOURCES = (*prefill.SOURCE, DECODER_PREREG, "eval/implementation_qwen_decoder.py",
           "pipeline/models/grounded_constrained.py", "pipeline/models/grounded_constraint_protocol.py",
           "pipeline/tests/test_grounded_constrained.py")


def committed():
    blobs = pf.git_blobs(pf.ROOT, SOURCES)
    diff = subprocess.run(["git", "-C", str(pf.ROOT), "diff", "--quiet", "HEAD", "--", *SOURCES], check=False)
    if None in blobs.values() or diff.returncode:
        raise ValueError("decoder inputs must match committed source and preregistration")
    return {name: pf.ae.file_hash(pf.ROOT / name) for name in SOURCES}


def read_prefill():
    outcome = pf.run_dir(PREFILL_RUN) / "prefill-receipt.json"
    receipt = json.loads(outcome.read_bytes())
    manifest_path = pf.run_dir(PREFILL_SEAL) / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    shapes_path = pf.run_dir(manifest["metadata"]) / "shapes.json"
    if (receipt["state"] != "passed_prefill_only" or receipt["decode_steps"] != 0
            or receipt["manifest_sha256"] != pf.ae.file_hash(manifest_path)
            or receipt["metadata_sha256"] != pf.ae.file_hash(shapes_path)
            or receipt["metadata_sha256"] != manifest["metadata_sha256"]):
        raise ValueError("passing prefill evidence required")
    paths = (outcome, manifest_path, shapes_path)
    return json.loads(shapes_path.read_bytes()), {p.relative_to(pf.ROOT).as_posix(): pf.ae.file_hash(p) for p in paths}


def native_identity(protocol, checkpoint):
    return {"checkpoint": checkpoint, "runtime": arm.settings(), "protocol": protocol.fingerprint()}


def platform_identity():
    return {"packages": {name: importlib.metadata.version(name) for name in
                         ("torch", "transformers", "accelerate", "safetensors", "tokenizers", "huggingface-hub", "psutil")},
            "python": {"exe": sys.executable, "version": sys.version},
            "environment": {key: os.environ.get(key) for key in prefill.RUNTIME_ENV}}


def exposed_shapes(tokenizer, layouts):
    import psycopg
    from api.litigation import load_published_analogies
    from api.reference_index import inventory
    from api.repo import _segment_analysis

    with psycopg.connect("postgresql://quantify:quantify@localhost:5432/quantify", autocommit=True,
                         options="-c default_transaction_read_only=on") as conn:
        cards, source_hash = inventory(load_published_analogies(conn))
    drafts = [ex["input"]["text"] for split, ids in pf.GROUNDED_SPLITS.items()
              for ex in pf.selected_examples(split, sorted(ids))[0]]
    components = set()
    for draft in drafts:
        clauses, meaningful = _segment_analysis(draft)
        components.update(clause["text"] for clause, keep in zip(clauses, meaningful, strict=True)
                          if keep and clause["text"] != draft)
    variants = drafts + sorted(components - set(drafts))
    census = []
    longest = (0, None)
    for draft in variants:
        counts = []
        for key, (_, issue, basis, quote, differences), _ in cards:
            fields = dict(D=draft, Q=quote, B=basis, I=issue, M=differences)
            ids, _ = arm.prompt(tokenizer, fields)
            counts.append({"reference": list(key), "tokens": len(ids)})
            if len(ids) > longest[0]:
                longest = len(ids), fields
        census.append({"text_sha256": pf.ae.digest(draft), "lengths": counts})
    max_tokens, original = longest
    if max_tokens > arm.CONTEXT_TOKENS - arm.OUTPUT_TOKENS:
        raise ValueError("required source shape exceeds engineering prompt ceiling")
    bound = max(row["prompt_tokens"] for shape in layouts.values() for row in shape)
    boundary = None
    if max_tokens > bound:
        shape = prefill.placeholders(tokenizer, original)
        fields = shape["fields"]
        ids, spans = arm.prompt(tokenizer, fields)
        if len(ids) < max_tokens:
            fields["D"] = "alpha " * (max_tokens - len(ids)) + fields["D"]
            ids, spans = arm.prompt(tokenizer, fields)
        if not max_tokens <= len(ids) <= arm.CONTEXT_TOKENS - arm.OUTPUT_TOKENS:
            raise ValueError("neutral boundary probe did not reproduce required prompt length")
        boundary = {"fields": fields, "prompt_tokens": len(ids), "span_count": len(spans),
                    "input_ids_sha256": pf.ae.digest(ids)}
    return {"inventory_sha256": source_hash, "whole_drafts": len(drafts), "clause_variants": len(variants) - len(drafts),
            "max_original_prompt_tokens": max_tokens, "lengths": census, "boundary": boundary}


def seal(folder):
    folder.mkdir(exist_ok=False)
    sources = committed()
    original, source_hash = read_prefill()
    tok, protocol = arm.tokenizer_and_protocol(prefill.SNAPSHOT)
    prefill.verify_prompts(tok, original)
    identity = native_identity(protocol, arm.grounded.cfg.snapshot_identity(prefill.SNAPSHOT))
    routes = {"unions": original["unions"], "input_coverage": exposed_shapes(tok, original["unions"])}
    for shape in routes["unions"].values():
        for row in shape:
            if pf.ae.digest(arm.prompt(tok, row["fields"])[0]) != row["input_ids_sha256"]:
                raise ValueError("decoder prompt differs from registered prefill tokenizer IDs")
    manifest = {"source_sha256": sources, "prefill_evidence_sha256": source_hash, "routes": routes,
                "runtime_identity": identity, "runtime_sha256": arm.hash_json(identity),
                "platform": platform_identity(), "snapshot": str(prefill.SNAPSHOT)}
    path = folder / "manifest.json"
    pf.write_new(path, manifest)
    pf.write_new(folder / "seal.json", {"manifest_sha256": pf.ae.file_hash(path)})


def verified(name):
    folder = pf.run_dir(name)
    path = folder / "manifest.json"
    digest = pf.ae.file_hash(path)
    if json.loads((folder / "seal.json").read_bytes())["manifest_sha256"] != digest:
        raise ValueError("decoder manifest seal mismatch")
    manifest = json.loads(path.read_bytes())
    original, prefill_hash = read_prefill()
    if (manifest["source_sha256"] != committed() or manifest["prefill_evidence_sha256"] != prefill_hash
            or manifest["routes"]["unions"] != original["unions"] or manifest["platform"] != platform_identity()):
        raise ValueError("sealed decoder inputs changed")
    snapshot = Path(manifest["snapshot"])
    if snapshot != prefill.SNAPSHOT:
        raise ValueError("sealed decoder snapshot changed")
    tokenizer, protocol = arm.tokenizer_and_protocol(snapshot)
    identity = native_identity(protocol, arm.grounded.cfg.snapshot_identity(snapshot))
    if arm.hash_json(identity) != manifest["runtime_sha256"] or arm.hash_json(manifest["runtime_identity"]) != manifest["runtime_sha256"]:
        raise ValueError("sealed decoder runtime identity changed")
    for row in [*manifest["routes"]["unions"]["12"], manifest["routes"]["input_coverage"]["boundary"]]:
        if row is None:
            continue
        ids, spans = arm.prompt(tokenizer, row["fields"])
        if (pf.ae.digest(ids) != row["input_ids_sha256"] or len(ids) != row["prompt_tokens"]
                or len(spans) != row["span_count"]):
            raise ValueError("sealed decoder input shape changed")
    return manifest, digest, tokenizer, protocol


def checked_route(raw, data, fields, forced):
    if data["problem"]:
        return False
    if not forced:
        return data["teacher_choices"] == 0
    if data["teacher_choices"] <= 0 or data.get("decision") != "supported":
        return False
    _, spans = arm.grounded.indexed_spans({field: fields[field] for field in arm.grounded.cfg.FIELDS})
    draft = next((label for label in spans if label.startswith("D")), None)
    reference = next((label for label in spans if label.startswith(("Q", "B"))), None)
    expected = [["N", [draft], [reference], RATIONALE]] + [["S", [draft], [reference]]] * 4
    return json.loads(raw) == expected


def measured(engine, layout, forced):
    from psutil import Process

    engine.synchronize()
    engine.torch.cuda.reset_peak_memory_stats(arm.DEVICE)
    first = len(engine.memory.samples)
    start = time.perf_counter()
    results = arm.assess_batch(engine, [row["fields"] for row in layout], time.monotonic() + arm.DEADLINE_S,
                               forced=forced)
    for (raw, data), row in zip(results, layout, strict=True):
        if not checked_route(raw, data, row["fields"], forced) and not data["problem"]:
            data["problem"] = "registered_structural_route_mismatch"
    engine.synchronize()
    elapsed = time.perf_counter() - start
    process = Process().memory_info()
    data = [row for _, row in results]
    return {"wall_s": elapsed, "pairs": len(layout), "completed": sum(row["problem"] is None for row in data),
            "memory": engine.memory.samples[first:], "rss_bytes": process.rss,
            "peak_working_set_bytes": getattr(process, "peak_wset", None),
            "rows": [{**row, "raw_structural_output": raw} for raw, row in results]}


def qualification(receipt):
    highest = 0
    required = receipt["source_coverage"]["max_original_prompt_tokens"]
    for route in ("unforced", "fully_cited"):
        for size in ("6", "12"):
            record = receipt["timed"][route][size]
            if (len(record) != prefill.REPETITIONS or receipt["warmups"][route][size]["completed"] != int(size)
                    or any(t["completed"] != int(size) or not 0 <= t["wall_s"] <= prefill.LIMIT_S for t in record)):
                raise ValueError("decoder structural latency or completion gate failed")
            highest = max(highest, *(r["prompt_tokens"] for trial in record for r in trial["rows"]))
    if receipt["boundary"]:
        measured_bounds = []
        for route in ("unforced", "fully_cited"):
            trial = receipt["boundary"][route]
            if trial["completed"] != 2:
                raise ValueError("decoder boundary execution gate failed")
            measured_bounds.append(min(row["prompt_tokens"] for row in trial["rows"]))
        highest = max(highest, min(measured_bounds))
    if not required <= highest <= arm.CONTEXT_TOKENS - arm.OUTPUT_TOKENS:
        raise ValueError("decoder prompt coverage gate failed")
    return highest


def run(folder, seal_name):
    folder.mkdir(exist_ok=False)
    result = {"state": "failed", "timed": {}, "warmups": {}, "boundary": {}}
    try:
        manifest, seal_hash, tokenizer, protocol = verified(seal_name)
        result.update(manifest_sha256=seal_hash, runtime_sha256=manifest["runtime_sha256"],
                      source_sha256=manifest["source_sha256"], platform=manifest["platform"],
                      source_coverage=manifest["routes"]["input_coverage"])
        start = time.perf_counter()
        engine = arm.LocalEngine(prefill.SNAPSHOT, tokenizer, protocol, time.monotonic() + arm.DEADLINE_S)
        result["cold"] = {"wall_s": time.perf_counter() - start, "memory": engine.memory.samples.copy(),
                          "torch_threads": engine.torch.get_num_threads(),
                          "torch_interop_threads": engine.torch.get_num_interop_threads()}
        for route, forced in (("unforced", False), ("fully_cited", True)):
            result["timed"][route] = {}
            result["warmups"][route] = {}
            for size in ("6", "12"):
                rows = manifest["routes"]["unions"][size]
                result["warmups"][route][size] = measured(engine, rows, forced)
                trials = result["timed"][route].setdefault(size, [])
                for _ in range(prefill.REPETITIONS):
                    trials.append(measured(engine, rows, forced))
            boundary = result["source_coverage"]["boundary"]
            if boundary:
                result["boundary"][route] = measured(engine, [boundary, boundary], forced)
        result["qualified_prompt_tokens"] = qualification(result)
        result["state"] = "passed"
    except Exception as exc:
        result["failure"] = {"class": type(exc).__name__, "message": str(exc)[:500]}
    finally:
        pf.write_new(folder / RECEIPT_NAME, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("seal", "run"))
    parser.add_argument("name")
    parser.add_argument("--from-name")
    args = parser.parse_args()
    if (args.command == "run") != bool(args.from_name):
        parser.error("run requires --from-name")
    os.environ.update(pf.ENV | prefill.RUNTIME_ENV)
    for key in pf.ae.SECRETS:
        os.environ.pop(key, None)

    def offline(event, _):
        if event == "socket.connect":
            raise PermissionError("decoder qualification blocks all Python socket connections")

    sys.addaudithook(offline)
    folder = pf.run_dir(args.name)
    if args.command == "seal":
        seal(folder)
    else:
        run(folder, args.from_name)


if __name__ == "__main__":
    main()
