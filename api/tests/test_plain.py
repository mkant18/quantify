"""Plain layer: exact sentences, banned words, purity, robustness."""
import copy
import re

import pytest

from api.plain import render

BANNED = ["legal-bert", "bert", "jev", "scaledown", "qwen", "cosine", "embedding", "margin",
          "synthetic", "encoder", "vector", "held-out", "cuad"]
NOTICE = ("The dispute and loss figures for this clause are made up. They are simulated to show how the "
          "tool will work and are not based on real disputes. Do not rely on them for any decision.")

CAP = "Cap On Liability"


def tm(label=CAP):
    return {"step": "type_model", "label": label, "score": 0.93}


def fm():
    return {"step": "family_match", "result": "pass", "similarity": 0.81, "margin": 0.08}


def cc(status="verified", acc=0.894, votes=None, reason=None):
    s = {"step": "crosscheck", "status": status}
    if acc is not None:
        s["held_out_accuracy"] = acc
    if votes is not None:
        s["votes"] = votes
    if reason is not None:
        s["reason"] = reason
    return s


def clause(steps, **outcome):
    o = {"flagged": True, "method": "embedding", "clause_type": CAP, "unusual_wording": False,
         "synthetic_outcomes": True, "abstain_reason": None}
    o.update(outcome)
    return {"position": 0, "steps": steps, "outcome": o}


def absent(reason, steps=()):
    return {"position": 0, "steps": list(steps),
            "outcome": {"flagged": False, "abstain_reason": reason}}


def trace(*clauses, outcome="ok", **kw):
    return {"schema": 1, "outcome": outcome, "clauses": list(clauses), **kw}


ACC = "in tests on public contracts"
HIGH = ("This looks like a cap on liability clause. Two independent checks agreed on the clause type; in tests "
        "on public contracts that kind of result was right 89% of the time. Its wording is close to a known "
        "group of real clauses.")
UNUSUAL = ("This looks like a cap on liability clause, but it is worded unlike the examples we hold. Two "
           "independent checks agreed on the clause type (89% right in tests on public contracts); the "
           "comparison to known wording is loose.")
TYPE_ONLY = ("This looks like a cap on liability clause. Two independent checks agreed on the clause type "
             "(89% right in tests on public contracts). We could not compare its wording this time, so the "
             "example shown is the most common wording of this type, not a match to your draft.")
CLOSE = "Its wording is close to a known group of real clauses."
LOOSE = "It is worded unlike the examples we hold, so the comparison to known wording is loose."
NOCMP = ("We could not compare its wording this time, so the example shown is the most common wording of "
         "this type, not a match to your draft.")


def mod(reason_text, wording):
    return f"This looks like a cap on liability clause. {reason_text}, so this rests on one check only. {wording}"


DEFAULT_ABSTAIN = "Nothing flagged here. This clause does not closely resemble any of the clause types we track."
NOFAM = ("Nothing flagged here. It reads as a cap on liability clause, and we hold no close example of that "
         "type to compare it with.")


def rej(x):
    return ("Nothing flagged here. Our first check suggested a cap on liability clause, but a second check "
            f"disagreed and {x}, so we are not flagging it.")


# (id, clause, headline, confidence, text, notice)
CASES = [
    ("high", clause([tm(), fm(), cc()]), "Cap on liability", "High", HIGH, NOTICE),
    ("fairly_unusual", clause([tm(), fm(), cc()], unusual_wording=True), "Cap on liability", "Fairly high",
     UNUSUAL, NOTICE),
    ("fairly_type_only", clause([tm(), cc()], method="type_only"), "Cap on liability", "Fairly high",
     TYPE_ONLY, NOTICE),
    ("mod_no_answer", clause([tm(), cc("single_model", None, reason="no_answer")]), "Cap on liability",
     "Moderate", mod("The second check did not finish this time", CLOSE), NOTICE),
    ("mod_spend_cap", clause([tm(), cc("single_model", None, reason="spend_cap")]), "Cap on liability",
     "Moderate", mod("The second check was skipped because this month's budget for paid checks is used up",
                     CLOSE), NOTICE),
    ("mod_rate_limit", clause([tm(), cc("single_model", None, reason="rate_limit")]), "Cap on liability",
     "Moderate", mod("The second check was skipped because the service was busy", CLOSE), NOTICE),
    ("mod_over_limit", clause([tm(), cc("single_model", None, reason="over_limit")]), "Cap on liability",
     "Moderate", mod("The second check was skipped because this section already had many flagged clauses",
                     CLOSE), NOTICE),
    ("mod_missing_step", clause([tm()]), "Cap on liability", "Moderate",
     mod("The second check did not finish this time", CLOSE), NOTICE),
    ("mod_unusual", clause([tm()], unusual_wording=True), "Cap on liability", "Moderate",
     mod("The second check did not finish this time", LOOSE), NOTICE),
    ("mod_type_only", clause([tm()], method="type_only"), "Cap on liability", "Moderate",
     mod("The second check did not finish this time", NOCMP), NOTICE),
    ("mod_no_type_model", clause([fm()]), "Cap on liability", "Moderate",
     mod("Only the wording comparison ran this time", CLOSE), NOTICE),
    ("low", clause([tm(), fm(), cc("divergent", 0.453, votes={"jev": "Non-Compete"})]), "Cap on liability",
     "Low", "This looks like a cap on liability clause, but a second check read it as a non-compete clause. "
     "In tests, when the two disagreed, the first was right 45% of the time. Worth a lawyer's look.", NOTICE),
    ("very_low", clause([], method="keyword", synthetic_outcomes=False), "Cap on liability", "Very low",
     "This may be a cap on liability clause. Our main checks were not available, so this rests only on key "
     "words in the text. Treat it as a prompt to look, not a finding.", None),
    ("abs_short", absent("too_short"), "Not checked", None,
     "Not checked: this is a heading or a fragment too short to assess.", None),
    ("abs_floor", absent("below_floor_any_type", [tm()]), "Nothing flagged", None, DEFAULT_ABSTAIN, None),
    ("abs_nofam_floor", absent("no_family_of_type_at_floor", [tm()]), "Nothing flagged", None, NOFAM, None),
    ("abs_nofam", absent("no_family_of_type", [tm()]), "Nothing flagged", None, NOFAM, None),
    ("abs_noest", absent("no_estimate", [tm()]), "Nothing flagged", None, NOFAM, None),
    ("abs_noest_nolabel", absent("no_estimate"), "Nothing flagged", None, DEFAULT_ABSTAIN, None),
    ("abs_rej_nomatch", absent("crosscheck_rejected", [tm(), fm()]), "Nothing flagged", None,
     rej("the wording gave no strong match"), None),
    ("abs_rej_nocompare", absent("crosscheck_rejected", [tm()]), "Nothing flagged", None,
     rej("the wording could not be compared"), None),
    ("abs_rej_nolabel", absent("crosscheck_rejected"), "Nothing flagged", None,
     "Nothing flagged here. Our first check suggested a clause type we track, but a second check disagreed "
     "and the wording could not be compared, so we are not flagging it.", None),
    ("abs_fm", absent("force_majeure_guard"), "Nothing flagged", None,
     "Nothing flagged here. This reads as a clause about events outside the parties' control, not a limit on "
     "liability.", None),
    ("abs_nocut", absent("no_family_above_cut"), "Nothing flagged", None, DEFAULT_ABSTAIN, None),
    ("abs_nokw", absent("no_keyword"), "Nothing flagged", None, DEFAULT_ABSTAIN, None),
    ("abs_none", absent(None), "Nothing flagged", None, DEFAULT_ABSTAIN, None),
    ("abs_unknown", absent("brand_new_code"), "Nothing flagged", None, DEFAULT_ABSTAIN, None),
]


@pytest.mark.parametrize("cl,headline,conf,text,notice", [c[1:] for c in CASES], ids=[c[0] for c in CASES])
def test_clause_exact(cl, headline, conf, text, notice):
    out = render(trace(cl))["clauses"][0]
    assert out == {"headline": headline, "confidence": conf, "text": text, "notice": notice}


def test_article_rule():
    t = trace(clause([], clause_type="Exclusivity"),
              clause([], clause_type="Non-Compete"))
    a, b = (c["text"] for c in render(t)["clauses"])
    assert "an exclusivity clause" in a and "a non-compete clause" in b


RUN_FEW = "Running with fewer checks"
RUNS = [
    ("model_unavailable", trace(outcome="model_unavailable"),
     {"headline": "We could not check this text",
      "text": "We could not check this text because one of our models is not available right now. Nothing was "
              "guessed.", "next": "Please try again in a few minutes."}),
    ("error", trace(outcome="error"),
     {"headline": "We could not check this text",
      "text": "Something went wrong on our side before the check finished. Nothing was guessed.",
      "next": "Please try again. If it keeps happening, send us the reference below."}),
    ("spend_cap", trace(fallback_reason="spend_cap"),
     {"headline": RUN_FEW, "text": "This month's budget for paid checks is used up, so wording was not "
      "compared and the second check was skipped. Results are less certain until next month.", "next": None}),
    ("credit", trace(fallback_reason="credit_out_402"),
     {"headline": RUN_FEW, "text": "The wording comparison is not available right now, so clauses were "
      "identified by type only. Results are less certain.", "next": None}),
    ("no_embedder", trace(fallback_reason="no_embedder"),
     {"headline": RUN_FEW, "text": "The wording comparison is not available right now, so clauses were "
      "identified by type only. Results are less certain.", "next": None}),
]
KEYWORDS = {"headline": "Running on key words only",
            "text": "Our main checks are not available right now, so results rest only on key words in the "
                    "text. Treat them as prompts to look, not findings.", "next": None}
RUNS += [("no_type_model", trace(fallback_reason="no_type_model"), KEYWORDS),
         ("no_estimates", trace(fallback_reason="no_estimates"), KEYWORDS),
         ("path_keyword", trace(path="keyword"), KEYWORDS),
         ("path_memory_keyword", trace(path="memory_keyword"), KEYWORDS),
         ("keyword_beats_no_embedder", trace(path="keyword", fallback_reason="no_embedder"), KEYWORDS),
         ("plain_ok", trace(path="embedding"), None),
         ("unknown_fallback", trace(fallback_reason="mystery"), None)]


@pytest.mark.parametrize("t,expected", [r[1:] for r in RUNS], ids=[r[0] for r in RUNS])
def test_run_exact(t, expected):
    assert render(t)["run"] == expected


def _strings():
    for _, cl, *_ in CASES:
        yield from render(trace(cl))["clauses"][0].values()
    for _, t, _ in RUNS:
        r = render(t)["run"]
        if r:
            yield from r.values()


def test_no_banned_words_and_no_percent_when_unmeasured():
    for s in filter(None, _strings()):
        assert not [w for w in BANNED if w in s.lower()], s
    for name, cl, *_ in CASES:
        if name.startswith(("mod_", "very_low")):
            out = render(trace(cl))["clauses"][0]
            assert not re.search(r"\d\s*%", out["text"]), out["text"]


def test_pure_and_does_not_mutate():
    t = trace(*[c[1] for c in CASES], fallback_reason="spend_cap")
    before = copy.deepcopy(t)
    first = render(t)
    assert t == before
    assert render(copy.deepcopy(t)) == first
    assert len(first["clauses"]) == len(CASES)


@pytest.mark.parametrize("t", [
    {},
    {"schema": 1},
    {"schema": 1, "outcome": "ok", "clauses": [{"steps": [], "outcome": {"flagged": True}}]},
    {"schema": 1, "outcome": "ok", "clauses": [{}]},
    {"schema": 1, "outcome": None, "clauses": None},
    {"schema": 1, "outcome": "ok", "clauses": [{"steps": None, "outcome": None}]},
    {"schema": 1, "outcome": "ok", "clauses": [{"steps": [{"step": "crosscheck"}, {}, None],
                                                "outcome": {"flagged": True, "method": "keyword",
                                                            "clause_type": None}}]},
    {"schema": 1, "outcome": "ok", "clauses": [{"steps": [{"step": "crosscheck", "status": "divergent",
                                                           "votes": None, "held_out_accuracy": None}],
                                                "outcome": {"flagged": True, "clause_type": "Zzz"}}]},
])
def test_robust(t):
    out = render(t)
    assert len(out["clauses"]) == len(t.get("clauses") or [])


def test_verified_without_accuracy_is_grammatical():
    for kw, steps in [({}, [tm(), cc(acc=None)]), ({"unusual_wording": True}, [tm(), cc(acc=None)]),
                      ({"method": "type_only"}, [tm(), cc(acc=None)])]:
        text = render(trace(clause(steps, **kw)))["clauses"][0]["text"]
        assert "%" not in text and "None" not in text and "()" not in text and " ." not in text
        assert "Two independent checks agreed on the clause type" in text
    low = render(trace(clause([tm(), cc("divergent", None, votes={"j": "Non-Compete"})])))["clauses"][0]
    assert low["confidence"] == "Low" and "%" not in low["text"] and "None" not in low["text"]


def test_flagged_outcome_without_the_synthetic_key_still_carries_the_notice():
    cl = clause([tm(), fm(), cc()])
    del cl["outcome"]["synthetic_outcomes"]
    assert render(trace(cl))["clauses"][0]["notice"] == NOTICE


@pytest.mark.parametrize("bad", [89.4, -0.1, float("nan"), float("inf"), True, "0.9"])
def test_out_of_range_accuracy_falls_back_to_the_no_accuracy_wording(bad):
    for cl in (clause([tm(), fm(), cc(acc=bad)]), clause([tm(), cc("divergent", bad, votes={"j": "Non-Compete"})])):
        text = render(trace(cl))["clauses"][0]["text"]
        assert "%" not in text and "()" not in text and " ." not in text


@pytest.mark.parametrize("label", ["Cap   On\nLiability", "  cap\ton  liability "])
def test_label_whitespace_is_collapsed(label):
    out = render(trace(clause([tm(label)], clause_type=label)))["clauses"][0]
    assert "a cap on liability clause" in out["text"]


def test_no_output_string_has_none_double_space_or_newline():
    for _, cl, *_ in CASES:
        for s in filter(None, render(trace(cl))["clauses"][0].values()):
            assert "None" not in s and "  " not in s and "\n" not in s, s
