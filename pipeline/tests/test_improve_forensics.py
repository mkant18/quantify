"""Zero-network tests for pipeline.improve.forensics (false-negative stage classification, attribution, sibling confusion)
and pipeline.improve.stability (stratified selection, interleaved passes, replay-mode guards, verdicts).

Synthetic prediction rows cover attribution exactly; the stability runs reuse the recorded oracle run from the replay
tests, so every verdict comes from the real detector. Sockets are disabled throughout."""
from __future__ import annotations

import socket
import subprocess
import sys
from pathlib import Path

import pytest

from pipeline.defects import DefectDetector
from pipeline.eval.common import digest, input_hash
from pipeline.improve.forensics import FN_STAGES, SIBLING, build_attribution, classify_fn_stage
from pipeline.improve.replay import ReplayClient, ReplayIndex
from pipeline.improve.stability import RecordedDetector, interleave, run_stability, select_stratified_ids
from pipeline.tests import test_improve_replay as recorded_suite

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("network access is forbidden in forensics and stability tests")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def finding(rule, clause, status, reason="", probability=None):
    return {"rule_id": rule, "clause_id": clause, "status": status, "probability": probability, "reason": reason, "evidence": []}


def pred(cid, *findings):
    return {"id": cid, "findings": list(findings), "rule_version": 1.2, "input_sha256": digest(cid)}


def gold(cid, positives):
    return {"id": cid, "labels": [{"rule_id": r, "clause_id": c, "status": "present"} for r, c in positives]}


# --- false-negative stage classification -----------------------------------------------------------------------------

@pytest.mark.parametrize("reason, stage", [
    ("No deal brief supplied; the context cannot establish this brief-dependent rule.", "router_family"),
    ("No basis for this rule's subject matter in the contract, brief or facts; not assessed.", "router_family"),
    ("Rule not applicable.", "gate_not_applicable"),
    ("Material applicability or context is unresolved.", "gate_unresolved"),
    ("Defect not established under this rule.", "defect_noul"),
    ("The candidate defect reason is not established by the supplied context.", "reason"),
    ("A candidate defect lacked grounded evidence.", "grounding"),
    ("Candidate evidence offsets failed deterministic verification.", "grounding"),
    ("Another rule family is clearly stronger on this clause.", "select_prune"),
    ("Another rule (COC_TRIGGER) names the defect established on this clause.", "select_pick"),
    ("Same defect is located in c2, which is reported.", "dedupe"),
    ("Governing law is missing.", "other"),
    ("Assessment failed: ValueError", "other"),
    ("an unrecognised reason", "other"),
])
def test_each_reason_maps_to_the_stage_that_wrote_it(reason, stage):
    row = pred("a", finding("R1", "c1", "absent", reason))
    assert classify_fn_stage(row, "R1", "c1") == stage
    assert stage in FN_STAGES


def test_a_present_or_missing_or_errored_pair_is_never_a_false_negative_stage():
    row = pred("a", finding("R1", "c1", "present", "ok", 0.9), finding("R2", "c1", "error", "Assessment failed: X"))
    assert classify_fn_stage(row, "R1", "c1") == "other"
    assert classify_fn_stage(row, "R2", "c1") == "other"
    assert classify_fn_stage(row, "R9", "c9") == "other"


# --- attribution -------------------------------------------------------------------------------------------------------

def attribution_fixture():
    gold_rows = [gold("a", [("R1", "c1"), ("R2", "c1")]), gold("b", [("R1", "c2")])]
    base = [pred("a", finding("R1", "c1", "present", "ok", 0.9), finding("R2", "c1", "present", "ok", 0.8),
                 finding("R3", "c1", "absent", "Rule not applicable.")),
            pred("b", finding("R1", "c2", "absent", "Defect not established under this rule.", 0.3))]
    cand = [pred("a", finding("R1", "c1", "absent", "Rule not applicable."),
                 finding("R2", "c1", "present", "ok", 0.7),
                 finding("R3", "c1", "present", "ok", 0.6)),
            pred("b", finding("R1", "c2", "absent", "Material applicability or context is unresolved."))]
    cases = [{"id": "a"}, {"id": "b"}]
    return cases, gold_rows, base, cand


def test_attribution_counts_stages_siblings_and_gains_exactly():
    cases, gold_rows, base, cand = attribution_fixture()
    report = build_attribution(cases, gold_rows, base, cand)
    assert report["totals"] == {"gold_positive": 3, "candidate_fn": 2, "candidate_fp": 1, "lost_tp": 1, "gained_tp": 0}
    assert report["fn_by_stage"] == {"gate_not_applicable": 1, "gate_unresolved": 1}
    assert report["fp_by_stage"] == {SIBLING: 1}
    assert report["lost_tp_by_stage"] == {"gate_not_applicable": 1}
    assert report["sibling_confusion_matrix"] == {"R1": {"R3": 1}}


def test_margin_histograms_bin_each_candidate_probability_by_outcome():
    cases, gold_rows, base, cand = attribution_fixture()
    hist = build_attribution(cases, gold_rows, base, cand)["margin_histograms"]
    assert len(hist["bin_edges"]) == 21
    assert sum(hist["tp"]) == 1 and hist["tp"][14] == 1  # R2 at 0.7
    assert sum(hist["fp"]) == 1 and hist["fp"][12] == 1  # R3 at 0.6
    assert sum(hist["fn"]) == 0  # both candidate misses carry no probability


def test_attribution_refuses_mismatched_arms_and_unlabelled_ids():
    cases, gold_rows, base, cand = attribution_fixture()
    with pytest.raises(ValueError, match="different case IDs"):
        build_attribution(cases, gold_rows, base, cand[:1])
    with pytest.raises(ValueError, match="without matching gold"):
        build_attribution(cases, gold_rows[:1], base, cand)


def test_forensics_cli_help_exits_zero():
    result = subprocess.run([sys.executable, "-m", "pipeline.improve.forensics", "--help"], cwd=ROOT,
                            capture_output=True, text=True, timeout=110)
    assert result.returncode == 0, result.stderr
    assert "--baseline" in result.stdout and "--ids-file" in result.stdout


# --- stratified selection and interleaved passes ------------------------------------------------------------------------

def test_interleaving_alternates_candidate_and_baseline_passes():
    assert interleave(3, 2) == ["C", "B", "C", "B", "C"]
    assert interleave(1, 1) == ["C", "B"]
    assert interleave(1, 3) == ["C", "B", "B", "B"]


def test_selection_takes_every_disagreement_then_a_deterministic_sample_of_the_rest():
    ids = ["a", "b", "c", "d", "e"]
    base = [pred(i, finding("R1", "c1", "present", "ok", 0.9)) for i in ids]
    cand = [pred(i, finding("R1", "c1", "absent", "Rule not applicable.")) if i in ("a", "c")
            else pred(i, finding("R1", "c1", "present", "ok", 0.9)) for i in ids]
    disagreement, rest = select_stratified_ids(base, cand, ids, target_n=4)
    assert disagreement == ["a", "c"]
    assert len(rest) == 2 and set(rest) <= {"b", "d", "e"}
    assert select_stratified_ids(base, cand, ids, target_n=4) == (disagreement, rest)
    assert select_stratified_ids(base, cand, ids, target_n=1) == (["a", "c"], [])


def test_selection_fails_closed_when_a_case_has_no_prediction():
    with pytest.raises(ValueError, match="no prediction"):
        select_stratified_ids([pred("a")], [pred("a")], ["a", "b"], target_n=2)


# --- run_stability on the recorded oracle run ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def stability_run(tmp_path_factory):
    cases = [recorded_suite.make_case("s1"), recorded_suite.make_case("s2"), recorded_suite.make_case("s3")]
    rows, _ = recorded_suite.record_run(cases)
    predictions = recorded_suite.write_jsonl(tmp_path_factory.mktemp("stability") / "predictions.jsonl", rows)
    by_id = {c["id"]: c for c in cases}
    index = ReplayIndex.from_predictions_jsonl(predictions, cases=by_id)
    gold = [recorded_suite.gold_from_row(c, r) for c, r in zip(cases, rows)]
    return {"cases": cases, "by_id": by_id, "rows": rows, "gold": gold, "index": index}


def strip_present(row):
    return {**row, "findings": [{**f, "status": "absent", "probability": None} if f["status"] == "present" else f
                                for f in row["findings"]]}


def replay_factory(index):
    return lambda number: DefectDetector(ReplayClient(index))


def test_identical_replay_arms_are_noise_with_no_disagreement(stability_run):
    result = run_stability(replay_factory(stability_run["index"]), replay_factory(stability_run["index"]),
                           stability_run["cases"], gold=stability_run["gold"], mode="replay")
    assert result["order"] == ["C", "B", "C", "B", "C"]
    assert result["strata"]["disagreement"] == 0
    assert result["exact"]["cand"] == result["exact"]["base"]
    assert result["exact_diff_cand_minus_base"] == {"point": 0.0, "ci95": [0.0, 0.0]}
    assert result["verdict"] == "NOISE"
    assert result["pairwise_disagreement"] == {"cand": 0.0, "base": 0.0}
    assert result["predicted"]["calls"] > 0


def test_a_candidate_that_loses_every_positive_is_a_systematic_loss(stability_run):
    rows = stability_run["rows"]
    stripped = [strip_present(row) for row in rows]
    cases = stability_run["cases"]
    assert all(any(f["status"] == "present" for f in row["findings"]) for row in rows), "fixture needs positives in every case"
    result = run_stability(lambda n: RecordedDetector(stripped), lambda n: RecordedDetector(rows), cases,
                           gold=stability_run["gold"], mode="replay")
    assert result["verdict"] == "SYSTEMATIC_LOSS"
    assert result["exact_diff_cand_minus_base"]["ci95"][1] < 0
    assert result["strata"]["disagreement"] == len(cases)


def test_without_gold_the_verdict_is_inconclusive_and_exact_is_withheld(stability_run):
    result = run_stability(replay_factory(stability_run["index"]), replay_factory(stability_run["index"]),
                           stability_run["cases"], mode="replay")
    assert result["verdict"] == "INCONCLUSIVE"
    assert result["exact"] is None


def test_replay_mode_refuses_an_arm_that_is_not_replay_backed(stability_run):
    class Costly:
        def analyze(self, payload):
            raise AssertionError("must never be called")

    with pytest.raises(ValueError, match="not replay-backed"):
        run_stability(lambda n: Costly(), replay_factory(stability_run["index"]), stability_run["cases"], mode="replay")


def test_replay_mode_refuses_a_replay_detector_reused_across_passes(stability_run):
    shared = DefectDetector(ReplayClient(stability_run["index"]))
    with pytest.raises(ValueError, match="must be factories"):
        run_stability(shared, replay_factory(stability_run["index"]), stability_run["cases"], mode="replay")


def test_live_mode_halts_when_a_pass_does_not_complete(stability_run):
    class Failing:
        registry = {"version": 1.2}

        def analyze(self, payload):
            return {"status": "error", "findings": [], "raw": [], "rule_version": 1.2,
                    "input_sha256": input_hash(payload.model_dump())}

    with pytest.raises(RuntimeError, match="halted"):
        run_stability(lambda n: Failing(), replay_factory(stability_run["index"]), stability_run["cases"],
                      gold=stability_run["gold"], mode="live", passes_cand=1, passes_base=1)


def test_a_target_too_small_to_sample_the_agreeing_cases_is_refused(stability_run):
    rows = stability_run["rows"][:2]
    # case 1 disagrees between the arms; case 2 agrees, and a target of 1 leaves no room to sample it
    candidate_rows = [strip_present(rows[0]), rows[1]]
    with pytest.raises(ValueError, match="no sample"):
        run_stability(lambda n: RecordedDetector(candidate_rows), lambda n: RecordedDetector(rows),
                      stability_run["cases"][:2], gold=stability_run["gold"][:2], mode="replay", target_n=1)


def test_stability_cli_help_exits_zero():
    result = subprocess.run([sys.executable, "-m", "pipeline.improve.stability", "--help"], cwd=ROOT,
                            capture_output=True, text=True, timeout=110)
    assert result.returncode == 0, result.stderr
    assert "--budget-usd" in result.stdout and "--passes-cand" in result.stdout
