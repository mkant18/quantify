"""defects-2.8: schema-driven select-laggard demotion and the pairwise conflict question for intra-clause (self) pairs.
Synthetic fixtures only: fake clients, no model, no network."""
from __future__ import annotations

import inspect

import pytest

from pipeline import cross_clause, defects as D
from pipeline.eval.common import clauses
from pipeline.tests.test_defects_27 import Client, rule, run

SELF = ("Lessor may terminate a lease for unpaid rent only if the rent remains unpaid 10 days after written notice to Lessee. "
        "Lessor may terminate the lease immediately when rent is not received by the first of the month.")


def test_prompt_version_and_laggard_constants():
    assert D.PROMPT_VERSION == "defects-2.9"
    assert D.SELECT_LAGGARD_RATIO == 0.5
    assert D.SELECT_LAGGARD_FLOOR == 0.20


# ---------------------------------------------------------------- laggards
def ans(**p):
    return {"probabilities": p}


def test_laggard_is_a_rule_under_half_the_leader():
    assert D.select_laggards(ans(A=.4, B=.1, several_distinct=.3), ["A", "B"], .5, .2) == ["B"]


def test_comparable_masses_keep_every_rule():
    assert D.select_laggards(ans(A=.4, B=.25), ["A", "B"], .5, .2) == []


def test_leader_below_floor_demotes_nothing():
    assert D.select_laggards(ans(A=.15, B=.01), ["A", "B"], .5, .2) == []


def test_ratio_zero_disables():
    assert D.select_laggards(ans(A=.9, B=.0), ["A", "B"], 0.0, .2) == []


def test_only_listed_rules_are_compared_and_missing_mass_is_zero():
    assert D.select_laggards(ans(A=.5, several_distinct=.9), ["A", "B"], .5, .2) == ["B"]


def test_laggard_logic_has_no_rule_id_branching():
    src = inspect.getsource(D.select_laggards) + inspect.getsource(D.DefectDetector.select_rules)
    assert "select_laggards" in src and "rule_id\"] == \"" not in src and "rule_id\"] == '" not in src


def test_fingerprint_covers_laggard_knobs(tmp_path, monkeypatch):
    from pipeline.tests.test_defects_27 import make_registry
    reg = make_registry(tmp_path, [rule()])
    a = D.DefectDetector(Client(), reg).fingerprint
    monkeypatch.setattr(D, "SELECT_LAGGARD_RATIO", 0.3)
    assert D.DefectDetector(Client(), reg).fingerprint != a
    monkeypatch.setattr(D, "SELECT_LAGGARD_RATIO", 0.5)
    monkeypatch.setattr(D, "SELECT_LAGGARD_FLOOR", 0.3)
    assert D.DefectDetector(Client(), reg).fingerprint != a


class SelectClient(Client):
    def __init__(self, masses, **kw):
        super().__init__(**kw)
        self.masses = masses

    def ask(self, state, questions):
        out = super().ask(state, {k: q for k, q in questions.items() if not k.split("#")[0].startswith("select_")})
        for key, q in questions.items():
            if key.split("#")[0].startswith("select_"):
                probs = {c: self.masses.get(c, 0.0) for c in q["criteria"]}
                top = max(probs, key=probs.get)
                out[key] = {"choice": top, "probabilities": probs}
        self.calls.append(dict(questions))
        return out


def run_brief(tmp_path, client, rules):
    from pipeline.defects import DefectDetector, DefectInput
    from pipeline.tests.test_defects_27 import make_registry
    r = DefectDetector(client, make_registry(tmp_path, rules)).analyze(
        DefectInput(text="Payment is due on the first.", jurisdiction="NY", brief="Payment terms apply to both rules.", facts={}))
    assert r["status"] == "completed"
    return r, {(f["rule_id"], f["clause_id"]): f for f in r["findings"]}


def sibling_rules():
    return [rule("RULE_A", basis="brief", families=("payment",)), rule("RULE_B", basis="brief", families=("payment",))]


def test_select_demotes_a_laggard_when_no_option_is_picked(tmp_path):
    client = SelectClient({"RULE_A": .45, "RULE_B": .1, D.SEVERAL: .45})
    _, found = run_brief(tmp_path, client, sibling_rules())
    assert found[("RULE_A", "c1")]["status"] == "present"
    assert found[("RULE_B", "c1")]["status"] == "absent"


def test_select_keeps_both_when_masses_are_comparable(tmp_path):
    client = SelectClient({"RULE_A": .3, "RULE_B": .25, D.SEVERAL: .45})
    _, found = run_brief(tmp_path, client, sibling_rules())
    assert found[("RULE_A", "c1")]["status"] == "present" and found[("RULE_B", "c1")]["status"] == "present"


def test_select_laggard_can_be_disabled(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "SELECT_LAGGARD_RATIO", 0.0)
    client = SelectClient({"RULE_A": .45, "RULE_B": .1, D.SEVERAL: .45})
    _, found = run_brief(tmp_path, client, sibling_rules())
    assert found[("RULE_B", "c1")]["status"] == "present"


# ---------------------------------------------------------------- self pair
def test_self_pair_prompt_shows_the_one_clause_twice_framed():
    parts = clauses(SELF)
    found = cross_clause.find_conflict_candidates(parts)
    selfs = [c for c in found if c.clause_a == c.clause_b and c.precedence_status == "unresolved"]
    assert selfs, "fixture must yield an intra-clause candidate"
    q = D.compile_pair_prompt(found, rule(), parts[0], parts)
    assert "10 days after written notice" in q and "immediately when rent is not received" in q
    assert "two statements inside the one clause" in q


def test_self_pair_question_is_asked_for_a_below_cut_target(tmp_path):
    client = Client(noul=.3, pair=.8)
    _, found = run(tmp_path, client, text=SELF)
    assert len(client.asked("_pair")) == 1
    assert found[("TERM_X", "c1")]["status"] == "present"
