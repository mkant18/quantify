"""Zero-network tests for pipeline.improve.replay: the recorded-answer index, the replay client and its cost prediction,
noise perturbation invariants, noise-aware run_replay, ledger and prediction indexing, and the CLI surface.

A deterministic oracle stands in for the live backend and records every request it serves. Sockets are disabled for
every test in this module, so a stray live call fails loudly instead of spending money."""
from __future__ import annotations

import copy
import json
import math
import random
import socket
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pytest
from pydantic import ValidationError

from pipeline.defects import GATE_LABELS, DefectDetector, DefectInput, probability, selected
from pipeline.eval.common import canonical, digest, input_hash, model_input
from pipeline.improve import replay
from pipeline.improve.replay import (ReplayClient, ReplayIndex, ReplayMiss, StageNoiseProfile, load_split_records,
                                     perturb_answer, run_replay, stage_of)

ROOT = Path(__file__).resolve().parents[2]

TEXT = (
    "Change of control. If the Company undergoes a change of control, the Customer may terminate on 30 days notice.\n\n"
    "Indemnity. The Supplier indemnifies the Customer for third-party claims, subject to the liability cap in clause 3.\n\n"
    "Payment. Invoices are due within 45 days; late payments bear interest at 1% per month. Notice of breach must be "
    "given in writing; cure period 10 days."
)
BRIEF = "Strategic acquisition; the customer needs exit rights on change of control."


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("network access is forbidden in replay tests")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


# --- deterministic stand-in for the live backend ------------------------------------------------------------------------

def oracle_answer(key: str, question: dict) -> dict:
    """A pure function of the question (and whether this is a resample), so identical runs record identical answers.
    Borderline noul answers (0.55, then resampled at 0.45) exercise the k#i resample path."""
    h = int(digest({"q": question}), 16)
    if question.get("type") == "noul":
        if "#" in key:
            return {"noul": 0.45}
        if h % 5 == 1:
            return {"noul": 0.55}
        return {"noul": 0.9 if h % 3 == 0 else 0.1}
    labels = sorted(question["criteria"])
    pick = labels[h % len(labels)]
    rest = round(0.1 / (len(labels) - 1), 6)
    return {"choice": pick, "probabilities": {label: (0.9 if label == pick else rest) for label in labels}}


class Oracle:
    name = "oracle:test"
    served_by = "oracle"
    max_questions = 64

    def __init__(self):
        self.requests: list[tuple[dict, dict, dict]] = []

    def ask(self, state, questions):
        answers = {key: oracle_answer(key, question) for key, question in questions.items()}
        self.requests.append((state, dict(questions), answers))
        return answers


def make_case(cid: str, jurisdiction: str = "NY") -> dict:
    return {"id": cid, "text": f"{TEXT}\n\nReference {cid}.", "client_side": "buyer", "brief": BRIEF,
            "jurisdiction": jurisdiction, "facts": {"deal": cid}, "kind": "faulty", "family": "coc", "split": "tune",
            "scenario_id": f"scenario-{cid}"}


def record_run(cases):
    """Run the real detector against the oracle; returns prediction rows and every request the oracle served."""
    rows, requests = [], []
    for case in cases:
        client = Oracle()
        out = DefectDetector(client).analyze(DefectInput.model_validate(model_input(case)))
        rows.append({"id": case["id"], **out})
        requests.extend(client.requests)
    return rows, requests


def gold_from_row(case: dict, row: dict) -> dict:
    """Gold that agrees with a recorded run exactly (same statuses and evidence), so a completed run scores exact."""
    return {"id": case["id"], "input_sha256": input_hash(case), "primary_basis": "unspecified", "labels": [
        {"rule_id": f["rule_id"], "clause_id": f["clause_id"], "status": f["status"], "evidence": f.get("evidence", []),
         "authority_ids": [], "reason": "", "repair": None} for f in row["findings"]]}


def write_jsonl(path: Path, rows) -> Path:
    path.write_text("".join(canonical(r).decode("utf-8") + "\n" for r in rows), encoding="utf-8")
    return path


def write_ledger(directory: Path, requests) -> Path:
    """A budget-ledger layout: one {request_hash, response} file per served request."""
    directory.mkdir(parents=True, exist_ok=True)
    for index, (state, questions, answers) in enumerate(requests):
        body = {"state": state, "questions": questions}
        record = {"request_hash": digest(body), "response": {"answers": answers, "model": "oracle"}}
        (directory / f"{index:06d}.json").write_text(json.dumps(record), encoding="utf-8")
    return directory


@pytest.fixture(scope="module")
def recording(tmp_path_factory):
    cases = [make_case("c1"), make_case("c2"), make_case("c3")]
    rows, requests = record_run(cases)
    directory = tmp_path_factory.mktemp("recording")
    return {"cases": cases, "by_id": {c["id"]: c for c in cases}, "rows": rows, "requests": requests,
            "predictions": write_jsonl(directory / "predictions.jsonl", rows),
            "gold": [gold_from_row(c, r) for c, r in zip(cases, rows)], "ledger": write_ledger(directory / "ledger", requests)}


# --- profiles and perturbation ----------------------------------------------------------------------------------------

def test_profile_rejects_disordered_percentiles_and_out_of_range_values():
    with pytest.raises(ValidationError):
        StageNoiseProfile(stage="defects", p50=0.2, p90=0.1, p99=0.3, flip_rate=0, n=10)
    with pytest.raises(ValidationError):
        StageNoiseProfile(stage="defects", p50=0.0, p90=1.5, p99=1.6, flip_rate=0, n=10)
    with pytest.raises(ValidationError):
        StageNoiseProfile(stage="", p50=0.0, p90=0.1, p99=0.2, flip_rate=0, n=10)


def test_sigma_reproduces_the_measured_p90_of_a_sample_difference():
    profile = StageNoiseProfile(stage="applicability", p50=0.01, p90=0.04, p99=0.1, flip_rate=0.03, n=82950)
    rng = random.Random(7)
    diffs = sorted(abs(rng.gauss(0, profile.sigma) - rng.gauss(0, profile.sigma)) for _ in range(40000))
    assert diffs[int(0.9 * len(diffs))] == pytest.approx(0.04, abs=0.002)


def test_perturbed_choice_answers_always_satisfy_the_selected_invariants():
    profile = StageNoiseProfile(stage="rule_selection", p50=0.05, p90=0.3, p99=0.4, flip_rate=0.5, n=10)
    rng = random.Random(11)
    for _ in range(1500):
        weights = [rng.random() ** 3 for _ in GATE_LABELS]
        probs = {label: w / sum(weights) for label, w in zip(GATE_LABELS, weights)}
        answer = {"choice": max(probs, key=probs.get), "probabilities": probs}
        out = perturb_answer(answer, profile, rng)
        choice, p = selected(out, set(GATE_LABELS))  # raises if the invariants are broken
        assert choice == max(out["probabilities"], key=lambda l: (out["probabilities"][l], l))
        assert math.fsum(out["probabilities"].values()) == pytest.approx(1.0, abs=1e-9)
        assert 0 <= p <= 1


def test_perturbed_noul_answers_stay_in_unit_interval():
    profile = StageNoiseProfile(stage="defects", p50=0.1, p90=0.5, p99=0.6, flip_rate=0.5, n=10)
    rng = random.Random(3)
    for _ in range(1000):
        value = perturb_answer({"noul": rng.random()}, profile, rng)["noul"]
        assert probability(value) == value


def test_flip_rate_one_moves_the_top_label_to_the_runner_up():
    profile = StageNoiseProfile(stage="applicability", p50=0.0, p90=0.0, p99=0.0, flip_rate=1.0, n=1)
    answer = {"choice": "a", "probabilities": {"a": 0.8, "b": 0.1, "c": 0.1}}
    out = perturb_answer(answer, profile, random.Random(0))
    # with no noise the runner-up is the label that sorts highest among the tied 0.1s, i.e. "c"
    assert out["choice"] == "c"
    assert out["probabilities"] == pytest.approx({"a": 0.1, "b": 0.1, "c": 0.8})


def test_flip_reflects_noul_across_the_cut():
    profile = StageNoiseProfile(stage="defects", p50=0.0, p90=0.0, p99=0.0, flip_rate=1.0, n=1)
    assert perturb_answer({"noul": 0.9}, profile, random.Random(0))["noul"] == pytest.approx(0.1)


def test_stage_of_follows_the_question_shape_not_the_key():
    gate = {"type": "choice", "criteria": {label: "" for label in GATE_LABELS}}
    other = {"type": "choice", "criteria": {"x": "", "y": ""}}
    assert stage_of("q1", gate) == "applicability"
    assert stage_of("q1#2", gate) == "applicability"
    assert stage_of("q1", {"type": "noul", "instructions": ""}) == "defects"
    assert stage_of("select_c1", other) == "rule_selection"
    assert stage_of("q1_support", other) == "evidence_and_reason"


# --- index --------------------------------------------------------------------------------------------------------------

def test_index_returns_recorded_samples_in_ask_order_and_copies_them():
    index = ReplayIndex()
    state, question = {"text": "t"}, {"type": "noul", "instructions": "i"}
    index.add(state, question, {"noul": 0.2})
    index.add(state, question, {"noul": 0.7})
    samples = index.lookup(state, question)
    assert [s["noul"] for s in samples] == [0.2, 0.7]
    samples[0]["noul"] = 0.99
    assert index.lookup(state, question)[0]["noul"] == 0.2


def test_index_misses_on_a_different_state_or_question():
    index = ReplayIndex()
    state, question = {"text": "t"}, {"type": "noul", "instructions": "i"}
    index.add(state, question, {"noul": 0.2})
    assert index.lookup({"text": "other"}, question) is None
    assert index.lookup(state, {"type": "noul", "instructions": "j"}) is None


def test_index_round_trips_through_the_build_index_file_format(tmp_path):
    index = ReplayIndex()
    index.add({"s": 1}, {"q": 1}, {"noul": 0.4})
    path = tmp_path / "index.json"
    path.write_text(json.dumps(index.to_table()), encoding="utf-8")
    assert ReplayIndex.from_index_file(path).lookup({"s": 1}, {"q": 1}) == [{"noul": 0.4}]


def test_prediction_index_holds_exactly_the_answers_the_recorded_run_asked(recording):
    index = ReplayIndex.from_predictions_jsonl(recording["predictions"], cases=recording["by_id"])
    expected: dict[str, list] = defaultdict(list)
    for state, questions, answers in recording["requests"]:
        for key, question in questions.items():
            expected[f"{digest(state)}|{digest(question)}"].append(answers[key])
    assert index.to_table() == dict(expected)


def test_prediction_index_refuses_rows_the_current_detector_cannot_reproduce(recording, tmp_path):
    rows = copy.deepcopy(recording["rows"])
    rows[0]["findings"][0]["reason"] = "tampered after the run"
    path = write_jsonl(tmp_path / "tampered.jsonl", rows)
    with pytest.raises(ValueError, match="do not reproduce"):
        ReplayIndex.from_predictions_jsonl(path, cases=recording["by_id"])


def test_ledger_index_matches_the_prediction_index(recording):
    from_ledger = ReplayIndex.from_ledger_dir(recording["ledger"], cases=recording["by_id"])
    from_predictions = ReplayIndex.from_predictions_jsonl(recording["predictions"], cases=recording["by_id"])
    assert from_ledger.to_table() == from_predictions.to_table()
    assert from_ledger.skipped_cases == []


def test_ledger_index_skips_cases_whose_requests_are_not_in_the_ledger(recording):
    stranger = make_case("stranger", jurisdiction="DE")
    stranger["text"] = "A wholly different clause about payment schedules.\n\nSecond paragraph about notices."
    index = ReplayIndex.from_ledger_dir(recording["ledger"], cases={**recording["by_id"], "stranger": stranger})
    assert index.skipped_cases == ["stranger"]


# --- replay client -------------------------------------------------------------------------------------------------------

def _two_question_index():
    state = {"text": "s"}
    noul = {"type": "noul", "instructions": "n"}
    choice = {"type": "choice", "instructions": "c", "criteria": {"yes": "", "no": ""}}
    index = ReplayIndex()
    index.add(state, noul, {"noul": 0.8})
    index.add(state, choice, {"choice": "yes", "probabilities": {"yes": 0.9, "no": 0.1}})
    return index, state, {"a": noul, "b": choice}


def test_client_serves_recorded_answers_and_predicts_the_live_cost():
    index, state, questions = _two_question_index()
    client = ReplayClient(index)
    answers = client.ask(state, questions)
    assert answers == {"a": {"noul": 0.8}, "b": {"choice": "yes", "probabilities": {"yes": 0.9, "no": 0.1}}}
    assert client.calls == 1 and client.misses == 0
    assert client.predicted_tokens == 2149 + 207 * 2
    assert client.predicted_usd == pytest.approx((2149 + 207 * 2) * 0.042 / 1_000_000)


def test_client_raises_a_miss_for_a_question_nobody_recorded():
    index, state, questions = _two_question_index()
    client = ReplayClient(index)
    with pytest.raises(ReplayMiss):
        client.ask(state, {"c": {"type": "noul", "instructions": "never asked"}})
    assert client.misses == 1


def test_client_without_noise_refuses_to_recycle_a_sample():
    index, state, questions = _two_question_index()
    client = ReplayClient(index)
    client.ask(state, {"a": questions["a"]})
    with pytest.raises(ReplayMiss, match="asked 2 times"):
        client.ask(state, {"a#1": questions["a"]})


def test_client_under_noise_recycles_samples_rather_than_missing():
    index, state, questions = _two_question_index()
    profile = {"defects": StageNoiseProfile(stage="defects", p50=0, p90=0, p99=0, flip_rate=0, n=1)}
    client = ReplayClient(index, noise_profile=profile)
    client.ask(state, {"a": questions["a"]})
    client.ask(state, {"a#1": questions["a"]})
    assert client.misses == 0


# --- noise-aware run_replay ----------------------------------------------------------------------------------------------

def test_clean_replay_reproduces_the_recorded_run(recording):
    index = ReplayIndex.from_predictions_jsonl(recording["predictions"], cases=recording["by_id"])
    summary = run_replay(DefectDetector, recording["cases"], recording["gold"], index)
    expected_exact = sum(r["status"] == "completed" for r in recording["rows"]) / len(recording["rows"])
    assert summary.cases == 3
    assert summary.exact_mean == pytest.approx(expected_exact)
    assert summary.predicted_calls == len(recording["requests"])
    assert summary.flips_est == 0.0 and summary.noise_trials == 0 and summary.noise_misses == 0
    assert summary.exact_ci95[0] <= summary.exact_mean <= summary.exact_ci95[1]
    expected_usd = sum((2149 + 207 * len(q)) * 0.042 / 1_000_000 for _, q, _ in recording["requests"])
    assert summary.predicted_usd == pytest.approx(expected_usd)


def test_clean_replay_fails_closed_on_an_empty_index(recording):
    with pytest.raises(ReplayMiss):
        run_replay(DefectDetector, recording["cases"], recording["gold"], ReplayIndex())


def test_zero_noise_leaves_every_decision_unchanged(recording):
    index = ReplayIndex.from_predictions_jsonl(recording["predictions"], cases=recording["by_id"])
    quiet = {stage: StageNoiseProfile(stage=stage, p50=0, p90=0, p99=0, flip_rate=0, n=1)
             for stage in ("applicability", "defects", "evidence_and_reason", "rule_selection")}
    summary = run_replay(DefectDetector, recording["cases"], recording["gold"], index, noise_trials=3, noise_profile=quiet)
    assert summary.noise_trials == 3
    assert summary.flips_est == 0.0
    assert summary.noise_misses == 0


def test_noise_is_seeded_and_strong_noise_flips_decisions(recording):
    index = ReplayIndex.from_predictions_jsonl(recording["predictions"], cases=recording["by_id"])
    loud = {"defects": StageNoiseProfile(stage="defects", p50=0.2, p90=0.6, p99=0.7, flip_rate=0.5, n=1),
            "applicability": StageNoiseProfile(stage="applicability", p50=0.2, p90=0.6, p99=0.7, flip_rate=0.5, n=1)}
    first = run_replay(DefectDetector, recording["cases"], recording["gold"], index, noise_trials=4, noise_profile=loud, seed=5)
    again = run_replay(DefectDetector, recording["cases"], recording["gold"], index, noise_trials=4, noise_profile=loud, seed=5)
    assert first == again
    assert first.noise_trials == 4
    assert first.flips_est > 0


def test_noise_without_a_profile_is_ignored_and_reported_as_clean(recording):
    index = ReplayIndex.from_predictions_jsonl(recording["predictions"], cases=recording["by_id"])
    summary = run_replay(DefectDetector, recording["cases"], recording["gold"], index, noise_trials=5)
    assert summary.noise_trials == 0


def test_run_replay_requires_gold_for_every_case(recording):
    with pytest.raises(ValueError, match="no gold"):
        run_replay(DefectDetector, recording["cases"], recording["gold"][:1], ReplayIndex.from_predictions_jsonl(
            recording["predictions"], cases=recording["by_id"]))


# --- inputs and CLI ----------------------------------------------------------------------------------------------------

def test_the_holdout_is_never_loaded_by_the_replay_module():
    with pytest.raises(ValueError, match="only the tune split"):
        load_split_records(None, split="holdout")


@pytest.mark.parametrize("module", ["pipeline.improve.replay"])
def test_cli_help_exits_zero(module):
    result = subprocess.run([sys.executable, "-m", module, "--help"], cwd=ROOT, capture_output=True, text=True, timeout=110)
    assert result.returncode == 0, result.stderr
    assert "--predictions" in result.stdout and "--noise-trials" in result.stdout
