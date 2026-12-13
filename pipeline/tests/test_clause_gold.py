"""Clause-level gold: loader, counts-only metric, firewall, and gate rule 15. No database, no spend."""
import copy

import pytest

from pipeline.eval import gate
from pipeline.link.clause_gold import check_gold, load_clause_gold, score_clause_links

GOLD = load_clause_gold()


def _pred(r):
    return {"channel": "analogy", "litigation": r["litigation"], "clause_id": r["clause_id"]}


def test_gold_sizes_match_the_reviewed_package():
    assert len(GOLD["contract_links"]) == 14
    assert len(GOLD["analogy_positive"]) == 20
    assert len(GOLD["analogy_rejected"]) == 7
    assert len({r["clause_id"] for r in GOLD["analogy_rejected"]}) == 6


def test_withheld_cases_and_unlinked_contracts_are_not_positive():
    cases = {r["litigation"] for r in GOLD["analogy_positive"]}
    assert not cases & {"kimble-marvel-post-patent-royalties", "mdy-blizzard-license-scope-software-terms"}
    assert 367 not in {r["contract_id"] for r in GOLD["contract_links"]}  # withheld, version unresolved


def test_a_clause_can_be_negative_for_one_case_and_positive_for_another():
    pos = {(r["litigation"], r["clause_id"]) for r in GOLD["analogy_positive"]}
    neg = {(r["litigation"], r["clause_id"]) for r in GOLD["analogy_rejected"]}
    assert ("cincom-novelis-software-license-merger", 60461) in pos
    assert ("mdy-blizzard-license-scope-software-terms", 60461) in neg and not pos & neg


def test_analogies_are_firewalled_from_actual_links():
    assert all(r["channel"] == "analogy" for r in GOLD["analogy_positive"] + GOLD["analogy_rejected"])
    assert all(r["channel"] == "actual" and r["clause_id"] is None for r in GOLD["contract_links"])
    bad = copy.deepcopy(GOLD)
    bad["analogy_positive"][0]["attribution"] = {"judge_type": "model"}
    with pytest.raises(ValueError, match="firewalled"):
        check_gold(bad)
    row = GOLD["contract_links"][0]  # an analogy prediction is never scored against contract-level gold
    pred = {"channel": "analogy", "litigation": row["litigation"], "clause_id": 1, "contract_id": row["contract_id"]}
    got = score_clause_links(GOLD, [pred])
    assert got["actual"]["contract_consistent"] == 0 and got["analogy"]["unjudged"] == 1


def test_counts_only_and_unjudged_is_not_wrong():
    pos, neg = GOLD["analogy_positive"][0], GOLD["analogy_rejected"][0]
    preds = [_pred(pos), _pred(pos), _pred(neg),  # duplicate counts once
             {"channel": "analogy", "litigation": "unreviewed-case", "clause_id": 1}]
    result = score_clause_links(GOLD, preds)
    a = result["analogy"]
    assert (a["confirmed"], a["rejected_hit"], a["unjudged"], a["missed"]) == (1, 1, 1, 19)
    assert result["claims_rates"] is False


def test_actual_channel_is_contract_level():
    row = GOLD["contract_links"][0]
    other = next(r["contract_id"] for r in GOLD["contract_links"]
                 if r["litigation"] != row["litigation"] and r["contract_id"] != row["contract_id"])
    base = {"channel": "actual", "litigation": row["litigation"]}
    got = score_clause_links(GOLD, [{**base, "clause_id": 5, "contract_id": row["contract_id"]},
                                    {**base, "clause_id": 6, "contract_id": other},
                                    {**base, "clause_id": 7}])["actual"]
    assert (got["contract_consistent"], got["contract_inconsistent"], got["unjudged"], got["missed_contract_links"]) == (1, 1, 1, 13)


def test_unknown_channel_is_an_error():
    with pytest.raises(ValueError):
        score_clause_links(GOLD, [{"channel": "mixed", "litigation": "x", "clause_id": 1}])


def test_gate_rule_15():
    t = gate.START
    assert gate.clause_rule(None, t)["status"] == "not applicable"
    good = [_pred(r) for r in GOLD["analogy_positive"][:5]]
    base = score_clause_links(GOLD, good)
    judge = lambda cand, tt=t: gate.clause_rule({"baseline": base, "candidate": score_clause_links(GOLD, cand)}, tt)["status"]
    assert judge(good) == "pass"
    assert judge(good + [_pred(GOLD["analogy_rejected"][0])]) == "fail"  # a new reviewer-rejected hit
    assert judge(good[:4]) == "fail"  # lost a confirmed match
    assert judge(good + [_pred(GOLD["analogy_positive"][5])]) == "pass"
    assert judge(good[:4], {**t, "clause_confirmed_drop": 1}) == "pass"


def test_two_actual_predictions_in_one_litigation_are_order_independent():
    # clause_id is None for every actual prediction, so the contract must be part of the de-dup key
    row = GOLD["contract_links"][0]
    wrong = {"channel": "actual", "litigation": row["litigation"], "clause_id": None, "contract_id": 999999}
    right = {"channel": "actual", "litigation": row["litigation"], "clause_id": None, "contract_id": row["contract_id"]}
    forward = score_clause_links(GOLD, [wrong, right])["actual"]
    backward = score_clause_links(GOLD, [right, wrong])["actual"]
    assert forward == backward
    assert (forward["contract_consistent"], forward["contract_inconsistent"]) == (1, 1)
