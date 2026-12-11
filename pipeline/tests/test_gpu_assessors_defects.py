"""Subagent C coverage: monotonic deadline clocks, per-row CONTEXT isolation in
grounded_constrained.assess_batch, CheckedGLiNER2 word-splitter deduplication,
select_rules full-family pruning with deferred absent() mutations, and multi-hop dedupe chains."""
import time

import pytest

from pipeline.defects import DefectDetector
from pipeline.models import grounded_constrained as arm
from pipeline.models import span_relation as sr
from pipeline.models import span_relation_config as cfg
from pipeline.tests.test_grounded_constrained import Characters, FIELDS


# --- deadline clocks -------------------------------------------------------

def test_elapsed_since_resolves_wall_and_monotonic_stamps_on_their_own_clock():
    for started in (time.monotonic() - 2.0, time.time() - 2.0):
        assert 1.5 <= arm.elapsed_since(started) < 10.0
        assert 1.5 <= sr.elapsed_since(started) < 10.0
    assert arm.elapsed_since(time.monotonic()) < 0.1
    assert sr.elapsed_since(time.time()) < 0.1


def test_assessors_honour_an_expired_monotonic_request_started():
    gate = arm.ConstrainedAssessor()
    evidence = {"accepted": True}
    assert gate.assess("text", [(("case", 1), {}, evidence)], request_started=time.monotonic() - 1000) == [arm.TIME_LIMIT]
    assert not evidence["accepted"]
    relation = sr.SpanRelationAssessor()
    evidence = {"accepted": True}
    assert relation.assess("text", [(("case", 1), {}, evidence)], request_started=time.monotonic() - 1000) == [sr.TIME_LIMIT]
    assert not evidence["accepted"]


# --- per-row CONTEXT isolation in assess_batch -----------------------------

def test_assess_batch_isolates_context_overflow_to_the_offending_row():
    class Fake:
        tokenizer = Characters()
        max_prompt_tokens = 10_000  # every row clears the pre-decode prompt bound

        def __init__(self):
            self.calls, self.singles = [], 0

        def decode(self, prepared, deadline, *, forced=False):
            self.calls.append(len(prepared))
            if len(prepared) > 1:
                raise ValueError(arm.CONTEXT)  # the microbatch overflows together
            self.singles += 1
            if self.singles == 2:
                raise ValueError(arm.CONTEXT)  # this one row is genuinely oversized
            return [('[["U"],["U"],["U"],["U"],["U"]]', {})]

    engine = Fake()
    rows = arm.assess_batch(engine, [FIELDS] * 3, time.monotonic() + 5)
    assert engine.calls == [3, 1, 1, 1]  # batch failed on CONTEXT, then row-by-row retries
    assert [data["problem"] for _, data in rows] == [None, arm.CONTEXT, None]


def test_assess_batch_still_fails_the_whole_microbatch_on_non_context_faults():
    class Faulty:
        tokenizer = Characters()
        max_prompt_tokens = 10_000

        def decode(self, prepared, deadline, *, forced=False):
            raise ValueError(arm.MEMORY)

    rows = arm.assess_batch(Faulty(), [FIELDS] * 2, time.monotonic() + 5)
    assert [data["problem"] for _, data in rows] == [arm.MEMORY, arm.MEMORY]


# --- CheckedGLiNER2 word-splitter deduplication ----------------------------

class CountingProcessor:
    def __init__(self):
        self.calls = []

    def word_splitter(self, text, lower=True):
        self.calls.append(text)
        return [("alpha", 0, 5), ("beta", 6, 10)]


def task_fragments():
    """One schema_tokens_list entry per text: a list of task fragments whose [2] is the prompt."""
    return [[None, None, value] for value in cfg.NATIVE_PROMPTS.values()]


def test_batch_coverage_splits_each_text_exactly_once():
    processor = CountingProcessor()
    assert sr.batch_coverage_ok(processor, ["alpha beta"], [[0, 6]], [[5, 10]], [task_fragments()])
    assert processor.calls == ["alpha beta"]  # starts and ends checked from one splitter call per text
    assert not sr.batch_coverage_ok(processor, ["alpha beta"], [[0, 7]], [[5, 10]], [task_fragments()])  # drifted offsets
    assert processor.calls == ["alpha beta", "alpha beta"]


def test_batch_coverage_rejects_missing_or_reordered_task_prompts():
    processor = CountingProcessor()
    fragments = task_fragments()
    assert sr.batch_coverage_ok(processor, ["alpha beta"], [[0, 6]], [[5, 10]], [fragments])
    assert not sr.batch_coverage_ok(processor, ["alpha beta"], [[0, 6]], [[5, 10]],
                                    [fragments[:1] + fragments[1:][::-1]])


# --- select_rules: full family sets and deferred absent() ------------------

def detector_with(rules):
    det = DefectDetector.__new__(DefectDetector)
    det.rules = rules
    return det


def finding(rule, clause):
    return {"rule_id": rule, "clause_id": clause, "status": "present", "probability": .9,
            "evidence": [{"start": 0, "end": 1}], "evidence_kind": "clause", "reason_code": rule, "reason": "x"}


class Several:
    """Answers every rule-selection question with SEVERAL, so nothing is picked away."""

    def __init__(self):
        self.questions = []

    def ask(self, state, questions):
        self.questions.extend(q["criteria"] for q in questions.values())
        return {k: {"choice": "several_distinct",
                    "probabilities": {c: float(c == "several_distinct") for c in q["criteria"]}}
                for k, q in questions.items()}


def test_select_rules_shares_any_family_not_just_the_first():
    det = detector_with([{"id": "A", "families": ["x", "shared"], "title": "A", "applicability": "app"},
                         {"id": "B", "families": ["shared", "z"], "title": "B", "applicability": "app"}])
    det.client = Several()
    findings = [finding("A", "c1"), finding("B", "c1")]
    det.select_rules({}, findings, [], {("A", "c1"): .9, ("B", "c1"): .5})
    assert [f["status"] for f in findings] == ["present", "present"]  # overlapping families: no pruning
    assert [set(q) for q in det.client.questions] == [{"A", "B", "several_distinct"}]


def test_select_rules_prunes_only_a_truly_other_family():
    det = detector_with([{"id": "A", "families": ["x"], "title": "A", "applicability": "app"},
                         {"id": "B", "families": ["y"], "title": "B", "applicability": "app"}])
    det.client = Several()
    findings = [finding("A", "c1"), finding("B", "c1")]
    det.select_rules({}, findings, [], {("A", "c1"): .9, ("B", "c1"): .5})
    assert [f["status"] for f in findings] == ["present", "absent"]
    assert "Another rule family" in findings[1]["reason"] and findings[1]["probability"] is None
    assert det.client.questions == []  # pruning left a single survivor, so no comparison was asked


def test_select_rules_defers_absent_mutations_until_the_ask_succeeds():
    det = detector_with([{"id": "A", "families": ["x"], "title": "A", "applicability": "app"},
                         {"id": "B", "families": ["y"], "title": "B", "applicability": "app"},
                         {"id": "C", "families": ["z"], "title": "C", "applicability": "app"}])

    class Failing:
        def ask(self, state, questions):
            raise RuntimeError("backend down")

    det.client = Failing()
    findings = [finding("A", "c1"), finding("B", "c1"), finding("C", "c1")]
    # B is pruned by A (disjoint family, > 0.05 stronger); A and C survive into the comparison ask.
    with pytest.raises(RuntimeError):
        det.select_rules({}, findings, [], {("A", "c1"): .95, ("B", "c1"): .85, ("C", "c1"): .92})
    assert [f["status"] for f in findings] == ["present", "present", "present"]  # pruning never landed
    assert all("reason_code" in f and f["probability"] == .9 for f in findings)


# --- dedupe: multi-hop chains ----------------------------------------------

def present(rule, clause):
    return {"rule_id": rule, "clause_id": clause, "status": "present", "probability": .9,
            "evidence": [{"start": 0, "end": 1}], "evidence_kind": "clause", "reason_code": rule, "reason": "x"}


def test_dedupe_resolves_a_multi_hop_chain_to_its_terminal_clause():
    findings = [present("R", "c1"), present("R", "c2"), present("R", "c3"), present("R", "c4")]
    raw = []
    DefectDetector.dedupe(findings, raw, {("R", "c1"): "c2", ("R", "c2"): "c3", ("R", "c3"): "c3", ("R", "c4"): "c4"})
    assert [f["status"] for f in findings] == ["absent", "absent", "present", "present"]
    assert [f["clause_id"] for f in raw[-1]["dropped"]] == ["c1", "c2"]
    assert "c3" in findings[0]["reason"]  # every dropped copy names the terminal clause the chain resolves to


def test_dedupe_keeps_everything_on_a_cycle_or_a_chain_that_never_terminates():
    cycle = [present("R", "c1"), present("R", "c2"), present("R", "c3")]
    DefectDetector.dedupe(cycle, [], {("R", "c1"): "c2", ("R", "c2"): "c3", ("R", "c3"): "c1"})
    assert all(f["status"] == "present" for f in cycle)
    dangling = [present("R", "c1"), present("R", "c2")]
    DefectDetector.dedupe(dangling, [], {("R", "c1"): "c2", ("R", "c2"): "missing_protection"})
    assert all(f["status"] == "present" for f in dangling)


def test_dedupe_chain_records_each_dropped_copy_once():
    findings = [present("R", "c1"), present("R", "c2"), present("R", "c3")]
    raw = []
    # c1 and c2 both point into the same c3-terminal chain; c2 must not be dropped twice.
    DefectDetector.dedupe(findings, raw, {("R", "c1"): "c2", ("R", "c2"): "c3", ("R", "c3"): "c3"})
    assert [f["status"] for f in findings] == ["absent", "absent", "present"]
    assert [f["clause_id"] for f in raw[-1]["dropped"]] == ["c1", "c2"]


# --- assess_batch: the remaining failure branches --------------------------

def test_assess_batch_marks_too_long_rows_before_decoding():
    class Fake:
        tokenizer = Characters()
        max_prompt_tokens = 2  # every row is over the bound

        def decode(self, prepared, deadline, *, forced=False):
            pytest.fail("an over-limit prompt must not reach the model")

    rows = arm.assess_batch(Fake(), [FIELDS] * 2, time.monotonic() + 5)
    assert [data["problem"] for _, data in rows] == [arm.CONTEXT, arm.CONTEXT]


def test_assess_batch_marks_an_expired_deadline_before_decoding():
    class Fake:
        tokenizer = Characters()
        max_prompt_tokens = 10_000

        def decode(self, prepared, deadline, *, forced=False):
            pytest.fail("an expired deadline must not reach the model")

    rows = arm.assess_batch(Fake(), [FIELDS] * 2, time.monotonic() - 1)
    assert [data["problem"] for _, data in rows] == [arm.TIME_LIMIT, arm.TIME_LIMIT]


def test_assess_batch_treats_a_short_reply_as_invalid_and_keeps_later_groups_unevaluated():
    class Short:
        tokenizer = Characters()
        max_prompt_tokens = 10_000
        calls = 0

        def decode(self, prepared, deadline, *, forced=False):
            Short.calls += 1
            return [('[["U"],["U"],["U"],["U"],["U"]]', {})] * (len(prepared) - 1)  # one row short

    rows = arm.assess_batch(Short(), [FIELDS] * 3, time.monotonic() + 5)
    assert [data["problem"] for _, data in rows] == [arm.INVALID] * 3
    assert Short.calls == 1  # a batch-level failure stops the remaining groups


def test_assess_batch_turns_an_unexpected_decode_error_into_unavailable():
    class Broken:
        tokenizer = Characters()
        max_prompt_tokens = 10_000

        def decode(self, prepared, deadline, *, forced=False):
            raise RuntimeError("cuda exploded")

    rows = arm.assess_batch(Broken(), [FIELDS] * 2, time.monotonic() + 5)
    assert [data["problem"] for _, data in rows] == [arm.UNAVAILABLE, arm.UNAVAILABLE]


def test_assess_batch_row_retry_keeps_each_rows_own_reason():
    class Mixed:
        tokenizer = Characters()
        max_prompt_tokens = 10_000

        def __init__(self):
            self.singles = 0

        def decode(self, prepared, deadline, *, forced=False):
            if len(prepared) > 1:
                raise ValueError(arm.CONTEXT)
            self.singles += 1
            if self.singles == 1:
                raise ValueError(arm.TIME_LIMIT)  # row 1 runs out of time on its own
            if self.singles == 2:
                raise RuntimeError("cuda exploded")  # row 2 fails unexpectedly
            return [('[["U"],["U"],["U"],["U"],["U"]]', {})]

    rows = arm.assess_batch(Mixed(), [FIELDS] * 3, time.monotonic() + 5)
    assert [data["problem"] for _, data in rows] == [arm.TIME_LIMIT, arm.UNAVAILABLE, None]


def test_assess_batch_reports_an_unset_row_instead_of_leaving_it_blank():
    class Lazy:
        tokenizer = Characters()
        max_prompt_tokens = 10_000

        def decode(self, prepared, deadline, *, forced=False):
            return [('[["U"],["U"],["U"],["U"],["U"]]', {"output_tokens": 1}) for _ in prepared]

    rows = arm.assess_batch(Lazy(), [FIELDS], time.monotonic() + 5)
    assert rows[0][1]["problem"] is None and rows[0][1]["output_tokens"] == 1


# --- span_relation coverage check keeps its strict pairing -----------------

def test_batch_coverage_rejects_lists_of_different_lengths():
    # The four lists are zipped strictly: a missing prompt list must fail loudly, not silently cover fewer texts.
    with pytest.raises(ValueError, match="zip"):
        sr.batch_coverage_ok(CountingProcessor(), ["alpha beta"], [[0, 6]], [[5, 10]], [])


# --- dedupe: chains stay inside one rule, and the record is a pre-mutation snapshot ---

def test_dedupe_never_follows_a_pointer_into_another_rules_chain():
    findings = [present("R", "c1"), present("Q", "c2")]
    raw = []
    # R's evidence points at c2, which is reported by Q only: nothing of R's chain terminates there.
    DefectDetector.dedupe(findings, raw, {("R", "c1"): "c2", ("Q", "c2"): "c2"})
    assert [f["status"] for f in findings] == ["present", "present"]
    assert raw == []


def test_dedupe_records_the_dropped_findings_before_mutating_them():
    findings = [present("R", "c1"), present("R", "c2")]
    raw = []
    DefectDetector.dedupe(findings, raw, {("R", "c1"): "c2", ("R", "c2"): "c2"})
    assert [f["status"] for f in findings] == ["absent", "present"]
    assert findings[0]["evidence"] == [] and findings[0]["probability"] is None
    (recorded,) = raw
    assert recorded["stage"] == "dedupe"
    # A replay needs the finding as it was, with its evidence, or it cannot restore the drop.
    assert (recorded["dropped"][0]["status"], recorded["dropped"][0]["evidence"],
            recorded["dropped"][0]["reason_code"]) == ("present", [{"start": 0, "end": 1}], "R")


def test_dedupe_leaves_a_self_locating_finding_alone():
    findings = [present("R", "c1")]
    raw = []
    DefectDetector.dedupe(findings, raw, {("R", "c1"): "c1"})
    assert findings[0]["status"] == "present" and raw == []


# --- select_rules: the audit entry is written before any mutation ----------

def test_select_rules_records_the_candidates_before_pruning_them():
    det = detector_with([{"id": "A", "families": ["x"], "title": "A", "applicability": "app"},
                         {"id": "B", "families": ["y"], "title": "B", "applicability": "app"}])
    det.client = Several()
    findings = [finding("A", "c1"), finding("B", "c1")]
    raw = []
    det.select_rules({}, findings, raw, {("A", "c1"): .9, ("B", "c1"): .5})
    assert [f["status"] for f in findings] == ["present", "absent"]
    (entry,) = raw
    assert entry["stage"] == "rule_selection" and entry["answers"] == {}
    # The replay keeps both pre-pruning findings so an offline what-if can reconsider the prune.
    assert [(f["rule_id"], f["status"]) for f in entry["candidates"]["c1"]] == [("A", "present"), ("B", "present")]


def test_select_rules_drops_nothing_when_the_comparison_is_undecided():
    det = detector_with([{"id": "A", "families": ["shared"], "title": "A", "applicability": "app"},
                         {"id": "B", "families": ["shared"], "title": "B", "applicability": "app"}])

    class Undecided:
        def ask(self, state, questions):
            # Declares its own highest-probability label, but under CUTS["select"]: the model is not sure enough.
            weights = {"A": 0.35, "B": 0.4, "several_distinct": 0.25}
            return {k: {"choice": "B", "probabilities": {c: weights[c] for c in q["criteria"]}}
                    for k, q in questions.items()}

    det.client = Undecided()
    findings = [finding("A", "c1"), finding("B", "c1")]
    det.select_rules({}, findings, [], {("A", "c1"): .9, ("B", "c1"): .8})
    assert [f["status"] for f in findings] == ["present", "present"]  # same family: no prune, no confident pick


def test_select_rules_prunes_before_comparing_so_only_disjoint_survivors_are_asked():
    det = detector_with([{"id": "A", "families": ["x"], "title": "A", "applicability": "app"},
                         {"id": "B", "families": ["shared"], "title": "B", "applicability": "app"},
                         {"id": "C", "families": ["shared"], "title": "C", "applicability": "app"}])
    det.client = Several()
    findings = [finding("A", "c1"), finding("B", "c1"), finding("C", "c1")]
    det.select_rules({}, findings, [], {("A", "c1"): .9, ("B", "c1"): .8, ("C", "c1"): .7})
    # A is the only other family and beats both shared-family rules by more than PRUNE_MARGIN, so pruning
    # leaves a single survivor: there is nothing left to compare.
    assert [f["status"] for f in findings] == ["present", "absent", "absent"]
    assert det.client.questions == []
