import hashlib
import json

import pytest

from api import reference_index as ri
from eval import preflight as pf
from pipeline.models import qwen_reranker_config as qc
from pipeline.models import rerank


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
