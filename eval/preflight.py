"""Freeze and verify isolated, exposed Quantify runs. No endpoint, inference or held-out option."""
from __future__ import annotations

import argparse
import sysconfig
import importlib.metadata
import json
import os
import re
import runpy
import subprocess
import sys
from pathlib import Path

from eval import api_eval as ae

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "wording-retrieval"
EVIDENCE = ROOT / "docs/implementation/2026-12-04"
RUNS = EVIDENCE / "runs"
BASE_SHA = "db7fb366e30654240e6bc9585b12c59182503818f20c6b55ac123f56e2f40304"
BASE_COMMIT = "e355a47e1e3d955f1c6fba1df1efa2765581ead7"
HISTORICAL_EVALUATOR = "bb85c43d9053e7de32b64a0d6776a1b1123db64eb39638418ef89624bce258c0"
SPLITS = ("prepare-index", "wording_dev", "extra_dev", "dev", "val")
ENV = {**ae.SETTINGS, "CUDA_VISIBLE_DEVICES": "-1", "HF_HUB_DISABLE_TELEMETRY": "1",
       "HF_HUB_CACHE": str(Path(ae.SETTINGS["HF_HOME"]) / "hub"),
       "TOKENIZERS_PARALLELISM": "false", "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4"}
QWEN_POLICIES = ("qwen_pair", "qwen_joint")
POLICIES = ("frozen", "simple", "bge", *QWEN_POLICIES, "grounded", "span_relation")
QWEN_ENV_KEYS = ("QUANTIFY_QWEN_RERANKER_SNAPSHOT", "QUANTIFY_QWEN_RERANKER_SHA256")
GROUNDED_ENV_KEYS = ("QUANTIFY_GROUNDED_SNAPSHOT", "QUANTIFY_GROUNDED_SHA256")
SPAN_RELATION_ENV_KEYS = ("QUANTIFY_SPAN_RELATION_SNAPSHOT", "QUANTIFY_SPAN_RELATION_SHA256",
                          "QUANTIFY_SPAN_RELATION_STRUCTURAL_RECEIPT")
# Deployed encoder bundle from the retained frozen runtime manifest.
ONNX_DEPLOYMENT_ASSETS = {
    "api/models/legal-bert-cuad-int8/meta.json":
        "990accbe5fca0453e032abe035205077ee33689f9bec3f78f35a76578b0b44be",
    "api/models/legal-bert-cuad-int8/model.onnx":
        "7a3527e86dd44d59a9696096815e0efbc871a69993605663993f9593542c2d84",
    "api/models/legal-bert-cuad-int8/tokenizer.json":
        "ae56e2b79e3c2a3cedc8fa1fd72d878c11fe38858eab88ac738afaa2a563d7f5",
    "api/models/legal-bert-cuad-int8/weights-0.bin":
        "1178c2d6d2d3a0c44876560f2f64fd9df602eca1d2bb40893f0f4259ab812cd3",
    "api/models/legal-bert-cuad-int8/weights-1.bin":
        "b53a701731da26b8a0e4a70f173f319acb016b20f876a79b81376703ecd9856e",
}
GROUNDED_PREREG = ("grounded-prereg-01.md", "grounded-runtime-prereg-01.md")
SPAN_RELATION_PREREG = ("span-relation-prereg-01.md", "span-relation-runtime-prereg-01.md")
GROUNDED_SPLITS = {
    "wording_dev": {"wd_001", "wd_002", "wd_003", "wd_004", "wd_005", "wd_007", "wd_009"},
    "dev": {"ex_113"},
}
DEPLOYMENT = ("requirements.txt", "vercel.json", "vercel-build.sh", ".env.example", "web/index.html",
              "web/vite.config.ts", "web/eslint.config.js", "web/tsconfig.json", "web/tsconfig.app.json",
              ".gitattributes", ".gitignore", "web/package-lock.json", "api/requirements.txt")
EVAL_FILES = ("api_eval.py", "wording_eval.py", "prepare_cohort.py", "scoring.py", "preflight.py",
              "implementation_regression.py", "manifest.json", "cohort.json", "new_queries.json",
              "full_contracts.json", "wording_dev.json", "wording_label_overlay.json",
              "wording_extra_dev.json", "wording_extra_dev_overlay.json")


def write_new(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, default=str)
        stream.write("\n")


def run_dir(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", name):
        raise ValueError("invalid run name")
    result = (RUNS / name).resolve()
    if result.parent != RUNS.resolve() or ROOT != Path(ae.EVAL_ROOT).resolve():
        raise ValueError("invalid run directory")
    return result


def deployment_files(root):
    files = {name: ae.file_hash(root / name) for name in DEPLOYMENT if (root / name).is_file()}
    for directory, pattern in (("api/models", "*"), ("web/scripts", "*.mjs"), ("eval", "*.mjs"),
                               ("api/tests", "*.py"), ("pipeline/tests", "*.py"), ("eval", "test*.py")):
        for path in (root / directory).rglob(pattern):
            if path.is_file() and "__pycache__" not in path.parts:
                files[path.relative_to(root).as_posix()] = ae.file_hash(path)
    required = ("requirements.txt", "vercel.json", "vercel-build.sh", "web/index.html", "web/vite.config.ts")
    if any(name not in files for name in required):
        raise ValueError("missing build input")
    return files


def git_blobs(root, names):
    records = subprocess.check_output(["git", "-C", str(root), "ls-tree", "HEAD", "-r", "-z"])
    blobs = {}
    for row in records.split(b"\0"):
        if row:
            metadata, name = row.split(b"\t", 1)
            blobs[os.fsdecode(name)] = metadata.split()[2].decode()
    return {name: blobs.get(name) for name in sorted(names)}


def application(root):
    source = ae.source_files(root)
    runtime = deployment_files(root)
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    return {"root": str(root), "commit": head, "source": source, "source_sha256": ae.digest(source),
            "build_tests_and_assets": runtime, "git_head_blobs": git_blobs(root, source.keys() | runtime.keys())}


def evaluator():
    from eval.prepare_cohort import RESEARCH_FILES, RESEARCH_DIR
    paths = [ROOT / "eval" / n for n in EVAL_FILES]
    # Bind the active local launcher and browser verification helpers as they are introduced.
    paths.extend(p for p in (ROOT / "eval").glob("implementation_*")
                 if p.is_file() and p.suffix in {".py", ".mjs", ".ps1"})
    paths.extend(RESEARCH_DIR / n for n in RESEARCH_FILES)
    # Only named exposed overlays belong in this runner. Reserved custody stores are unreachable.
    files = {p.relative_to(ROOT).as_posix(): ae.file_hash(p) for p in paths}
    return {"files": files, "git_head_blobs": git_blobs(ROOT, files), "sha256": ae.digest(files)}


def exposed(split):
    if split not in SPLITS:
        raise ValueError("only exposed development and validation splits are permitted")
    if split == "prepare-index":
        return [], []
    if split in ("dev", "val"):
        from eval.prepare_cohort import load_examples
        return load_examples(split), []
    from eval.wording_eval import _read_queries
    query, overlay, tag = (("wording_dev.json", "wording_label_overlay.json", "dev") if split == "wording_dev"
                           else ("wording_extra_dev.json", "wording_extra_dev_overlay.json", "extra_dev"))
    _, _, rows, excluded = _read_queries(ROOT / "eval" / query, ROOT / "eval" / overlay, tag)
    return rows, excluded


def selected_examples(split, ids):
    examples, excluded = exposed(split)
    if len(ids) != len(set(ids)) or set(ids) - {x["id"] for x in examples}:
        raise ValueError("unknown or duplicate exposed input")
    selected = [x for x in examples if not ids or x["id"] in ids]
    return selected, excluded


def request_plan(split, ids):
    examples, excluded = selected_examples(split, ids)
    return {"requests": [{"id": x["id"], "group": x["group_id"], "lane": x.get("evaluation_lane"),
                         "task": x["task"], "input_sha256": ae.digest(x["input"]),
                         "expected_sha256": ae.digest(x["expected"]), "endpoints": ae.endpoints_for(x)}
                        for x in examples], "quarantined": excluded}


def safe_index(path):
    if not path:
        return None
    path = Path(path).resolve()
    if path.name != "index.npz" or path.parent.parent != RUNS.resolve() or not path.is_file():
        raise ValueError("only an index from a completed preparation run is permitted")
    receipt = json.loads((path.parent / "index-receipt.json").read_bytes())
    fingerprint = ae.file_hash(path)
    if receipt["sha256"] != fingerprint:
        raise ValueError("prepared index differs from receipt")
    return {"path": str(path), "sha256": fingerprint, "receipt_sha256": ae.file_hash(path.parent / "index-receipt.json")}


def readonly_index():
    import psycopg
    with psycopg.connect("postgresql://quantify:quantify@localhost:5432/quantify", autocommit=True,
                         options="-c default_transaction_read_only=on") as conn:
        if conn.execute("SHOW transaction_read_only").fetchone()[0] != "on":
            raise ValueError("evaluation database must be read only")
        return ae.index_fingerprint(conn)


def bge_fingerprint():
    revision = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
    directory = Path(ENV["HF_HUB_CACHE"]) / "models--BAAI--bge-reranker-v2-m3" / "snapshots" / revision
    files = {p.name: ae.file_hash(p) for p in sorted(directory.glob("*")) if p.is_file()}
    required = {"config.json", "model.safetensors", "sentencepiece.bpe.model", "special_tokens_map.json",
                "tokenizer_config.json", "tokenizer.json"}
    if required - files.keys() or directory.joinpath("model.safetensors").stat().st_size != 2271071852:
        raise ValueError("incomplete pinned BGE snapshot")
    return {"repo": "BAAI/bge-reranker-v2-m3", "revision": revision, "snapshot": str(directory),
            "files": files, "sha256": ae.digest(files), "device": "cpu", "dtype": "float32",
            "token_limit": 512, "batch": 2, "raw_logits": True, "truncated_pairs": "abstain",
            "license": "Apache-2.0", "card": "https://huggingface.co/BAAI/bge-reranker-v2-m3",
            "libraries": {p: importlib.metadata.version(p) for p in ("huggingface-hub", "safetensors")}}


def qwen_fingerprint(*, joint=False):
    # Read the candidate's standard-library configuration without importing any candidate
    # pipeline modules into the process that will subsequently load the baseline.
    cfg = runpy.run_path(str(ROOT / "pipeline/models/qwen_reranker_config.py"))
    directory = Path(ENV["HF_HUB_CACHE"]) / "models--Qwen--Qwen3-Reranker-0.6B" / "snapshots" / cfg["REVISION"]
    identity = cfg["snapshot_identity"](directory, joint=joint)
    if (cfg["SNAPSHOT_ENV"], cfg["DIGEST_ENV"]) != QWEN_ENV_KEYS:
        raise ValueError("Unexpected Qwen reranker environment keys")
    return {**identity, "snapshot": str(directory), "device": "cpu", "dtype": "float32",
            "token_limit": cfg["MAX_PAIR_TOKENS"], "batch": 2, "logits_to_keep": 1, "use_cache": False,
            "raw_margins": "yes_minus_no", "truncated_pairs": "abstain", "max_clauses": 4, "local_only": True,
            "license": "Apache-2.0", "card": "https://huggingface.co/Qwen/Qwen3-Reranker-0.6B",
            "libraries": {p: importlib.metadata.version(p) for p in ("huggingface-hub", "safetensors", "transformers", "torch")}}


def grounded_fingerprint():
    cfg = runpy.run_path(str(ROOT / "pipeline/models/grounded_reference_config.py"))
    directory = Path(ENV["HF_HUB_CACHE"]) / "models--Qwen--Qwen3-1.7B" / "snapshots" / cfg["REVISION"]
    if (cfg["SNAPSHOT_ENV"], cfg["DIGEST_ENV"]) != GROUNDED_ENV_KEYS:
        raise ValueError("unexpected grounded environment keys")
    return {**cfg["snapshot_identity"](directory), "snapshot": str(directory),
            "prereg_sha256": {name: ae.file_hash(EVIDENCE / "next-policy" / name) for name in GROUNDED_PREREG},
            "libraries": {p: importlib.metadata.version(p) for p in
                          ("accelerate", "safetensors", "tokenizers", "transformers", "torch")}}


def span_relation_fingerprint():
    cfg = runpy.run_path(str(ROOT / "pipeline/models/span_relation_config.py"))
    directory = Path(ENV["HF_HUB_CACHE"]) / "models--fastino--gliner2-base-v1" / "snapshots" / cfg["REVISION"]
    if (cfg["SNAPSHOT_ENV"], cfg["DIGEST_ENV"], cfg["QUALIFIED_ENV"]) != SPAN_RELATION_ENV_KEYS:
        raise ValueError("unexpected span-relation environment keys")
    policy_dir = EVIDENCE / "fast-policy"
    prereg = {name: ae.file_hash(policy_dir / name) for name in SPAN_RELATION_PREREG}
    receipt_path = policy_dir / cfg["STRUCTURAL_RECEIPT"]
    if not receipt_path.is_file():
        raise ValueError("span-relation structural qualification required")
    identity = cfg["snapshot_identity"](directory)
    receipt = json.loads(receipt_path.read_bytes())
    qualified_context = cfg["qualification"](receipt, identity["sha256"])
    source = ("pipeline/models/span_relation.py", "pipeline/models/span_relation_config.py",
              "eval/implementation_span_relation_structural.py")
    if receipt.get("source_sha256") != {name: ae.file_hash(ROOT / name) for name in source} or (
        receipt.get("prereg_sha256") != prereg
    ):
        raise ValueError("span-relation structural qualification bytes differ")
    return {**identity, "snapshot": str(directory), "prereg_sha256": prereg,
            "qualified_context_tokens": qualified_context,
            "protected_components": {"embedder": {"device": "cpu", "dtype": "float32"},
                                     "torch_clause_encoders": {"device": "cpu", "dtype": "float32", "autocast": False},
                                     "onnx_clause_encoder": {"providers": ["CPUExecutionProvider"], "weights": "int8"},
                                     "local_specialists_device": "cpu"},
            "qualification_receipt": str(receipt_path), "qualification_sha256": ae.file_hash(receipt_path)}


def snapshot(split, ids, modes, policy, index, directory):
    if split not in SPLITS or policy not in POLICIES or not modes or tuple(modes) != ae.parse_modes(",".join(modes)):
        raise ValueError("invalid evaluation configuration")
    if split == "prepare-index" and (ids or index or policy != "frozen"):
        raise ValueError("preparation has no semantic inputs, candidate policy or existing index")
    if policy != "frozen" and not index:
        raise ValueError("the selected candidate requires a prepared index")
    if policy in {"grounded", "span_relation"} and (
        set(ids) != GROUNDED_SPLITS.get(split) or len(ids) != len(set(ids)) or list(modes) != ["embedding"]
    ):
        raise ValueError(f"{policy} development is restricted to the registered exposed inputs and embedding mode")
    historical = json.loads((EVIDENCE / "baseline-integrity.json").read_bytes())
    baseline = application(BASE)
    if baseline["source_sha256"] != BASE_SHA or baseline["commit"] != historical["baseline_head"]:
        raise ValueError("frozen baseline mismatch")
    if historical["frozen_application_commit"] != BASE_COMMIT or historical["evaluator"]["sha256"] != HISTORICAL_EVALUATOR:
        raise ValueError("historical provenance mismatch")
    models = ae.model_fingerprints(ROOT)
    db = readonly_index()
    if models != historical["models"] or db != historical["index"]:
        raise ValueError("installed model or reviewed database inventory mismatch")
    packages = {p: importlib.metadata.version(p) for p in (*historical["packages"], "psutil")}
    reranker = bge_fingerprint() if policy == "bge" else None
    environment = dict(ENV)
    if policy in QWEN_POLICIES:
        reranker = qwen_fingerprint(joint=policy == "qwen_joint")
        environment.update(dict(zip(QWEN_ENV_KEYS, (reranker["snapshot"], reranker["sha256"]), strict=True)))
    if policy == "grounded":
        reranker = grounded_fingerprint()
        environment.update(dict(zip(GROUNDED_ENV_KEYS, (reranker["snapshot"], reranker["sha256"]), strict=True)))
    if policy == "span_relation":
        reranker = span_relation_fingerprint()
        environment.update(dict(zip(SPAN_RELATION_ENV_KEYS, (reranker["snapshot"], reranker["sha256"],
                                                            reranker["qualification_receipt"]), strict=True)))
        environment["CUDA_VISIBLE_DEVICES"] = "0"
    candidate = application(ROOT)
    eval_identity = evaluator()
    if policy in {"grounded", "span_relation"}:
        # A manifest alone cannot authorize uncommitted assessor, runner, or application bytes.
        if policy == "grounded":
            files = [EVIDENCE / "next-policy" / name for name in GROUNDED_PREREG]
        else:
            files = [EVIDENCE / "fast-policy" / name for name in SPAN_RELATION_PREREG]
            files.append(Path(reranker["qualification_receipt"]))
        prereg = [path.relative_to(ROOT).as_posix() for path in files]
        prereg_blobs = git_blobs(ROOT, prereg)
        blobs = candidate["git_head_blobs"] | eval_identity["git_head_blobs"] | prereg_blobs
        # The generated encoder bundle is distributed outside Git. Every exempt file
        # must still be byte-bound in the manifest's deployment artifact inventory.
        required = candidate["source"].keys() | eval_identity["files"].keys() | prereg_blobs.keys()
        assets = candidate["build_tests_and_assets"]
        if any(assets.get(name) != digest for name, digest in ONNX_DEPLOYMENT_ASSETS.items()):
            raise ValueError(f"{policy} ONNX deployment assets differ from the frozen bundle")
        exempt = ONNX_DEPLOYMENT_ASSETS.keys() - required
        uncommitted = {name for name, blob in blobs.items() if blob is None}
        result = subprocess.run(["git", "-C", str(ROOT), "diff", "--quiet", "HEAD", "--", *blobs], check=False)
        if uncommitted - exempt or result.returncode:
            raise ValueError(f"{policy} run inputs must be committed")
    return {"schema": 1, "directory": str(directory), "split": split, "ids": ids, "modes": modes,
            "policy": policy, "prepared_index": safe_index(index), "baseline": baseline,
            "candidate": candidate, "historical_evaluator_sha256": HISTORICAL_EVALUATOR,
            "frozen_application_commit": BASE_COMMIT, "evaluator": eval_identity, "database_index": db,
            "models": models, "python": {"path": sys.executable, "version": sys.version},
            "packages": packages, "platform": sysconfig.get_platform(), "environment": environment,
            "baseline_environment": ENV, "reranker": reranker,
            "network": "loopback connections only; database read only; provider credentials removed",
            "vectors": {"model": "Qwen/Qwen3-Embedding-0.6B", "dimensions": 1024, "normalization": "L2",
                        "query_mode": "doc", "device": "CPU", "model_dtype": "float32", "max_tokens": 1024},
            "plan": request_plan(split, ids)}


def freeze(name, split, ids, modes, policy, index=None):
    directory = run_dir(name)
    directory.mkdir(parents=True, exist_ok=False)
    manifest = snapshot(split, ids, modes, policy, index, directory)
    path = directory / "manifest.json"
    write_new(path, manifest)
    write_new(directory / "seal.json", {"manifest_sha256": ae.file_hash(path)})
    return path


def verify(path):
    path = Path(path).resolve()
    if path.name != "manifest.json" or path.parent != run_dir(path.parent.name):
        raise ValueError("manifest must be in an isolated run directory")
    seal = json.loads((path.parent / "seal.json").read_bytes())
    if ae.file_hash(path) != seal["manifest_sha256"]:
        raise ValueError("manifest digest mismatch")
    expected = json.loads(path.read_bytes())
    index = expected["prepared_index"]
    current = snapshot(expected["split"], expected["ids"], expected["modes"], expected["policy"],
                       index["path"] if index else None, path.parent)
    frozen_head = expected["candidate"]["commit"]
    observed_head = current["candidate"]["commit"]
    if frozen_head != observed_head:
        # Evidence publication advances HEAD. Only documented evidence-only descendants can
        # replay the freeze; every application, evaluator, test, asset and config byte still matches.
        ancestor = subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor",
                                   frozen_head, observed_head], check=False)
        changed_paths = subprocess.check_output(["git", "-C", str(ROOT), "diff", "--name-only",
                                                 frozen_head, observed_head], text=True).splitlines()
        if ancestor.returncode or any(p != "task-state.md" and not p.startswith("docs/implementation/")
                                      for p in changed_paths):
            raise ValueError("candidate HEAD differs outside evidence-only descendants")
        current["candidate"]["commit"] = frozen_head
    # Freeze serializes ordered pairs as JSON arrays, including pairs built as tuples.
    if ae.digest(current) != ae.digest(expected):
        changed = [k for k in current.keys() | expected.keys()
                   if k not in current or k not in expected or ae.digest(current[k]) != ae.digest(expected[k])]
        raise ValueError("preflight mismatch: " + ", ".join(sorted(changed)))
    return expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    parser.add_argument("--split", required=True, choices=SPLITS)
    parser.add_argument("--ids", default="")
    parser.add_argument("--modes", default="embedding")
    parser.add_argument("--policy", choices=POLICIES, default="frozen")
    parser.add_argument("--index", type=Path)
    args = parser.parse_args()
    print(freeze(args.run, args.split, args.ids.split(",") if args.ids else [], list(ae.parse_modes(args.modes)),
                 args.policy, args.index))
