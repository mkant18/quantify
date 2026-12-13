"""Calibrated abstention (defects-2.4): insufficient_context needs support, a clean clause resolves to absent, and a record
that states a missing document routes the clauses that depend on it to insufficient_context. Synthetic fixtures only."""
import json

import pytest

from pipeline import abstention, defects
from pipeline.abstention import ABSENT, IC, PROBE, probed_decision, resolve_shortfall
from pipeline.context_signals import affected_clauses, clause_references_item, missing_context_signals
from pipeline.defects import DefectDetector, DefectInput

LABELS = ("not_applicable", "insufficient_context", "assessable")


def probs(na, ic, ok):
    return {"not_applicable": na, "insufficient_context": ic, "assessable": ok}


# --- resolve_shortfall -------------------------------------------------------------------------------------------------

def test_unsupported_ic_with_not_applicable_plurality_is_absent():
    assert resolve_shortfall(probs(.42, .25, .33), signalled=False) == ABSENT


def test_unsupported_ic_with_assessable_plurality_is_probed():
    assert resolve_shortfall(probs(.38, .14, .48), signalled=False) == PROBE


def test_ic_majority_stands_without_a_signal():
    assert resolve_shortfall(probs(.2, .5, .3), signalled=False) == IC


def test_missing_record_signal_lowers_the_bar_but_not_to_zero():
    assert resolve_shortfall(probs(.4, .3, .3), signalled=True) == IC
    assert resolve_shortfall(probs(.5, .1, .4), signalled=True) == ABSENT


def test_probe_outcome_is_absent_only_when_clearly_defect_free():
    assert probed_decision(.24) == ABSENT
    assert probed_decision(.25) == IC
    assert probed_decision(.9) == IC


def test_abstention_never_names_a_present_outcome():
    for p in [probs(.3, .3, .4), probs(.9, 0, .1), probs(0, 1, 0)]:
        for signalled in (True, False):
            assert resolve_shortfall(p, signalled=signalled) in {ABSENT, IC, PROBE}
    assert abstention.PROBE not in {ABSENT, IC}


# --- missing record / document detector -------------------------------------------------------------------------------

def test_fact_key_naming_a_missing_document_is_a_signal():
    signals = missing_context_signals("", {"missing_documents": ["Exhibit B pricing schedule"]})
    assert signals and signals[0].kind in {"missing_document", "missing_record"}
    assert any("Exhibit B" in item for item in signals[0].items)


def test_brief_stating_a_record_is_not_provided_is_a_signal():
    assert missing_context_signals("The Master Services Agreement is missing from the record.", {})


def test_complete_record_has_no_signal():
    brief = "Client is the customer and wants a termination right on thirty days' notice."
    facts = {"client_role": "customer", "governing_law": "New York", "contract_value": "$120,000", "event": "Contract signed in 2024."}
    assert missing_context_signals(brief, facts) == []


def test_narrative_facts_do_not_fire_the_value_gap_rule():
    assert missing_context_signals("", {"incident": "unknown", "cause": "Not available at signing."}) == []


def test_signal_affects_only_clauses_that_name_the_missing_item():
    signals = missing_context_signals("", {"missing_documents": ["Exhibit B"]})
    parts = [{"id": "c1", "text": "Fees are set out in Exhibit B."}, {"id": "c2", "text": "Either party may terminate on notice."}]
    assert set(affected_clauses(signals, parts)) == {"c1"}
    assert clause_references_item(parts[0]["text"], "Exhibit B")
    assert not clause_references_item(parts[1]["text"], "Exhibit B")


def test_detector_reads_only_brief_and_facts():
    import inspect
    from pipeline import context_signals
    assert list(inspect.signature(context_signals.missing_context_signals).parameters) == ["brief", "facts"]


# --- end to end with a fake client ------------------------------------------------------------------------------------

@pytest.fixture
def registry(tmp_path):
    rule = {"id": "NOTICE", "basis": "contract", "families": ["termination"], "question": "q", "applicability": "a",
            "context_requirements": "c", "reason": "r", "authority_ids": [], "jurisdictions": ["NY"]}
    (tmp_path / "rules.json").write_text(json.dumps({"version": "t", "rules": [rule]}), encoding="utf-8")
    (tmp_path / "authorities.json").write_text(json.dumps({"version": "t", "authorities": []}), encoding="utf-8")
    return tmp_path


class Client:
    name = "fixture"

    def __init__(self, gate, noul=.1):
        self.gate, self.noul, self.calls = gate, noul, []

    def ask(self, state, questions):
        self.calls.append({k: q for k, q in questions.items()})
        out = {}
        for key, q in questions.items():
            if q["type"] == "noul":
                out[key] = {"noul": self.noul}
            elif "assessable" in q["criteria"]:
                out[key] = {"choice": max(self.gate, key=self.gate.get), "probabilities": dict(self.gate)}
            else:
                pick = "none" if key.endswith("_support") else next(iter(q["criteria"]))
                out[key] = {"choice": pick, "probabilities": {c: (1.0 if c == pick else 0.0) for c in q["criteria"]}}
        return out

    def kinds(self):
        return [{q["type"] for q in call.values()} for call in self.calls]


def analyze(registry, client, text="[c1] Either party may terminate on notice.", brief="", facts=None):
    result = DefectDetector(client, registry).analyze(DefectInput(text=text, jurisdiction="NY", brief=brief, facts=facts or {}))
    assert result["status"] == "completed", result["findings"]
    return result["findings"][0]


def test_fragmented_gate_with_not_applicable_plurality_resolves_to_absent(registry):
    finding = analyze(registry, Client(probs(.42, .25, .33)))
    assert finding["status"] == "absent"


def test_unsupported_ic_with_assessable_plurality_is_probed_and_clean_resolves_to_absent(registry):
    client = Client(probs(.38, .14, .48), noul=.1)
    finding = analyze(registry, client)
    assert finding["status"] == "absent"
    assert any("noul" in kinds for kinds in client.kinds())


def test_probe_with_defect_signal_stays_insufficient_context_and_never_becomes_present(registry):
    finding = analyze(registry, Client(probs(.38, .14, .48), noul=.7))
    assert finding["status"] == "insufficient_context"  # defects-2.7: only a strong (>= PROBE_PROMOTE_NOUL) probe answer is promoted


def test_gate_majority_ic_is_kept(registry):
    assert analyze(registry, Client(probs(.2, .6, .2)))["status"] == "insufficient_context"


def test_stated_gap_keeps_a_minority_ic_that_would_otherwise_be_absent(registry):
    gate = probs(.45, .30, .25)
    assert analyze(registry, Client(gate))["status"] == "absent"
    signalled = analyze(registry, Client(gate), brief="The signed amendment is missing from the record.")
    assert signalled["status"] == "insufficient_context"


def test_clause_that_names_a_missing_document_is_routed_without_a_model_gate(registry):
    client = Client(probs(0, 0, 1.0))
    finding = analyze(registry, client, text="[c1] Fees are set out in Exhibit B.", facts={"missing_documents": ["Exhibit B"]})
    assert finding["status"] == "insufficient_context"
    assert not client.calls or all("assessable" not in q.get("criteria", {}) for call in client.calls for q in call.values())


# --- reason check (defects-2.4) ---------------------------------------------------------------------------------------

RULE = {"id": "X_RULE", "basis": "contract"}
PART = {"id": "c3", "text": "..."}


def test_prompt_version_is_bumped():
    assert defects.PROMPT_VERSION == "defects-2.9"


def test_reason_prompt_names_located_and_support_clauses():
    text = defects.compile_reason_prompt(RULE, PART, "c3", "c7")
    assert "c3" in text and "c7" in text and "across all of those clauses" in text


def test_reason_prompt_for_an_omission_points_at_the_whole_document():
    assert "complete document" in defects.compile_reason_prompt(RULE, PART, "missing_protection", None)


def test_reason_prompt_is_not_a_rubber_stamp():
    text = defects.compile_reason_prompt(RULE, PART, "c3", "c7").lower()
    for forbidden in ("already", "was found", "has been found", "is present", "confirm that", "established above"):
        assert forbidden not in text
    assert "otherwise select unsubstantiated" in text and "do not infer a reason from clause type alone" in text


@pytest.mark.parametrize("basis", ["brief", "drafting", "legal", "contract"])
def test_reason_prompt_is_schema_driven_not_rule_id_driven(basis):
    a = defects.compile_reason_prompt({"id": "ONE", "basis": basis}, PART, "c3", "c7")
    b = defects.compile_reason_prompt({"id": "TWO", "basis": basis}, PART, "c3", "c7")
    assert a.replace("ONE", "ID") == b.replace("TWO", "ID")


def test_reason_prompt_method_changes_with_basis_only():
    texts = {b: defects.compile_reason_prompt({"id": "R", "basis": b}, PART, "c3", None) for b in ("brief", "drafting", "legal", "contract")}
    assert len(set(texts.values())) == 4


def test_reason_is_asked_after_location_and_only_for_a_grounded_positive(registry):
    client = Client(probs(0, 0, 1.0), noul=.9)
    analyze(registry, client)
    flat = [(k, q["type"]) for call in client.calls for k, q in call.items()]
    keys = [k for k, _ in flat]
    reason = [i for i, k in enumerate(keys) if k.endswith("_reason")]
    location = [i for i, (k, t) in enumerate(flat) if t == "choice" and not k.endswith(("_reason", "_support")) and "#" not in k][1:]
    assert reason and location and min(reason) > max(location)
    reason_call = next(call for call in client.calls if any(k.endswith("_reason") for k in call))
    assert not any(k.endswith("_location") for k in reason_call)


def test_reason_is_not_asked_when_the_candidate_is_clean(registry):
    client = Client(probs(0, 0, 1.0), noul=.1)
    analyze(registry, client)
    assert not any(k.endswith("_reason") for call in client.calls for k in call)