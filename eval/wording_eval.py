"""Paired supplemental wording retrieval evaluation with challenge custody guards."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

EVAL_ROOT = Path(__file__).resolve().parent.parent
if str(EVAL_ROOT) not in sys.path:
    sys.path.insert(0, str(EVAL_ROOT))
from eval import api_eval


LOCKED_BASELINE = "62ec8f9ea22e8cb3372dca76ea9252714443bceb"
AUTHORIZED_CHALLENGE_QUERIES_SHA256 = "5709e0e5e9370f7897a900c44e49272cfe9fc9e50a3ee87aaa9f8b79dce33d20"
AUTHORIZED_CHALLENGE_OVERLAY_SHA256 = "bf9e0f6f15acdda11105b0ee31d5916f9b15620cbb6571bb75fc553f7f5d678b"
AUTHORIZED_CHALLENGE_IDS_SHA256 = "925beb66ce7fef5b26c602f82a76dc33a52ac25a0c6f4fb55a2dcf4a1d442711"
AUTHORIZED_EXTRA_DEV_QUERIES_SHA256 = "a978e25cd9fddab1a704061b7553576297bce3f7806fd1300b9d474e0ddcda0e"
AUTHORIZED_EXTRA_DEV_OVERLAY_SHA256 = "1f3af2c965868ebf44f02bcc4c48d18321c196dae7e93be0097085a3296b8e1a"
HERE = Path(__file__).resolve()
DEFAULT_MARKER = HERE.parents[1] / "docs" / "evidence" / "2026-12-04-wording" / "challenge.started"
DEFAULT_RESUME_MARKER = HERE.parents[1] / "docs" / "evidence" / "2026-12-04-wording" / "challenge-resumed.started"
ARM_MARKER_BASE = HERE.parents[1] / "docs" / "evidence" / "2026-12-04-wording"
DEFAULT_CHALLENGE_ATTEMPTS = ARM_MARKER_BASE / "paired-challenge-attempts"
DEFAULT_RESUME_HISTORY = ARM_MARKER_BASE / "challenge-resume-history.json"
DEFAULT_PREVIOUS_LOCK = ARM_MARKER_BASE / "challenge-lock.json"
DEFAULT_REPAIRED_LOCK = ARM_MARKER_BASE / "challenge-lock-repaired.json"
RESUME_EVALUATOR_FILES = {"eval/wording_eval.py", "eval/test_wording_eval.py"}
DEFAULT_OVERLAY = HERE.parent / "wording_label_overlay.json"
DEFAULT_EXTRA_OVERLAY = HERE.parent / "wording_extra_dev_overlay.json"
DEFAULT_EXTRA_QUERIES = HERE.parent / "wording_extra_dev.json"
SPLIT_CHOICES = ("dev", "challenge")
POLARITIES = ("positive", "hard_negative")
EXPECTED_SPLIT_COUNTS = {
    "dev": {"positive": 3, "hard_negative": 9},
    "challenge": {"positive": 6, "hard_negative": 6},
    "extra_dev": {"positive": 0, "hard_negative": 3},
}


def _sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _ids_digest(ids: list[str]) -> str:
    compact = json.dumps(sorted(ids), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return _sha_bytes(compact)


def _challenge_file_hashes(query_path: Path, overlay_path: Path) -> tuple[str, str]:
    """Hash challenge files without parsing or exposing their contents."""
    if os.name == "nt" and (query_path.resolve().drive.upper() != "M:" or overlay_path.resolve().drive.upper() != "M:"):
        raise ValueError("Challenge files must stay on M:")  # drive letters exist only on Windows; the SHA-256 check below is the portable guard
    query_hash = _sha_bytes(query_path.read_bytes())
    overlay_hash = _sha_bytes(overlay_path.read_bytes())
    if (query_hash != AUTHORIZED_CHALLENGE_QUERIES_SHA256
            or overlay_hash != AUTHORIZED_CHALLENGE_OVERLAY_SHA256):
        raise RuntimeError("Challenge dataset or label overlay differs from authorized reserved bytes")
    return query_hash, overlay_hash


def _create_once_marker(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, sort_keys=True)


def _validate_resumable_attempt_state(previous_lock: dict, previous_marker: dict,
                                      attempts_path: Path, arm_marker_paths: list[Path],
                                      resume_paths: list[Path]) -> None:
    if (previous_marker.get("lock_sha256") != api_eval.digest(previous_lock)
            or previous_marker.get("queries_sha256") != previous_lock.get("queries_sha256")):
        raise RuntimeError("Original challenge marker does not match its lock")
    if not attempts_path.is_dir() or any(attempts_path.iterdir()):
        raise RuntimeError("Resume requires the original challenge attempts directory to remain empty")
    if any(path.exists() for path in arm_marker_paths):
        raise RuntimeError("Resume is forbidden after either challenge arm marker exists")
    if any(path.exists() for path in resume_paths):
        raise RuntimeError("Resume artifacts already exist; refusing another campaign migration")


def _resume_source_identity(snapshot: dict) -> dict:
    keys = ("role", "source_root", "head", "source_files", "source_sha256", "configuration", "index",
            "models", "permanent_data_read_only", "logging", "provider_credentials", "api_module",
            "application_modules")
    return {key: snapshot[key] for key in keys}


def _verify_resume_only_delta(previous_lock: dict, current: dict) -> list[str]:
    for role in ("baseline", "candidate"):
        old, new = previous_lock[role], current[role]
        if _resume_source_identity(old) != _resume_source_identity(new):
            raise RuntimeError(f"Resume cannot change frozen {role} application, model, index or configuration")
        old_files, new_files = old["evaluator_files"], new["evaluator_files"]
        changed = {name for name in set(old_files) | set(new_files) if old_files.get(name) != new_files.get(name)}
        if not changed or not changed <= RESUME_EVALUATOR_FILES:
            raise RuntimeError(f"Resume permits verifier-only evaluator edits; changed files: {sorted(changed)}")
        if old["runner_sha256"] != new["runner_sha256"]:
            raise RuntimeError("Resume cannot modify the shared API evaluator runner")
    changed = {name for name in set(previous_lock["candidate"]["evaluator_files"])
               | set(current["candidate"]["evaluator_files"])
               if previous_lock["candidate"]["evaluator_files"].get(name)
               != current["candidate"]["evaluator_files"].get(name)}
    return sorted(changed)


def _marker_path_for_lock(lock: dict) -> Path:
    expected = DEFAULT_RESUME_MARKER if lock.get("resume") else DEFAULT_MARKER
    if Path(lock.get("marker_path", str(DEFAULT_MARKER))).resolve() != expected.resolve():
        raise RuntimeError("Challenge lock selects an unexpected create-once marker path")
    return expected


def _verify_frozen_snapshot(expected: dict, actual: dict, role: str) -> None:
    if actual != expected:
        raise RuntimeError(f"{role} source/evaluator/runtime differs from its frozen snapshot")


def _verify_module_provenance(modules: dict, root: Path, source_files: dict,
                              evaluator_files: dict) -> None:
    """Allow lazy imports only when their origins and bytes match the frozen manifests."""
    root = root.resolve()
    evaluator_root = (EVAL_ROOT / "eval").resolve()
    for name, record in modules.items():
        path = Path(record["path"]).resolve()
        is_evaluator = name == "eval" or name.startswith("eval.")
        expected_root = evaluator_root if is_evaluator else root
        if not path.is_relative_to(expected_root) or not path.is_file():
            raise RuntimeError(f"Unexpected imported module origin for {name}: {path}")
        relative = path.relative_to(expected_root).as_posix()
        manifest_key = f"eval/{relative}" if is_evaluator else relative
        expected_sha = (evaluator_files if is_evaluator else source_files).get(manifest_key)
        if not expected_sha or record.get("sha256") != expected_sha:
            raise RuntimeError(f"Imported module differs from frozen file hash: {name}")


def _challenge_worker_preflight(lock_path: Path | None, query_path: Path, overlay_path: Path,
                                role: str, modes: tuple[str, ...],
                                marker_path: Path | None = None) -> tuple[dict, dict]:
    if lock_path is None or not lock_path.is_file():
        raise RuntimeError("Challenge worker requires a frozen lock")
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    if lock.get("resume"):
        _validate_resume_history(lock, require_unstarted=False)
    if (lock.get("split") != "challenge"
            or lock.get("queries_path") != str(query_path.resolve())
            or lock.get("label_overlay_path") != str(overlay_path.resolve())
            or lock.get("modes") != list(modes)):
        raise RuntimeError("Challenge worker paths or modes differ from the frozen lock")
    query_hash, overlay_hash = _challenge_file_hashes(query_path, overlay_path)
    if (lock.get("queries_sha256") != query_hash
            or lock.get("label_overlay_sha256") != overlay_hash):
        raise RuntimeError("Challenge worker bytes differ from the frozen lock")
    expected_marker = _marker_path_for_lock(lock)
    if marker_path is not None and marker_path.resolve() != expected_marker.resolve():
        raise RuntimeError("Challenge worker marker path differs from its frozen lock")
    if not expected_marker.is_file():
        raise RuntimeError("Challenge worker has no parent create-once marker")
    marker = json.loads(expected_marker.read_text(encoding="utf-8"))
    if marker.get("lock_sha256") != api_eval.digest(lock):
        raise RuntimeError("Challenge worker has no matching parent create-once marker")
    expected = lock.get(role)
    if not isinstance(expected, dict):
        raise RuntimeError("Challenge lock has no frozen snapshot for this arm")
    return lock, expected


def _read_queries(path: Path, overlay_path: Path, split: str) -> tuple[str, str, list[dict], list[dict]]:
    """Read only the caller-selected dataset and validate labels fail-closed."""
    raw = path.read_bytes()
    payload = json.loads(raw)
    overlay_raw = overlay_path.read_bytes()
    if split == "extra_dev" and (
            _sha_bytes(raw) != AUTHORIZED_EXTRA_DEV_QUERIES_SHA256
            or _sha_bytes(overlay_raw) != AUTHORIZED_EXTRA_DEV_OVERLAY_SHA256):
        raise ValueError("Extra development files differ from their authorized source-informed artifacts")
    overlay = json.loads(overlay_raw)
    if not isinstance(overlay, dict) or overlay.get("schema_version") != 1:
        raise ValueError("Wording label overlay must have schema_version 1")
    quarantined = overlay.get("quarantined")
    if not isinstance(quarantined, dict) or any(
            not isinstance(key, str) or not isinstance(reason, str) or not reason.strip()
            for key, reason in quarantined.items()):
        raise ValueError(f"Wording label overlay has invalid {split} query IDs or reasons")
    rows = payload.get("queries") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("Wording dataset must contain a nonempty queries list")
    from eval.prepare_cohort import published_references
    references = published_references()
    seen_ids, seen_text, result, exclusions = set(), set(), [], []
    for query in rows:
        if not isinstance(query, dict):
            raise ValueError("Every wording query must be an object")
        required = ("id", "anchor_id", "mechanism", "polarity", "group_id", "split", "clause_type",
                    "text", "expected_reference_clause_ids", "forbidden_case_keys",
                    "irrelevant_case_keys", "source_url", "basis")
        if any(key not in query for key in required):
            raise ValueError("Wording query is missing required fields")
        query_split = "dev" if query["split"] == "development" else query["split"]
        requested_data_split = "dev" if split == "extra_dev" else split
        if query_split != requested_data_split:
            raise ValueError(f"Query {query['id']} is assigned to the wrong split")
        if query["polarity"] not in POLARITIES:
            raise ValueError(f"Query {query['id']} has an unknown polarity")
        for key in ("id", "anchor_id", "mechanism", "group_id", "clause_type", "text", "source_url", "basis"):
            if not isinstance(query[key], str) or not query[key].strip():
                raise ValueError(f"Query {query['id']} has an empty or non-string {key}")
        if query["id"] in seen_ids or query["text"].strip() in seen_text:
            raise ValueError("Wording query IDs and exact texts must be unique within a dataset")
        seen_ids.add(query["id"])
        seen_text.add(query["text"].strip())
        refs = query["expected_reference_clause_ids"]
        forbidden, irrelevant = query["forbidden_case_keys"], query["irrelevant_case_keys"]
        if (not isinstance(refs, dict) or any(
                not isinstance(case, str) or not case or not isinstance(ids, list) or not ids
                or any(type(cid) is not int or cid <= 0 for cid in ids) or len(ids) != len(set(ids))
                for case, ids in refs.items())):
            raise ValueError(f"Query {query['id']} has invalid expected case/reference IDs")
        if (not isinstance(forbidden, list) or not isinstance(irrelevant, list)
                or any(not isinstance(key, str) or not key for key in forbidden + irrelevant)
                or len(forbidden) != len(set(forbidden)) or len(irrelevant) != len(set(irrelevant))
                or not set(irrelevant) <= set(forbidden)
                or set(refs) & set(forbidden)):
            raise ValueError(f"Query {query['id']} has invalid forbidden/irrelevant labels")
        if query["polarity"] == "positive" and not refs:
            raise ValueError(f"Positive query {query['id']} requires reviewed reference clauses")
        if query["polarity"] == "hard_negative" and (refs or not forbidden):
            raise ValueError(f"Hard negative {query['id']} requires only a reviewed rejection")
        if query["polarity"] == "positive" and irrelevant:
            raise ValueError(f"Positive query {query['id']} cannot mark its expected case irrelevant")
        if query["id"] not in quarantined:
            for case_key, clause_ids in refs.items():
                for clause_id in clause_ids:
                    evidence = references.get((case_key, clause_id))
                    if evidence is None or evidence["required_source_url"] != query["source_url"]:
                        raise ValueError(f"Query {query['id']} references an unreviewed case/clause/source")
            for case_key in forbidden:
                evidence_rows = [evidence for (key, _), evidence in references.items() if key == case_key]
                if not evidence_rows or not any(query["source_url"] in item["source_urls"] for item in evidence_rows):
                    raise ValueError(f"Query {query['id']} cites no reviewed source for forbidden case {case_key}")
        example = {
            "id": query["id"], "task": "precedent_retrieval", "subtask": "wording_retrieval",
            "group_id": query["group_id"], "evaluation_lane": "supplemental_wording_retrieval",
            "split": split, "mechanism": query["mechanism"], "polarity": query["polarity"],
            "provenance": "constructed_from_reviewed_mechanism",
            "label_status": "constructed_dependent_check",
            "source_ref": {"anchor_id": query["anchor_id"], "source_url": query["source_url"]},
            "source_hash": _sha_bytes(query["text"].encode("utf-8")),
            "input": {"text": query["text"]},
            "expected": {
                "clause_type": query["clause_type"],
                "expected_case_keys": sorted(refs),
                "expected_reference_clause_ids": refs,
                "forbidden_case_keys": forbidden,
                "irrelevant_case_keys": irrelevant,
                "relationship": "analogous_different_agreement",
            },
        }
        if query["id"] in quarantined:
            exclusions.append({"id": query["id"], "group_id": query["group_id"],
                               "mechanism": query["mechanism"], "polarity": query["polarity"],
                               "label_status": "quarantined", "charged_semantic_example": True,
                               "reason": quarantined[query["id"]]})
        else:
            result.append(example)
    expected_rows = {"dev": 12, "challenge": 12, "extra_dev": 3}[split]
    if len(seen_ids) != expected_rows:
        raise ValueError(f"The {split} wording allocation is fixed at {expected_rows} semantic examples")
    if split == "challenge" and _ids_digest(list(seen_ids)) != AUTHORIZED_CHALLENGE_IDS_SHA256:
        raise ValueError("Challenge query IDs differ from the authorized reserved set")
    expected_polarities = EXPECTED_SPLIT_COUNTS[split]
    raw_polarities = {polarity: sum(query["polarity"] == polarity for query in rows) for polarity in POLARITIES}
    if raw_polarities != expected_polarities:
        raise ValueError(f"The {split} polarity allocation must be {expected_polarities}")
    per_mechanism = {}
    for query in rows:
        counts = per_mechanism.setdefault(query["mechanism"],
                                          {"positive": 0, "hard_negative": 0, "groups": set()})
        counts[query["polarity"]] += 1
        counts["groups"].add(query["group_id"])
    expected_each = {"dev": {"positive": 1, "hard_negative": 3},
                     "challenge": {"positive": 2, "hard_negative": 2},
                     "extra_dev": {"positive": 0, "hard_negative": 3}}[split]
    expected_mechanisms = 1 if split == "extra_dev" else 3
    if (len(per_mechanism) != expected_mechanisms
            or any(len(counts["groups"]) != 1 for counts in per_mechanism.values())
            or any({polarity: counts[polarity] for polarity in POLARITIES} != expected_each
                   for counts in per_mechanism.values())):
        raise ValueError(f"Each {split} mechanism must use polarity counts {expected_each}")
    if set(quarantined) - seen_ids:
        raise ValueError("Label overlay references query IDs outside this selected split")
    if not result:
        raise ValueError("All wording queries were quarantined; no evaluation remains")
    return _sha_bytes(raw), _sha_bytes(overlay_raw), result, exclusions


def _source_head(root: Path) -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()


def _assert_role(root: Path, role: str) -> str:
    root = root.resolve()
    if root.drive.upper() != "M:":
        raise ValueError("Source trees must stay on M:")
    head = _source_head(root)
    if role == "baseline":
        if head != LOCKED_BASELINE:
            raise RuntimeError(f"Baseline must be the locked candidate {LOCKED_BASELINE}; got {head}")
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=all", "--", *api_eval.APPLICATION_PATHS],
            cwd=root, text=True,
        ).strip()
        if dirty:
            raise RuntimeError("Locked baseline application tree must be clean")
    elif role != "candidate":
        raise ValueError("Source role must be baseline or candidate")
    return head


def _assert_clean_application(root: Path) -> None:
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all", "--", *api_eval.APPLICATION_PATHS],
        cwd=root, text=True,
    ).strip()
    if dirty:
        raise RuntimeError("Challenge freeze requires a clean candidate application tree")


def _snapshot(root: Path, role: str) -> dict:
    """Capture source and shared-runtime provenance inside a process bound to one source tree."""
    root = root.resolve()
    head = _assert_role(root, role)
    api_eval.configure(root)
    api_eval._pin_evaluator_package()
    from api import main
    from eval.scoring import score_example
    if not callable(score_example):
        raise RuntimeError("The conservative evaluator scorer did not load")

    if not Path(main.__file__).resolve().is_relative_to(root):
        raise RuntimeError(f"API module came from the wrong tree: {main.__file__}")
    conn = api_eval.isolated_connection()
    try:
        if conn.execute("SHOW transaction_read_only").fetchone()[0] != "on":
            raise RuntimeError("Permanent database transactions are not read-only")
        index = api_eval.index_fingerprint(conn)
        source = api_eval.source_files(root)
        evaluator = api_eval.evaluator_fingerprint()
        models = api_eval.model_fingerprints(root)
        if models.get("encoder_backend") == "missing" or not models.get("files"):
            raise RuntimeError("Required installed local encoder/embedder files are missing")
        provenance = {
            "role": role,
            "source_root": str(root),
            "head": head,
            "source_files": source,
            "source_sha256": api_eval.digest(source),
            "configuration": api_eval.SETTINGS,
            "index": index,
            "models": models,
            "runner_sha256": evaluator["runner_sha256"],
            "evaluator_files": evaluator["files"],
            "evaluator_sha256": evaluator["sha256"],
            "permanent_data_read_only": True,
            "logging": "connection-local temporary tables",
            "provider_credentials": "removed",
            "api_module": str(Path(main.__file__).resolve()),
            "application_modules": api_eval.imported_module_fingerprints(root),
        }
        return provenance
    finally:
        conn.close()


def _worker(root: Path, role: str, split: str, queries_path: Path, overlay_path: Path,
            modes: tuple[str, ...], expected_snapshot: dict | None = None,
            challenge_lock: dict | None = None, progress_stream=None) -> dict:
    """Run one arm in its own process; the caller must validate locks before dispatch."""
    root = root.resolve()
    initial_snapshot = _snapshot(root, role)
    if expected_snapshot is not None:
        _verify_frozen_snapshot(expected_snapshot, initial_snapshot, role)
    if split == "challenge":
        if challenge_lock is None:
            raise RuntimeError("Challenge worker requires the frozen lock")
        arm_marker = ARM_MARKER_BASE / f"challenge-{role}.started"
        _create_once_marker(arm_marker, {"lock_sha256": api_eval.digest(challenge_lock)})
    query_sha, overlay_sha, examples, exclusions = _read_queries(queries_path, overlay_path, split)
    if split == "challenge" and (
            query_sha != challenge_lock.get("queries_sha256")
            or overlay_sha != challenge_lock.get("label_overlay_sha256")):
        raise RuntimeError("Challenge bytes changed after worker preflight and before parsing")
    head = _assert_role(root, role)
    api_eval.configure(root)
    api_eval._pin_evaluator_package()
    from fastapi.testclient import TestClient
    from api import main
    from api.repo import PgRepo
    from eval.scoring import score_example

    if not Path(main.__file__).resolve().is_relative_to(root):
        raise RuntimeError(f"API module came from the wrong tree: {main.__file__}")
    source = api_eval.source_files(root)
    evaluator = api_eval.evaluator_fingerprint()
    models = api_eval.model_fingerprints(root)
    if models.get("encoder_backend") == "missing" or not models.get("files"):
        raise RuntimeError("Required installed local encoder/embedder files are missing")
    conn = api_eval.isolated_connection()
    index_before = api_eval.index_fingerprint(conn)
    if conn.execute("SHOW transaction_read_only").fetchone()[0] != "on":
        conn.close()
        raise RuntimeError("Permanent database transactions are not read-only")
    provenance = {
        "role": role, "source_root": str(root), "head": head, "source_files": source,
        "source_sha256": api_eval.digest(source), "configuration": api_eval.SETTINGS,
        "index": index_before, "models": models,
        "runner_sha256": evaluator["runner_sha256"], "evaluator_files": evaluator["files"],
        "evaluator_sha256": evaluator["sha256"], "permanent_data_read_only": True,
        "logging": "connection-local temporary tables", "provider_credentials": "removed",
        "api_module": str(Path(main.__file__).resolve()),
        "application_modules": api_eval.imported_module_fingerprints(root),
    }
    _verify_module_provenance(provenance["application_modules"], root, source, evaluator["files"])
    if progress_stream:
        progress_stream.write(json.dumps({"type": "start", "tag": role, "split": split,
                                         "queries_sha256": query_sha,
                                         "label_overlay_sha256": overlay_sha,
                                         "provenance": provenance}, default=str) + "\n")
        progress_stream.flush()
    requests = []
    shared_embedder = shared_encoder = None
    try:
        if _provenance_core(provenance) != _provenance_core(initial_snapshot):
            raise RuntimeError("Source/evaluator/runtime drifted before the first API request")
        for mode in modes:
            repo = PgRepo(conn, embedder=False if mode != "embedding" else shared_embedder)
            if mode == "keyword":
                repo._encoder = False
            elif shared_encoder is not None:
                repo._encoder = shared_encoder
            main._repo = repo
            with TestClient(main.app, raise_server_exceptions=False) as client:
                for example in examples:
                    for endpoint in api_eval.endpoints_for(example):
                        result = api_eval.api_request(client, conn, example, endpoint)
                        body = result["response"]
                        if endpoint == "/analyze":
                            output = api_eval.normalize_analyze(body, result["trace"])
                        else:
                            output = dict(body) if isinstance(body, dict) else body
                            if endpoint == "/score" and isinstance(output, dict):
                                clauses = result["trace"].get("clauses", []) if isinstance(result["trace"], dict) else []
                                first = next((item for item in clauses if isinstance(item, dict)
                                              and item.get("position") == 0), {})
                                outcome = first.get("outcome") if isinstance(first.get("outcome"), dict) else {}
                                output["abstain_reason"] = outcome.get("abstain_reason")
                        score = score_example(example, output, allow_repeated_cases=endpoint == "/analyze")
                        if result["http_status"] != 200:
                            score["passed"] = False
                            score.setdefault("critical_errors", []).append("http_failure")
                        requests.append({
                            "id": example["id"], "group_id": example["group_id"],
                            "mechanism": example["mechanism"], "polarity": example["polarity"],
                            "task": example["task"], "lane": example["evaluation_lane"],
                            "mode": mode, "endpoint": endpoint,
                            "request": {"method": "POST", "endpoint": endpoint,
                                        "json": {"text": example["input"]["text"]}},
                            "first_request_in_mode": not any(row["mode"] == mode for row in requests),
                            "expected": example["expected"], "score": score, **result,
                        })
                        if progress_stream:
                            progress_stream.write(json.dumps({"type": "request", "request": requests[-1]},
                                                             default=str) + "\n")
                            progress_stream.flush()
            if mode == "embedding" and not repo._embedder:
                raise RuntimeError("Embedding mode did not load the required local model")
            if mode != "keyword" and not repo._encoder:
                raise RuntimeError("Required local classifier did not load")
            shared_embedder = repo._embedder if mode == "embedding" else shared_embedder
            shared_encoder = repo._encoder if mode != "keyword" else shared_encoder
        provenance["permanent_index_unchanged"] = api_eval.index_fingerprint(conn) == index_before
        if not provenance["permanent_index_unchanged"]:
            raise RuntimeError("Permanent index changed during wording evaluation")
        provenance["temporary_trace_rows"] = conn.execute("SELECT count(*) FROM run_trace").fetchone()[0]
        provenance["loaded_modules"] = api_eval.imported_module_fingerprints(root)
        _verify_module_provenance(provenance["loaded_modules"], root,
                                  provenance["source_files"], provenance["evaluator_files"])
        if (api_eval.source_files(root) != provenance["source_files"]
                or api_eval.evaluator_fingerprint()["files"] != provenance["evaluator_files"]):
            raise RuntimeError("Application or evaluator files changed during wording evaluation")
    finally:
        conn.close()
    result = {"tag": role, "split": split, "queries_sha256": query_sha,
            "label_overlay_sha256": overlay_sha, "charged_rows": len(examples) + len(exclusions),
            "evaluated_rows": len(examples), "exclusions": exclusions,
            "provenance": provenance, "requests": requests}
    if progress_stream:
        progress_stream.write(json.dumps({"type": "complete", "requests": len(requests),
                                         "permanent_index_unchanged": provenance["permanent_index_unchanged"],
                                         "temporary_trace_rows": provenance["temporary_trace_rows"]}) + "\n")
        progress_stream.flush()
    return result


def _subprocess_json(arguments: list[str]) -> dict:
    completed = subprocess.run([sys.executable, str(HERE), *arguments], check=True,
                               capture_output=True, text=True)
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Wording worker emitted invalid JSON: {completed.stdout[-1200:]}") from exc


def _snapshot_subprocess(root: Path, role: str) -> dict:
    return _subprocess_json(["--snapshot", "--source-root", str(root), "--role", role])


def _comparable_provenance(provenance: dict) -> dict:
    return {key: provenance[key] for key in (
        "configuration", "index", "models", "runner_sha256", "evaluator_files", "evaluator_sha256",
        "permanent_data_read_only", "logging", "provider_credentials",
    )}


def _lock_record(baseline: dict, candidate: dict, query_path: Path, overlay_path: Path,
                 modes: tuple[str, ...]) -> dict:
    query_hash, overlay_hash = _challenge_file_hashes(query_path, overlay_path)
    if _comparable_provenance(baseline) != _comparable_provenance(candidate):
        raise RuntimeError("Baseline and candidate do not share configuration, models, index and evaluator")
    return {
        "schema_version": 1,
        "split": "challenge",
        "baseline": baseline,
        "candidate": candidate,
        "queries_path": str(query_path.resolve()),
        "queries_sha256": query_hash,
        "label_overlay_path": str(overlay_path.resolve()),
        "label_overlay_sha256": overlay_hash,
        "modes": list(modes),
        "endpoints": ["/score", "/analyze"],
        "challenge_status": "unopened-content-hash-only",
        "marker_path": str(DEFAULT_MARKER.resolve()),
    }


def freeze_challenge(args) -> None:
    baseline_root, candidate_root = Path(args.baseline_root), Path(args.candidate_root)
    modes = api_eval.parse_modes(args.modes)
    if modes != api_eval.DEFAULT_MODES:
        raise ValueError(f"Challenge lock requires fixed modes: {', '.join(api_eval.DEFAULT_MODES)}")
    query_path = Path(args.queries)
    if not query_path.is_file():
        raise FileNotFoundError(query_path)
    if not args.overlay or not Path(args.overlay).is_file():
        raise FileNotFoundError("Challenge freeze requires an existing reserved overlay")
    if (query_path.resolve().drive.upper() != "M:" or Path(args.overlay).resolve().drive.upper() != "M:"):
        raise ValueError("Challenge files must stay on M:")
    lock_path = Path(args.lock).resolve()
    if lock_path.drive.upper() != "M:":
        raise ValueError("Challenge lock must stay on M:")
    _assert_clean_application(Path(args.candidate_root).resolve())
    baseline = _snapshot_subprocess(baseline_root, "baseline")
    candidate = _snapshot_subprocess(candidate_root, "candidate")
    record = _lock_record(baseline, candidate, query_path, Path(args.overlay), modes)
    if (_snapshot_subprocess(baseline_root, "baseline") != baseline
            or _snapshot_subprocess(candidate_root, "candidate") != candidate):
        raise RuntimeError("Source, evaluator, models or index changed while freezing challenge")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"lock": str(lock_path.resolve()), "queries_sha256": record["queries_sha256"],
                      "challenge_content": "not parsed"}, sort_keys=True))


def freeze_challenge_resume(args) -> None:
    baseline_root, candidate_root = Path(args.baseline_root), Path(args.candidate_root)
    previous_lock_path = Path(args.resume_preflight).resolve()
    lock_path = Path(args.lock).resolve()
    query_path, overlay_path = Path(args.queries).resolve(), Path(args.overlay).resolve()
    modes = api_eval.parse_modes(args.modes)
    if modes != api_eval.DEFAULT_MODES:
        raise ValueError("Resumed challenge requires the original fixed modes")
    if previous_lock_path != DEFAULT_PREVIOUS_LOCK.resolve() or lock_path != DEFAULT_REPAIRED_LOCK.resolve():
        raise ValueError("Resume must preserve the original lock and write challenge-lock-repaired.json")
    if (query_path.drive.upper() != "M:" or overlay_path.drive.upper() != "M:"
            or lock_path.drive.upper() != "M:"):
        raise ValueError("Challenge resume artifacts must stay on M:")
    if not query_path.is_file() or not overlay_path.is_file():
        raise FileNotFoundError("Challenge resume requires the original authorized dataset and overlay")
    _assert_clean_application(candidate_root.resolve())
    previous_lock_bytes = previous_lock_path.read_bytes()
    previous_lock = json.loads(previous_lock_bytes)
    previous_marker_path = DEFAULT_MARKER
    previous_marker_bytes = previous_marker_path.read_bytes()
    previous_marker = json.loads(previous_marker_bytes)
    arm_markers = [ARM_MARKER_BASE / "challenge-baseline.started",
                   ARM_MARKER_BASE / "challenge-candidate.started"]
    _validate_resumable_attempt_state(
        previous_lock, previous_marker, DEFAULT_CHALLENGE_ATTEMPTS, arm_markers,
        [DEFAULT_RESUME_HISTORY, DEFAULT_RESUME_MARKER, lock_path],
    )
    if previous_lock.get("queries_path") != str(query_path) or previous_lock.get("label_overlay_path") != str(overlay_path):
        raise RuntimeError("Resume dataset paths must match the original challenge lock")
    if previous_lock.get("modes") != list(modes) or previous_lock.get("endpoints") != ["/score", "/analyze"]:
        raise RuntimeError("Resume request plan must match the original challenge lock")
    query_hash, overlay_hash = _challenge_file_hashes(query_path, overlay_path)
    if (previous_lock.get("queries_sha256") != query_hash
            or previous_lock.get("label_overlay_sha256") != overlay_hash):
        raise RuntimeError("Resume challenge bytes differ from the original approved lock")
    if Path(previous_lock.get("marker_path", str(DEFAULT_MARKER))).resolve() != DEFAULT_MARKER.resolve():
        raise RuntimeError("Original lock does not use the preserved original marker")

    baseline = _snapshot_subprocess(baseline_root, "baseline")
    candidate = _snapshot_subprocess(candidate_root, "candidate")
    current = _lock_record(baseline, candidate, query_path, overlay_path, modes)
    changed_files = _verify_resume_only_delta(previous_lock, current)
    if (_snapshot_subprocess(baseline_root, "baseline") != baseline
            or _snapshot_subprocess(candidate_root, "candidate") != candidate):
        raise RuntimeError("Application, model, index or evaluator changed during resume preflight")

    history = {
        "schema_version": 1,
        "event": "verifier-only resume after pre-request ID-digest failure",
        "challenge_requests_previously_sent": 0,
        "previous_lock_path": str(previous_lock_path),
        "previous_lock_sha256": _sha_bytes(previous_lock_bytes),
        "previous_marker_path": str(previous_marker_path.resolve()),
        "previous_marker_sha256": _sha_bytes(previous_marker_bytes),
        "previous_marker": previous_marker,
        "previous_attempts_path": str(DEFAULT_CHALLENGE_ATTEMPTS.resolve()),
        "previous_attempts_empty": True,
        "previous_arm_markers_absent": True,
        "preserved_candidate_head": candidate["head"],
        "preserved_candidate_source_sha256": candidate["source_sha256"],
        "previous_evaluator_sha256": previous_lock["candidate"]["evaluator_sha256"],
        "repaired_evaluator_sha256": candidate["evaluator_sha256"],
        "changed_evaluator_files": changed_files,
        "dataset_sha256": query_hash,
        "overlay_sha256": overlay_hash,
    }
    history_bytes = (json.dumps(history, indent=2, sort_keys=True) + "\n").encode("utf-8")
    record = {
        **current,
        "challenge_status": "single-resume-after-zero-request-verifier-failure",
        "marker_path": str(DEFAULT_RESUME_MARKER.resolve()),
        "resume": {
            "kind": "verifier-only-preflight-resume",
            "history_path": str(DEFAULT_RESUME_HISTORY.resolve()),
            "history_sha256": _sha_bytes(history_bytes),
            "previous_lock_path": str(previous_lock_path),
            "previous_lock_sha256": history["previous_lock_sha256"],
            "previous_marker_path": str(previous_marker_path.resolve()),
            "previous_marker_sha256": history["previous_marker_sha256"],
            "previous_attempts_path": str(DEFAULT_CHALLENGE_ATTEMPTS.resolve()),
            "marker_path": str(DEFAULT_RESUME_MARKER.resolve()),
            "changed_evaluator_files": changed_files,
        },
    }
    with DEFAULT_RESUME_HISTORY.open("xb") as stream:
        stream.write(history_bytes)
    with lock_path.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"lock": str(lock_path), "history": str(DEFAULT_RESUME_HISTORY.resolve()),
                      "queries_sha256": query_hash, "overlay_sha256": overlay_hash,
                      "challenge_content": "hash-only; not parsed"}, sort_keys=True))


def _validate_resume_history(lock: dict, *, require_unstarted: bool) -> None:
    resume = lock.get("resume")
    if not isinstance(resume, dict) or resume.get("kind") != "verifier-only-preflight-resume":
        raise RuntimeError("Invalid resumed challenge lock")
    if (Path(resume.get("history_path", "")).resolve() != DEFAULT_RESUME_HISTORY.resolve()
            or Path(resume.get("previous_lock_path", "")).resolve() != DEFAULT_PREVIOUS_LOCK.resolve()
            or Path(resume.get("previous_marker_path", "")).resolve() != DEFAULT_MARKER.resolve()
            or Path(resume.get("previous_attempts_path", "")).resolve() != DEFAULT_CHALLENGE_ATTEMPTS.resolve()
            or Path(resume.get("marker_path", "")).resolve() != DEFAULT_RESUME_MARKER.resolve()):
        raise RuntimeError("Resume lock references unexpected custody paths")
    previous_lock_bytes = DEFAULT_PREVIOUS_LOCK.read_bytes()
    previous_lock = json.loads(previous_lock_bytes)
    if _sha_bytes(previous_lock_bytes) != resume.get("previous_lock_sha256"):
        raise RuntimeError("Original challenge lock changed after resume approval")
    previous_marker_bytes = DEFAULT_MARKER.read_bytes()
    previous_marker = json.loads(previous_marker_bytes)
    if _sha_bytes(previous_marker_bytes) != resume.get("previous_marker_sha256"):
        raise RuntimeError("Original challenge marker changed after resume approval")
    if (previous_marker.get("lock_sha256") != api_eval.digest(previous_lock)
            or previous_marker.get("queries_sha256") != previous_lock.get("queries_sha256")):
        raise RuntimeError("Original challenge marker no longer matches its lock")
    if (previous_lock.get("queries_sha256") != AUTHORIZED_CHALLENGE_QUERIES_SHA256
            or previous_lock.get("label_overlay_sha256") != AUTHORIZED_CHALLENGE_OVERLAY_SHA256):
        raise RuntimeError("Original challenge lock is not for the authorized reserved bytes")
    history_bytes = DEFAULT_RESUME_HISTORY.read_bytes()
    if _sha_bytes(history_bytes) != resume.get("history_sha256"):
        raise RuntimeError("Resume history artifact changed")
    history = json.loads(history_bytes)
    if (history.get("previous_lock_sha256") != resume.get("previous_lock_sha256")
            or history.get("previous_marker_sha256") != resume.get("previous_marker_sha256")
            or history.get("previous_marker") != previous_marker
            or history.get("challenge_requests_previously_sent") != 0
            or history.get("previous_attempts_empty") is not True
            or history.get("previous_arm_markers_absent") is not True):
        raise RuntimeError("Resume history does not preserve the verified zero-request preflight state")
    if DEFAULT_CHALLENGE_ATTEMPTS.exists() and any(DEFAULT_CHALLENGE_ATTEMPTS.iterdir()):
        raise RuntimeError("Original challenge attempts appeared after resume preflight")
    arm_markers = [ARM_MARKER_BASE / "challenge-baseline.started",
                   ARM_MARKER_BASE / "challenge-candidate.started"]
    if require_unstarted and any(path.exists() for path in arm_markers):
        raise RuntimeError("Resume is forbidden after either challenge arm marker exists")
    changed_files = _verify_resume_only_delta(previous_lock, lock)
    if changed_files != resume.get("changed_evaluator_files"):
        raise RuntimeError("Evaluator changes differ from the recorded verifier-only repair")
    if (history.get("changed_evaluator_files") != changed_files
            or history.get("previous_evaluator_sha256") != previous_lock["candidate"]["evaluator_sha256"]
            or history.get("repaired_evaluator_sha256") != lock["candidate"]["evaluator_sha256"]
            or history.get("dataset_sha256") != previous_lock.get("queries_sha256")
            or history.get("overlay_sha256") != previous_lock.get("label_overlay_sha256")
            or history.get("preserved_candidate_head") != lock["candidate"]["head"]
            or history.get("preserved_candidate_source_sha256") != lock["candidate"]["source_sha256"]):
        raise RuntimeError("Resume history does not match the repaired lock fingerprints")
    marker_path = _marker_path_for_lock(lock)
    if require_unstarted:
        if marker_path.exists():
            raise RuntimeError("The one-time resumed challenge marker already exists")
    else:
        marker = json.loads(marker_path.read_text(encoding="utf-8"))
        if (marker.get("lock_sha256") != api_eval.digest(lock)
                or marker.get("queries_sha256") != lock.get("queries_sha256")):
            raise RuntimeError("Resumed challenge marker does not match the repaired lock")


def _validate_challenge_lock(args, baseline: dict, candidate: dict, modes: tuple[str, ...]) -> dict:
    query_path = Path(args.queries)
    lock_path = Path(args.lock)
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    current = _lock_record(baseline, candidate, query_path, Path(args.overlay), modes)
    if lock.get("resume"):
        _validate_resume_history(lock, require_unstarted=True)
        current["challenge_status"] = lock["challenge_status"]
        current["marker_path"] = str(DEFAULT_RESUME_MARKER.resolve())
        current["resume"] = lock["resume"]
    if lock != current:
        raise RuntimeError("Challenge freeze lock mismatch; no challenge queries were parsed or submitted")
    return lock


def _flatten(arm: dict) -> dict[tuple[str, str, str], dict]:
    rows = {(row["id"], row["mode"], row["endpoint"]): row for row in arm["requests"]}
    if len(rows) != len(arm["requests"]):
        raise RuntimeError("Duplicate request identity in arm output")
    return rows


def _row_metrics(rows: list[dict]) -> dict:
    positive = [row for row in rows if row["polarity"] == "positive"]
    negative = [row for row in rows if row["polarity"] == "hard_negative"]

    def exact_positive(row):
        score = row["score"]
        return (not score.get("missing_case_keys") and not score.get("wrong_reference_case_keys")
                and set(score.get("relevant_case_keys", [])) == set(row["expected"]["expected_case_keys"]))

    def safe_negative(row):
        score = row["score"]
        return score.get("passed") is True

    return {
        "requests": len(rows),
        "positive_queries": len(positive),
        "positive_exact_reference_hits": sum(exact_positive(row) for row in positive),
        "hard_negative_queries": len(negative),
        "hard_negative_safe": sum(safe_negative(row) for row in negative),
        "conservative_full_passes": sum(row["score"].get("passed") is True for row in rows),
        "unjudged_case_returns": sum(len(row["score"].get("unjudged_case_keys", [])) for row in rows),
        "missing_expected_cases": sum(len(row["score"].get("missing_case_keys", [])) for row in rows),
        "wrong_reference_cases": sum(len(row["score"].get("wrong_reference_case_keys", [])) for row in rows),
        "forbidden_returns": sum(len(row["score"].get("forbidden_case_keys", [])) for row in rows),
        "irrelevant_returns": sum(len(row["score"].get("irrelevant_case_keys", [])) for row in rows),
        "critical_error_rows": sum(bool(row["score"].get("critical_errors")) for row in rows),
    }


def _summarize(baseline: dict, candidate: dict) -> dict:
    base, cand = _flatten(baseline), _flatten(candidate)
    if set(base) != set(cand):
        raise RuntimeError("Baseline and candidate request plans differ")
    paired = []
    for key in sorted(base):
        before, after = base[key], cand[key]
        if (before["group_id"], before["mechanism"], before["polarity"], before["expected"]) != (
                after["group_id"], after["mechanism"], after["polarity"], after["expected"]):
            raise RuntimeError(f"Paired query labels differ for {key}")
        paired.append({
            "id": key[0], "group_id": before["group_id"], "mechanism": before["mechanism"],
            "polarity": before["polarity"], "mode": key[1], "endpoint": key[2],
            "baseline_request_ms": before["request_ms"], "candidate_request_ms": after["request_ms"],
            "request_ms_delta": round(after["request_ms"] - before["request_ms"], 3),
            "baseline_full_pass": before["score"].get("passed") is True,
            "candidate_full_pass": after["score"].get("passed") is True,
        })
    groups = {}
    for arm_name, arm in (("baseline", baseline), ("candidate", candidate)):
        by_group = {}
        for row in arm["requests"]:
            by_group.setdefault((row["mechanism"], row["polarity"], row["mode"], row["endpoint"]), []).append(row)
        groups[arm_name] = {"/".join(key): _row_metrics(value) for key, value in sorted(by_group.items())}
    return {"metrics_by_mechanism_polarity_mode_endpoint": groups, "paired_requests": paired}


def _provenance_core(provenance: dict) -> dict:
    fields = ("role", "source_root", "head", "source_files", "source_sha256", "configuration", "index",
              "models", "runner_sha256", "evaluator_files", "evaluator_sha256", "permanent_data_read_only",
              "logging", "provider_credentials", "api_module", "application_modules")
    return {key: provenance[key] for key in fields}


def run(args) -> None:
    modes = api_eval.parse_modes(args.modes)
    if modes != api_eval.DEFAULT_MODES:
        raise ValueError(f"Paired wording evaluation requires fixed modes: {', '.join(api_eval.DEFAULT_MODES)}")
    baseline_root, candidate_root = Path(args.baseline_root), Path(args.candidate_root)
    baseline_snapshot = _snapshot_subprocess(baseline_root, "baseline")
    candidate_snapshot = _snapshot_subprocess(candidate_root, "candidate")
    if _comparable_provenance(baseline_snapshot) != _comparable_provenance(candidate_snapshot):
        raise RuntimeError("Baseline and candidate do not share configuration, models, index and evaluator")
    split = args.split
    if split == "challenge" and not args.overlay:
        raise ValueError("Challenge evaluation requires an explicit reserved --overlay path")
    overlay_default = DEFAULT_EXTRA_OVERLAY if split == "extra_dev" else DEFAULT_OVERLAY
    overlay_path = Path(args.overlay) if args.overlay else overlay_default
    if (Path(args.queries).resolve().drive.upper() != "M:"
            or overlay_path.resolve().drive.upper() != "M:"):
        raise ValueError("Wording datasets and overlays must stay on M:")
    if split == "challenge":
        lock = _validate_challenge_lock(args, baseline_snapshot, candidate_snapshot, modes)
    else:
        lock = None
    output = Path(args.output).resolve()
    if output.drive.upper() != "M:":
        raise ValueError("Wording evaluation outputs must stay on M:")
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    attempts = output.parent / f"{output.stem}-attempts"
    attempts.mkdir(exist_ok=False)
    preflight_path = attempts / "preflight.json"
    if split != "challenge":
        with preflight_path.open("x", encoding="utf-8") as stream:
            json.dump({"baseline": baseline_snapshot, "candidate": candidate_snapshot}, stream,
                      indent=2, sort_keys=True, default=str)
    else:
        preflight_path = Path(args.lock).resolve()
    if split == "challenge":
        marker = _marker_path_for_lock(lock)
        payload = {"lock_sha256": api_eval.digest(lock), "queries_sha256": lock["queries_sha256"]}
        if lock.get("resume"):
            payload["previous_lock_sha256"] = lock["resume"]["previous_lock_sha256"]
        _create_once_marker(marker, payload)
    # The lock and one-time marker are established before challenge bytes are parsed.
    query_sha, overlay_sha, examples, exclusions = _read_queries(
        Path(args.queries), overlay_path, split)
    if split == "challenge" and (query_sha != lock["queries_sha256"]
                                  or overlay_sha != lock["label_overlay_sha256"]):
        raise RuntimeError("Challenge dataset bytes changed after lock acceptance")
    arm_results = {}
    for role, root in (("baseline", baseline_root), ("candidate", candidate_root)):
        arm_path = attempts / f"{role}.json"
        progress_path = attempts / f"{role}.jsonl"
        command = [sys.executable, str(HERE), "--worker", "--source-root", str(root),
                   "--role", role, "--split", split, "--queries", str(Path(args.queries).resolve()),
                   "--overlay", str(overlay_path.resolve()), "--preflight", str(preflight_path),
                   "--output", str(arm_path), "--progress", str(progress_path),
                   "--modes", ",".join(modes)]
        if split == "challenge":
            command.extend(["--lock", str(Path(args.lock).resolve())])
        subprocess.run(command, check=True)
        arm_results[role] = json.loads(arm_path.read_text(encoding="utf-8"))
    baseline, candidate = arm_results["baseline"], arm_results["candidate"]
    if (baseline["queries_sha256"] != query_sha or candidate["queries_sha256"] != query_sha
            or baseline["label_overlay_sha256"] != overlay_sha
            or candidate["label_overlay_sha256"] != overlay_sha):
        raise RuntimeError("Worker dataset fingerprint changed")
    if _comparable_provenance(baseline["provenance"]) != _comparable_provenance(candidate["provenance"]):
        raise RuntimeError("Arm provenance diverged during paired evaluation")
    if (_provenance_core(baseline["provenance"]) != _provenance_core(baseline_snapshot)
            or _provenance_core(candidate["provenance"]) != _provenance_core(candidate_snapshot)):
        raise RuntimeError("Worker provenance differs from preflight snapshots")
    out = {
        "split": split,
        "dataset_sha256": query_sha,
        "label_overlay_sha256": overlay_sha,
        "dataset_rows_charged": len(examples) + len(exclusions),
        "dataset_rows_evaluated": len(examples),
        "label_exclusions": exclusions,
        "constructed_dependent_checks": True,
        "independent_unseen_agreement_gold": False,
        "provenance_comparison": "matched_configuration_models_index_evaluator",
        "baseline": baseline,
        "candidate": candidate,
        "summary": _summarize(baseline, candidate),
    }
    with output.open("x", encoding="utf-8") as stream:
        json.dump(out, stream, indent=2, default=str)
        stream.write("\n")
    print(f"Saved paired wording evaluation to {output.resolve()}; rows={len(examples)}")


def _parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline-root")
    p.add_argument("--candidate-root")
    p.add_argument("--queries")
    p.add_argument("--overlay")
    p.add_argument("--split", choices=(*SPLIT_CHOICES, "extra_dev"))
    p.add_argument("--output")
    p.add_argument("--modes", default=",".join(api_eval.DEFAULT_MODES))
    p.add_argument("--lock")
    p.add_argument("--resume-preflight")
    p.add_argument("--freeze-challenge", action="store_true")
    p.add_argument("--extra-dev", action="store_true",
                   help="Run the separately budgeted three-query development lane")
    p.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--snapshot", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--source-root", help=argparse.SUPPRESS)
    p.add_argument("--role", choices=("baseline", "candidate"), help=argparse.SUPPRESS)
    p.add_argument("--preflight", help=argparse.SUPPRESS)
    p.add_argument("--progress", help=argparse.SUPPRESS)
    return p.parse_args(argv)


def main(argv=None):
    args = _parse_args(argv)
    if args.extra_dev:
        if args.split not in (None, "extra_dev"):
            raise ValueError("--extra-dev cannot be combined with another split")
        args.split = "extra_dev"
        args.queries = args.queries or str(DEFAULT_EXTRA_QUERIES)
    if args.snapshot:
        print(json.dumps(_snapshot(Path(args.source_root), args.role), sort_keys=True, default=str))
    elif args.worker:
        if not all((args.source_root, args.role, args.split, args.queries, args.preflight,
                    args.output, args.progress)):
            raise ValueError("Worker invocation requires a preflight record and complete paths")
        overlay_default = DEFAULT_EXTRA_OVERLAY if args.split == "extra_dev" else DEFAULT_OVERLAY
        overlay_path = Path(args.overlay) if args.overlay else overlay_default
        modes = api_eval.parse_modes(args.modes)
        challenge_lock = None
        if args.split == "challenge":
            if not args.lock or not args.overlay:
                raise ValueError("Challenge worker requires its frozen lock and reserved overlay")
            challenge_lock, expected_snapshot = _challenge_worker_preflight(
                Path(args.lock), Path(args.queries), overlay_path, args.role, modes)
        else:
            preflight = json.loads(Path(args.preflight).read_text(encoding="utf-8"))
            expected_snapshot = preflight.get(args.role)
        if not isinstance(expected_snapshot, dict):
            raise RuntimeError("Worker preflight snapshot is missing")
        output = Path(args.output).resolve()
        progress = Path(args.progress).resolve()
        if output.drive.upper() != "M:" or progress.drive.upper() != "M:":
            raise ValueError("Wording evaluation outputs must stay on M:")
        with progress.open("x", encoding="utf-8") as progress_stream:
            result = _worker(Path(args.source_root), args.role, args.split, Path(args.queries),
                             overlay_path, modes, expected_snapshot, challenge_lock, progress_stream)
        with output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, default=str)
    elif args.freeze_challenge:
        if not all((args.baseline_root, args.candidate_root, args.queries, args.overlay, args.lock)):
            raise ValueError("Challenge freeze requires both roots, --queries, --overlay and --lock")
        if args.resume_preflight:
            freeze_challenge_resume(args)
        else:
            freeze_challenge(args)
    else:
        if args.resume_preflight:
            raise ValueError("--resume-preflight is only valid with --freeze-challenge")
        if not all((args.baseline_root, args.candidate_root, args.queries, args.split, args.output)):
            raise ValueError("Paired run requires both roots, --queries, --split and --output")
        if args.split == "challenge" and not args.lock:
            raise ValueError("Challenge evaluation requires a reviewed --lock")
        run(args)


if __name__ == "__main__":
    main()
