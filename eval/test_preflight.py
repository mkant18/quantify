import hashlib
import json

import pytest

from api import reference_index as ri
from eval import preflight as pf
from pipeline.models import qwen_reranker_config as qc
from pipeline.models import rerank


def test_span_relation_manifest_roundtrips_ordered_pairs_and_rejects_mutation(tmp_path, monkeypatch):
    from pipeline.models import span_relation_config as cfg

    monkeypatch.setattr(pf, "RUNS", tmp_path)
    relations = list(cfg.RELATIONS.items())

    def snapshot(split, ids, modes, policy, index, directory):
        return {"split": split, "ids": ids, "modes": modes, "policy": policy,
                "candidate": {"commit": "candidate"}, "prepared_index": {"path": str(index)},
                "reranker": {"relations": relations, "serialization": {"fields": list(cfg.FIELDS.items())}}}

    monkeypatch.setattr(pf, "snapshot", snapshot)
    path = pf.freeze("span-json-roundtrip", "dev", ["ex_113"], ["embedding"], "span_relation", tmp_path / "index.npz")
    assert pf.verify(path)["reranker"]["relations"] == [list(pair) for pair in relations]

    relations.reverse()
    with pytest.raises(ValueError, match="^preflight mismatch: reranker$"):
        pf.verify(path)
    relations.reverse()
    label, description = relations[0]
    relations[0] = (label, description + " changed")
    with pytest.raises(ValueError, match="^preflight mismatch: reranker$"):
        pf.verify(path)
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="^manifest digest mismatch$"):
        pf.verify(path)


@pytest.mark.parametrize("prompt_field", ["JOINT_DOCUMENT", "JOINT_INSTRUCTION"])
def test_joint_prompt_mutation_invalidates_frozen_preflight_and_runtime(tmp_path, monkeypatch, prompt_field):
    config_source = pf.ROOT / "pipeline/models/qwen_reranker_config.py"
    config = tmp_path / "pipeline/models/qwen_reranker_config.py"
    config.parent.mkdir(parents=True)
    config.write_text(config_source.read_text(encoding="utf-8") + "\nWEIGHT_BYTES = 6\n", encoding="utf-8")

    cache = tmp_path / "cache"
    snapshot = cache / "models--Qwen--Qwen3-Reranker-0.6B" / "snapshots" / qc.REVISION
    snapshot.mkdir(parents=True)
    files = ["config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt"]
    for name in files:
        (snapshot / name).write_bytes(b"double")
    monkeypatch.setattr(qc, "WEIGHT_BYTES", 6)

    monkeypatch.setattr(pf, "ROOT", tmp_path)
    monkeypatch.setattr(pf.ae, "EVAL_ROOT", tmp_path)
    monkeypatch.setattr(pf, "EVIDENCE", tmp_path)
    monkeypatch.setattr(pf, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(pf, "ENV", {**pf.ENV, "HF_HUB_CACHE": str(cache)})
    monkeypatch.setattr(pf.importlib.metadata, "version", lambda package: "fixture")
    monkeypatch.setattr(pf, "application", lambda path: (
        {"commit": "baseline", "source_sha256": pf.BASE_SHA} if path == pf.BASE else {"commit": "candidate"}
    ))
    monkeypatch.setattr(pf.ae, "model_fingerprints", lambda root: {})
    monkeypatch.setattr(pf, "readonly_index", lambda: {})
    monkeypatch.setattr(pf, "safe_index", lambda path: {"path": str(path)})
    monkeypatch.setattr(pf, "evaluator", lambda: {})
    monkeypatch.setattr(pf, "request_plan", lambda split, ids: {})
    pf.write_new(tmp_path / "baseline-integrity.json", {
        "baseline_head": "baseline", "frozen_application_commit": pf.BASE_COMMIT,
        "evaluator": {"sha256": pf.HISTORICAL_EVALUATOR}, "models": {}, "index": {}, "packages": [],
    })
    old_pair_identity = {
        "repo": qc.REPO, "revision": qc.REVISION, "files": {name: hashlib.sha256(b"double").hexdigest() for name in files},
        "template": {"prefix": qc.PREFIX, "body": qc.BODY, "suffix": qc.SUFFIX}, "instruction": qc.INSTRUCTION,
    }
    old_pair_digest = hashlib.sha256(json.dumps(old_pair_identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert pf.qwen_fingerprint()["sha256"] == old_pair_digest

    path = pf.freeze("joint-prompt", "wording_dev", [], ["embedding"], "qwen_joint", tmp_path / "index.npz")
    manifest = pf.verify(path)
    joint = manifest["reranker"]
    old_joint_digest = joint["sha256"]
    assert old_joint_digest != old_pair_digest
    assert joint["template"]["document"] == qc.JOINT_DOCUMENT and joint["instruction"] == qc.JOINT_INSTRUCTION
    assert manifest["environment"][qc.DIGEST_ENV] == qc.snapshot_identity(snapshot, joint=True)["sha256"] == old_joint_digest
    assert manifest["environment"][qc.SNAPSHOT_ENV] == str(snapshot)
    assert qc.DIGEST_ENV not in manifest["baseline_environment"]

    with config.open("a", encoding="utf-8") as stream:
        stream.write(f"\n{prompt_field} += ' modified'\n")
    monkeypatch.setattr(qc, prompt_field, getattr(qc, prompt_field) + " modified")
    assert pf.qwen_fingerprint()["sha256"] == qc.snapshot_identity(snapshot)["sha256"] == old_pair_digest
    assert pf.qwen_fingerprint(joint=True)["sha256"] == qc.snapshot_identity(snapshot, joint=True)["sha256"] != old_joint_digest
    with pytest.raises(ValueError, match="preflight mismatch: environment, reranker"):
        pf.verify(path)

    def do_not_load(*args, **kwargs):
        pytest.fail("A prompt digest mismatch must fail before loading weights")

    monkeypatch.setattr(rerank, "QwenReranker", do_not_load)
    monkeypatch.setenv(qc.SNAPSHOT_ENV, manifest["environment"][qc.SNAPSHOT_ENV])
    monkeypatch.setenv(qc.DIGEST_ENV, manifest["environment"][qc.DIGEST_ENV])
    with pytest.raises(ValueError, match="snapshot or prompt digest mismatch"):
        ri.ReferenceReranker("qwen_joint")._load()


def test_grounded_snapshot_binds_prompt_tokenizer_and_bounds(tmp_path, monkeypatch):
    from pipeline.models import grounded_reference_config as cfg

    # Stub only the two shard sizes. Snapshot hashing and config identity use actual fixture bytes.
    from pathlib import Path

    directory = tmp_path / cfg.REVISION
    directory.mkdir()
    files = ["config.json", "generation_config.json", "merges.txt", "model.safetensors.index.json",
             "tokenizer.json", "tokenizer_config.json", "vocab.json",
             "model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors"]
    for name in files:
        (directory / name).write_bytes(b"fixture")
    stat = Path.stat
    sizes = {"model-00001-of-00002.safetensors": 3441185608, "model-00002-of-00002.safetensors": 622329984}

    def fixture_stat(path, **kwargs):
        result = stat(path, **kwargs)
        if path.parent == directory and path.name in sizes:
            values = list(result)
            values[6] = sizes[path.name]
            return type(result)(values)
        return result

    monkeypatch.setattr(Path, "stat", fixture_stat)
    identity = cfg.snapshot_identity(directory)
    assert set(identity["files"]) == set(files)
    assert identity["batch"] == 1 and identity["context_tokens"] == 2048 and identity["output_tokens"] == 192
    assert identity["dtype"] == "float32" and identity["device"] == "cpu"
    monkeypatch.setattr(cfg, "GRAMMAR", cfg.GRAMMAR + " Updated.")
    assert cfg.snapshot_identity(directory)["sha256"] != identity["sha256"]
    revised = cfg.snapshot_identity(directory)
    (directory / "tokenizer.json").write_bytes(b"different")
    assert cfg.snapshot_identity(directory)["sha256"] != revised["sha256"]
    (directory / "generation_config.json").unlink()
    with pytest.raises(ValueError, match="incomplete"):
        cfg.snapshot_identity(directory)


@pytest.mark.legacy_local  # needs psutil + local ONNX grounded assets (D48)
def test_grounded_freeze_accepts_only_named_byte_bound_untracked_onnx_assets(tmp_path, monkeypatch):
    import subprocess

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    monkeypatch.setattr(pf, "ROOT", tmp_path)
    monkeypatch.setattr(pf.ae, "EVAL_ROOT", tmp_path)
    monkeypatch.setattr(pf, "EVIDENCE", tmp_path / "evidence")
    monkeypatch.setattr(pf, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(pf.ae, "model_fingerprints", lambda root: {})
    monkeypatch.setattr(pf, "readonly_index", lambda: {})
    monkeypatch.setattr(pf, "safe_index", lambda path: {"path": str(path)})
    monkeypatch.setattr(pf, "request_plan", lambda split, ids: {})
    monkeypatch.setattr(pf, "grounded_fingerprint", lambda: {"snapshot": "fixture", "sha256": "fixture"})
    fixture_baseline = {"commit": "baseline", "source_sha256": pf.BASE_SHA}
    application = pf.application
    monkeypatch.setattr(pf, "application", lambda root: fixture_baseline if root == pf.BASE else application(root))
    monkeypatch.setattr(pf, "evaluator", lambda: {"files": {}, "git_head_blobs": {}})

    git("init")
    required = ("requirements.txt", "vercel.json", "vercel-build.sh", "web/index.html", "web/vite.config.ts")
    for name in (*required, "api/app.py"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture\n")
    (tmp_path / ".gitignore").write_bytes(b"api/models/\n")
    prereg = pf.EVIDENCE / "next-policy"
    prereg.mkdir(parents=True)
    for name in pf.GROUNDED_PREREG:
        (prereg / name).write_bytes(b"fixture\n")
    git("add", ".")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "Fixture")
    pf.write_new(pf.EVIDENCE / "baseline-integrity.json", {
        "baseline_head": "baseline", "frozen_application_commit": pf.BASE_COMMIT,
        "evaluator": {"sha256": pf.HISTORICAL_EVALUATOR}, "models": {}, "index": {}, "packages": [],
    })
    asset_name = "api/models/legal-bert-cuad-int8/model.onnx"
    asset = tmp_path / asset_name
    asset.parent.mkdir(parents=True)
    asset.write_bytes(b"fixture weights")
    git("check-ignore", asset_name)
    monkeypatch.setattr(pf, "ONNX_DEPLOYMENT_ASSETS", {asset_name: pf.ae.file_hash(asset)})
    inputs = ("dev", ["ex_113"], ["embedding"], "grounded", "index.npz")
    manifest_path = pf.freeze("grounded-binding", *inputs)
    candidate = pf.verify(manifest_path)["candidate"]
    assert candidate["git_head_blobs"][asset_name] is None
    assert candidate["build_tests_and_assets"][asset_name] == pf.ae.file_hash(asset)

    asset.write_bytes(b"tampered weights")
    with pytest.raises(ValueError, match="grounded ONNX deployment assets differ"):
        pf.verify(manifest_path)
    with pytest.raises(ValueError, match="grounded ONNX deployment assets differ"):
        pf.freeze("reject-tampered", *inputs)
    asset.unlink()
    with pytest.raises(ValueError, match="grounded ONNX deployment assets differ"):
        pf.freeze("reject-missing", *inputs)
    asset.write_bytes(b"fixture weights")

    for name in ("unexpected.py", "extra-data.bin"):
        unknown = asset.parent / name
        unknown.write_bytes(b"untracked file")
        with pytest.raises(ValueError, match="grounded run inputs must be committed"):
            pf.freeze(f"reject-{name.split('.')[0]}", *inputs)
        unknown.unlink()
