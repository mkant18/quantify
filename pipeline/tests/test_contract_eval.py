import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from api.repo import MemoryRepo, PgRepo
from pipeline.defects import DefectDetector, DefectInput
from pipeline.eval.budget import BudgetExceeded, BudgetTransport
from pipeline.eval.common import clauses, input_hash
from pipeline.eval.score import score


@pytest.fixture
def registry(tmp_path):
    rule = {"id": "NOTICE", "basis": "brief", "families": ["termination"], "title": "Notice mismatch",
            "question": "Does the exit right violate the requested 30-day notice?",
            "applicability": "Brief requires 30 days notice", "context_requirements": "Complete termination terms",
            "reason": "The operative exit period is shorter than the requested notice.", "authority_ids": [], "jurisdictions": ["NY", "DE"]}
    (tmp_path / "rules.json").write_text(json.dumps({"version": "test-1", "rules": [rule]}), encoding="utf-8")
    (tmp_path / "authorities.json").write_text(json.dumps({"version": "test-1", "authorities": []}), encoding="utf-8")
    return tmp_path


class Client:
    name = "fixture:typed"
    served_by = "fixture"

    def __init__(self, mode="positive"):
        self.mode, self.seen = mode, []

    def ask(self, state, questions):
        self.seen.append(state)
        assert "labels" not in state and "split" not in state and "kind" not in state
        result = {}
        for k, q in questions.items():
            if q["type"] == "noul":
                result[k] = {"noul": .9 if self.mode in {"positive", "reason_missing"} else .1}
            else:
                choices = q["criteria"]
                picked = ("insufficient_context" if self.mode == "missing" else "assessable") if "assessable" in choices else "c1"
                if "rule_reason" in choices:
                    picked = "unsubstantiated" if self.mode == "reason_missing" else "rule_reason"
                result[k] = {"choice": picked, "probabilities": {v: float(v == picked) for v in choices}}
        return result


def case(kind="faulty"):
    return {"id": "a", "scenario_id": "s1", "split": "tune", "family": "termination", "kind": kind,
            "text": "Customer may terminate immediately.\n\nThe notice period is zero days.",
            "client_side": "Supplier", "brief": "Require at least 30 days' prior notice.", "jurisdiction": "NY", "facts": {}}


def examples(kind="faulty"):
    c = case(kind)
    label = {"rule_id": "NOTICE", "clause_id": "c1", "status": "present" if kind == "faulty" else "absent",
             "evidence": [{"start": 0, "end": 34}]}
    gold = {"id": "a", "input_sha256": input_hash(c), "labels": [label]}
    pred = {"id": "a", "input_sha256": input_hash(c), "rule_version": "1", "status": "completed", "threshold": .5,
            "fingerprint": "fixture-1", "prompt_version": "fixture-1", "backend": "fixture",
            "findings": [{**label, "probability": .9 if kind == "faulty" else .1}]}
    return c, gold, pred


def test_api_real_route_and_complete_context(registry, monkeypatch):
    client = Client()
    detector = DefectDetector(client, registry)
    monkeypatch.setattr(main, "_defect_detector", detector)
    payload = {k: v for k, v in case().items() if k in DefectInput.model_fields}
    response = TestClient(main.app).post("/defects", json=payload)
    assert response.status_code == 200
    r = response.json()
    assert r["status"] == "completed" and r["findings"][0]["status"] == "present"
    assert len(client.seen[0]["clauses"]) == 2
    assert client.seen[0]["text"] == payload["text"] and "raw" not in r
    assert r["findings"][0]["evidence"] == [{"start": 0, "end": 35}, {"start": 37, "end": 68}]  # defects-2.9: the dropped c2 copy cites its own clause
    assert r["findings"][0]["reason_code"] == "NOTICE"
    assert TestClient(main.app).post("/defects", json={**payload, "labels": []}).status_code == 422


@pytest.mark.parametrize("mode,status", [("negative", "absent"), ("missing", "insufficient_context")])
def test_clean_and_missing_context(registry, mode, status):
    r = DefectDetector(Client(mode), registry).analyze(DefectInput(text="A clause", brief="A brief"))
    assert r["status"] == "completed" and r["findings"][0]["status"] == status


def test_positive_probability_cannot_bypass_typed_reason(registry):
    r = DefectDetector(Client("reason_missing"), registry).analyze(DefectInput(text="A clause", brief="A brief"))
    assert r["status"] == "completed"
    assert r["findings"][0]["status"] == "absent"  # defects-2.7: a rejected reason resolves to REJECT_STATUS
    assert r["findings"][0]["probability"] is None
    assert r["raw"][-1]["answers"]["q0_reason"]["choice"] == "unsubstantiated"


def test_failures_are_errors_not_clean(registry, monkeypatch):
    client = Client()
    client.ask = lambda *_: {}
    monkeypatch.setattr(main, "_defect_detector", DefectDetector(client, registry))
    r = TestClient(main.app).post("/defects", json={"text": "An operative clause"}).json()
    assert r["status"] == "error" and r["findings"][0]["status"] == "error"


def test_unsupported_law(registry):
    p = registry / "rules.json"
    data = json.loads(p.read_text())
    data["rules"][0]["basis"] = "legal"
    data["rules"][0]["authority_ids"] = ["AUTH_NY", "AUTH_DE"]
    p.write_text(json.dumps(data))
    (registry / "authorities.json").write_text(json.dumps({"version": "1", "authorities": [{"id": "AUTH_NY", "jurisdiction": "NY"}, {"id": "AUTH_DE", "jurisdiction": "DE"}]}))
    r = DefectDetector(Client(), registry).analyze(DefectInput(text="A clause", jurisdiction="CA"))
    assert r["findings"][0]["status"] == "unsupported"


def test_score_perfect_miss_extra_and_wrong_location():
    c, g, p = examples()
    assert score([c], [g], [p], rule_version="1")["summary"]["f1"] == 1
    missed = copy.deepcopy(p)
    missed["findings"] = []
    assert score([c], [g], [missed], rule_version="1")["summary"]["fn"] == 1
    extra = copy.deepcopy(p)
    extra["findings"].append({**extra["findings"][0], "rule_id": "EXTRA"})
    assert score([c], [g], [extra], rule_version="1")["summary"]["fp"] == 1
    wrong = copy.deepcopy(p)
    wrong["findings"][0]["evidence"] = [{"start": 37, "end": 48}]
    r = score([c], [g], [wrong], rule_version="1")["summary"]
    assert r["wrong_evidence"] == 1 and r["grounded_recall"] == 0


@pytest.mark.parametrize("fault", ["duplicate", "nan", "hash", "version", "offset", "missing_case"])
def test_invalid_predictions_rejected(fault):
    c, g, p = examples()
    rows = [p]
    if fault == "duplicate":
        p["findings"] *= 2
    elif fault == "nan":
        p["findings"][0]["probability"] = float("nan")
    elif fault == "hash":
        p["input_sha256"] = "wrong"
    elif fault == "version":
        p["rule_version"] = "other"
    elif fault == "offset":
        p["findings"][0]["evidence"][0]["end"] = 999
    else:
        rows = []
    with pytest.raises(ValueError):
        score([c], [g], rows, rule_version="1")


def test_always_flag_control_and_unsupported_positive():
    c, g, p = examples("clean")
    p["findings"][0].update(status="present", probability=.9)
    r = score([c], [g], [p], rule_version="1")["summary"]
    assert r["clean_false_alarms"] == 1 and r["fp"] == 1
    c, g, p = examples()
    p["findings"][0].update(status="unsupported", probability=None)
    r = score([c], [g], [p], rule_version="1")["summary"]
    assert r["unsupported_positives"] == 1 and r["full_corpus_recall"] == 0
    assert r["unsupported_decisions"] == 1


@pytest.mark.parametrize("state", ["present", "absent", "insufficient_context", "unsupported", "error"])
def test_insufficient_context_overreach_in_both_directions(state):
    c, g, p = examples("insufficient_context")
    g["labels"][0]["status"] = "insufficient_context"
    p["findings"][0].update(status=state, probability=.9 if state == "present" else .1 if state == "absent" else None)
    r = score([c], [g], [p], rule_version="1")["summary"]
    assert r["context_overreach"] == int(state in {"present", "absent"})
    assert r["context_negative_overreach"] == int(state == "absent")
    assert r["context_correct"] == int(state == "insufficient_context")
    assert r["error_decisions"] == int(state == "error")
    assert r["unsupported_decisions"] == int(state == "unsupported")


def test_heading_keeps_operative_sentence_and_fallback_keeps_types(monkeypatch):
    text = "1. Supplier shall pay all fees. Customer may terminate without cause."
    assert PgRepo._strip_heading(text) == text
    assert PgRepo._strip_heading("3. Limitation of Liability. Vendor liability is capped.") == "Vendor liability is capped."
    monkeypatch.setattr(main, "_repo", MemoryRepo())
    client = TestClient(main.app)
    # The memory fallback keeps the keyword-matched type, never borrows another type's similarity, and
    # labels its outcomes as invented rather than presenting them as retrieved statistics.
    fallback = client.post("/score", json={"text": "Customer may terminate for convenience without cause."}).json()
    assert fallback["matched"] and fallback["clause_type"] == "Termination For Convenience"
    assert fallback["matching_method"] == "keyword" and "similarity" not in fallback
    assert fallback["model_run"] == "SYNTHETIC-fallback" and "invented" in fallback["explanation"]
    # main's newer admission rule abstains on a bare short segment, so a full clause is needed to reach the fallback.
    short = client.post("/score", json={"text": "Supplier shall use best efforts."}).json()
    assert not short["matched"] and "too_short" in short["retrieval_status"]["reasons"]
    efforts = client.post(
        "/score", json={"text": "Supplier shall use best efforts to deliver the Goods by the Delivery Date."}).json()
    assert efforts["matched"] and efforts["clause_type"] == "efforts"


def test_budget_reserves_before_call_and_stops_unknown(tmp_path):
    class Transport:
        name, model = "jev", "jev-1.14.0"
        calls = 0

        def post(self, body, tries):
            assert tries == 1
            self.calls += 1
            if self.calls == 2:
                raise TimeoutError()
            return {"model": self.model, "usage": {"input_tokens": 10}}
    inner = Transport()
    t = BudgetTransport(inner, tmp_path / "budget.sqlite", 5)
    t.post({"state": "x", "questions": {"q": {}}})
    with pytest.raises(TimeoutError):
        t.post({"state": "y", "questions": {"q": {}}})
    with pytest.raises(BudgetExceeded):
        t.post({"state": "z", "questions": {"q": {}}})
    assert inner.calls == 2 and t.summary()["states"]["unknown"] == 1
    fresh = BudgetTransport(inner, tmp_path / "tiny.sqlite", .000001)
    with pytest.raises(BudgetExceeded):
        fresh.post({"state": "x", "questions": {"q": {}}})
    assert inner.calls == 2


def test_offsets_unicode_and_repeated_paragraphs():
    text = "  Café duty.\n\nCafé duty.  "
    out = clauses(text)
    assert len(out) == 2
    assert all(text[p["start"]:p["end"]] == p["text"] for p in out)
    assert out[0]["start"] == 2 and out[1]["start"] > out[0]["end"]


def test_runner_cache_resumes_without_gold_or_new_calls(registry, monkeypatch, capsys):
    from pipeline.eval import __main__ as cli
    c = case()
    (registry / "inputs.jsonl").write_text(json.dumps(c) + "\n")
    (registry / "manifest.json").write_text(json.dumps({
        "files": {"inputs": ["inputs.jsonl", "holdout-must-not-open.jsonl"], "gold": ["must-not-open.jsonl"]},
        "split_files": {"tune": {"inputs": ["inputs.jsonl"], "gold": ["must-not-open.jsonl"]},
                        "holdout": {"inputs": ["holdout-must-not-open.jsonl"], "gold": []}}}))
    client = Client()
    class Budget:
        def summary(self):
            return {"fixture": True}
    client.t = Budget()
    monkeypatch.setattr(cli, "make_client", lambda *a: client)
    cache = registry / "cache"
    args = ["run", "--root", str(registry), "--cache", str(cache), "--ids", "a", "--budget-usd", "5"]
    assert cli.main(args) == 0
    calls = len(client.seen)
    assert calls > 0
    assert cli.main(args) == 0 and len(client.seen) == calls
    assert len(list((cache / "runs").glob("*/manifest.json"))) == 2
    c["text"] += " More wording."
    (registry / "inputs.jsonl").write_text(json.dumps(c) + "\n")
    assert cli.main(args) == 0 and len(client.seen) > calls


def test_holdout_requires_explicit_gate_before_dispatch(tmp_path, monkeypatch):
    from pipeline.eval import __main__ as cli
    def forbidden(*args):
        raise AssertionError("must not access records or backend before gate")
    monkeypatch.setattr(cli, "load_rows", forbidden)
    monkeypatch.setattr(cli, "make_client", forbidden)
    with pytest.raises(SystemExit) as exc:
        cli.main(["run", "--split", "holdout", "--cache", str(tmp_path)])
    assert exc.value.code == 2


def test_tuning_score_does_not_open_holdout_inputs_or_gold(registry, capsys):
    from pipeline.eval import __main__ as cli
    from pipeline.eval.common import digest, read_json
    c, g, p = examples()
    p.update(rule_version="test-1", rule_hash=digest({"rules": read_json(registry / "rules.json"),
                                                    "authorities": read_json(registry / "authorities.json")}))
    for name, row in (("tune-inputs.jsonl", c), ("tune-gold.jsonl", g), ("predictions.jsonl", p)):
        (registry / name).write_text(json.dumps(row) + "\n")
    partitions = {s: {k: [f"{s}-{k}.jsonl"] for k in ("inputs", "gold")} for s in ("tune", "holdout")}
    (registry / "manifest.json").write_text(json.dumps({"split_files": partitions,
        "files": {k: partitions["tune"][k] + partitions["holdout"][k] for k in ("inputs", "gold")}}))
    assert cli.main(["score", "--root", str(registry), "--cache", str(registry / "cache"),
                     "--predictions", str(registry / "predictions.jsonl")]) == 0
    assert json.loads(capsys.readouterr().out)["summary"]["tp"] == 1


@pytest.mark.parametrize("fault", ["missing", "overlap", "omission"])
def test_split_mapping_fails_before_shards_are_opened(tmp_path, fault):
    from pipeline.eval.common import load_rows
    manifest = {"files": {"inputs": ["tune.jsonl", "holdout.jsonl"]},
                "split_files": {"tune": {"inputs": ["tune.jsonl"]}, "holdout": {"inputs": ["holdout.jsonl"]}}}
    if fault == "missing":
        del manifest["split_files"]
    elif fault == "overlap":
        manifest["split_files"]["tune"]["inputs"].append("holdout.jsonl")
    else:
        manifest["split_files"]["holdout"]["inputs"] = []
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="split"):
        load_rows(tmp_path, "inputs", split="tune")


def test_near_duplicates_cannot_cross_split():
    from pipeline.eval.validate import near_duplicates
    a = case()
    b = {**a, "id": "b", "scenario_id": "s2", "split": "holdout"}
    assert near_duplicates([a, b])[0]["cross_split"] is True
    b["scenario_id"] = a["scenario_id"]
    assert near_duplicates([a, b]) == []  # separate family-isolation gate catches this case


def test_score_rejects_mixed_detector_versions():
    c, g, p = examples()
    p["fingerprint"] = "one"
    c2, g2, p2 = copy.deepcopy(c), copy.deepcopy(g), copy.deepcopy(p)
    for row in (c2, g2, p2):
        row["id"] = "b"
    p2["fingerprint"] = "two"
    with pytest.raises(ValueError, match="mixed detector"):
        score([c, c2], [g, g2], [p, p2], rule_version="1")


@pytest.mark.parametrize("field", ["fingerprint", "prompt_version", "backend"])
def test_score_rejects_missing_provenance(field):
    c, g, p = examples()
    del p[field]
    with pytest.raises(ValueError, match="provenance"):
        score([c], [g], [p], rule_version="1")


def test_required_postgres_cannot_be_satisfied_by_memory(monkeypatch):
    from pipeline.link import self_test
    monkeypatch.setattr(self_test, "get_repo", MemoryRepo)
    with pytest.raises(RuntimeError, match="Required postgres"):
        self_test.run_audit(require_backend="postgres")


def test_api_is_disabled_without_budget(monkeypatch):
    monkeypatch.setattr(main, "_defect_detector", None)
    monkeypatch.delenv("DEFECT_BUDGET_USD", raising=False)
    r = TestClient(main.app).post("/defects", json={"text": "A valid clause"})
    assert r.status_code == 503


def test_legal_findings_only_reference_governing_jurisdiction(registry):
    rules = json.loads((registry / "rules.json").read_text())
    rules["rules"][0].update(basis="legal", authority_ids=["NY_TEST", "DE_TEST"])
    (registry / "rules.json").write_text(json.dumps(rules))
    (registry / "authorities.json").write_text(json.dumps({"version": "test-1", "authorities": [
        {"id": "NY_TEST", "jurisdiction": "NY"}, {"id": "DE_TEST", "jurisdiction": "DE"}]}))
    client = Client()
    detector = DefectDetector(client, registry)
    r = detector.analyze(DefectInput(text="A clause", jurisdiction="NY"))
    assert r["findings"][0]["authority_ids"] == ["NY_TEST"]
    assert [a["id"] for a in client.seen[0]["authorities"]] == ["NY_TEST"]
    before = len(client.seen)
    missing = detector.analyze(DefectInput(text="A clause"))
    assert missing["findings"][0]["status"] == "insufficient_context" and len(client.seen) == before


def test_wrong_legal_authority_does_not_get_exact_credit():
    c, g, p = examples()
    g["labels"][0]["authority_ids"] = ["NY_TEST"]
    p["findings"][0]["authority_ids"] = ["DE_TEST"]
    result = score([c], [g], [p], rule_version="1")["summary"]
    assert result["tp"] == 1 and result["wrong_authority"] == 1 and result["exact_cases"] == 0


def test_known_usage_releases_unused_reservation_but_call_cap_remains(tmp_path):
    class Transport:
        name, model = "jev", "jev-1.14.0"
        calls = 0
        def post(self, body, tries):
            self.calls += 1
            return {"model": self.model, "usage": {"input_tokens": 10}}
    transport = Transport()
    budget = BudgetTransport(transport, tmp_path / "ledger.sqlite", .0008, max_calls=3)
    for _ in range(3):
        budget.post({"state": "short", "questions": {"q": {}}})
    assert budget.summary()["charged_or_reserved_usd"] < .0008 < budget.summary()["reserved_upper_usd"]
    with pytest.raises(BudgetExceeded):
        budget.post({"state": "short", "questions": {"q": {}}})
    assert transport.calls == 3


def test_repaired_pair_needs_correct_positive_and_clean_answers():
    c, g, p = examples()
    clean, cg, cp = examples("clean")
    for row in (clean, cg, cp):
        row["id"] = "clean"
    r = score([c, clean], [g, cg], [p, cp], rule_version="1")
    assert r["repaired_pairs"]["accuracy"] == 1
    cp["findings"][0].update(status="present", probability=.9)
    r = score([c, clean], [g, cg], [p, cp], rule_version="1")
    assert r["repaired_pairs"]["accuracy"] == 0


def test_one_character_evidence_overlap_is_not_grounded():
    c, g, p = examples()
    p["findings"][0]["evidence"] = [{"start": 0, "end": 1}]
    r = score([c], [g], [p], rule_version="1")["summary"]
    assert r["tp"] == 1 and r["grounded_tp"] == 0 and r["exact_cases"] == 0


@pytest.mark.parametrize("fault,expected", [
    (None, None), ("review", "review labels differ"), ("span", "paragraph boundaries"),
    ("jurisdiction", "authority jurisdiction"), ("rule_source", "authority outside rule"),
    ("source_version", "catalogue version"), ("freeze", "frozen holdout hash differs"),
    ("freeze_coverage", "cover exactly"),
    ("effective_date", "incomplete authority"),
])
def test_corpus_acceptance_rejects_custody_and_label_mismatches(registry, fault, expected):
    import hashlib
    from pipeline.eval.validate import validate

    c, g, _ = examples()
    g.update(primary_basis="legal")
    g["labels"][0].update(reason="Fixture reason", repair="Fixture repair", authority_ids=["NY_TEST"])
    review = {"id": c["id"], "input_sha256": input_hash(c), "reviewer": "fixture",
              "decision": "accepted", "checks": ["fixture"],
              "independent_labels": [{k: g["labels"][0][k] for k in ("rule_id", "clause_id", "status")} ]}
    rules = json.loads((registry / "rules.json").read_text())
    rules["rules"][0].update(basis="legal", authority_ids=["NY_TEST"])
    source = {"id": "NY_TEST", "jurisdiction": "NY", "url": "https://example.invalid/statute",
              "pinpoint": "1", "rule_summary": "fixture", "applicability": "fixture",
              "exceptions": "fixture", "effective_version": "fixture", "accessed_on": "2026-12-03",
              "original_effective_date": "2000-01-01", "effective_date_source": "https://example.invalid/enactment",
              "effective_date_basis": "fixture", "applicable_as_of": "2026-12-03"}
    sources = {"version": "test-1", "authorities": [source]}
    if fault == "review":
        review["independent_labels"][0]["status"] = "absent"
    elif fault == "span":
        g["labels"][0]["evidence"] = [{"start": 0, "end": len(c["text"])}]
    elif fault == "jurisdiction":
        source["jurisdiction"] = "DE"
    elif fault == "rule_source":
        rules["rules"][0]["authority_ids"] = ["OTHER"]
        sources["authorities"].append({**source, "id": "OTHER"})
    elif fault == "source_version":
        sources["version"] = "stale"
    elif fault == "effective_date":
        del source["original_effective_date"]
    for filename, data in (("rules.json", rules), ("authorities.json", sources)):
        (registry / filename).write_text(json.dumps(data), encoding="utf-8")
    partitions = {s: {k: [f"{s}-{k}.jsonl"] for k in ("inputs", "gold", "reviews")} for s in ("tune", "holdout")}
    frozen = {}
    for kind, row in (("inputs", c), ("gold", g), ("reviews", review)):
        (registry / f"tune-{kind}.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
        path = f"holdout-{kind}.jsonl"
        (registry / path).write_bytes(b"")
        frozen[path] = hashlib.sha256(b"").hexdigest()
    if fault == "freeze":
        (registry / "holdout-inputs.jsonl").write_bytes(b"\n")
    elif fault == "freeze_coverage":
        del frozen["holdout-gold.jsonl"]
    manifest = {"rule_version": "test-1", "counts": {"total": 1, "tune": {"faulty": 1}},
                "split_files": partitions, "frozen_holdout_sha256": frozen,
                "files": {k: partitions["tune"][k] + partitions["holdout"][k] for k in ("inputs", "gold", "reviews")}}
    (registry / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    result = validate(registry, require_complete=False)
    assert result["ok"] == (fault is None)
    if expected:
        assert any(expected in error for error in result["errors"])