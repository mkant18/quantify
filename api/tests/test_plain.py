"""Plain layer: exact sentences, banned words, purity, robustness."""
import copy
import json
import re
from pathlib import Path

import pytest

import api.plain
from api.plain import render
from api.repo import _KEYWORDS
from pipeline.link.patterns import DEMO_TYPES
from pipeline.stats.synthetic import TYPES

BANNED = ["legal-bert", "bert", "jev", "scaledown", "qwen", "cosine", "embedding", "margin",
          "synthetic", "encoder", "vector", "held-out", "cuad"]
NOTICE = ("The dispute and loss figures for this clause are made up: we invented them to show how the "
          "tool will work, and they are not based on real disputes. Do not rely on them for any decision.")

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
CAPT = ("a cap on liability clause "
        "(terms that limit how much a party can be made to pay if something goes wrong)")
HIGH = (f"This looks like {CAPT}, and two independent readings of the clause agreed on its type; in tests "
        "on public contracts that kind of result was right 89% of the time. Its wording is close to a known "
        "group of real clauses.")
UNUSUAL = (f"This looks like {CAPT}, and two independent readings of the clause agreed on its type (89% "
           "right in tests on public contracts). It is worded unlike the real clauses we hold, so the "
           "comparison to known wording is loose.")
TYPE_ONLY = (f"This looks like {CAPT}, and two independent readings of the clause agreed on its type (89% "
             "right in tests on public contracts). We could not compare its wording this time, so the sample "
             "wording in the details is the most common wording of this type, not a match to your draft.")
CLOSE = "Its wording is close to a known group of real clauses."
LOOSE = "It is worded unlike the real clauses we hold, so the comparison to known wording is loose."
NOCMP = ("We could not compare its wording this time, so the sample wording in the details is the most common "
         "wording of this type, not a match to your draft.")


def mod(reason_text, wording):
    return f"This looks like {CAPT}, but {reason_text}. {wording}"


MOD_NA = "a second, independent reading of the clause type did not finish this time, so this rests on one reading only"
DEFAULT_ABSTAIN = "Nothing flagged here. The check did not return a wording-family flag."
NOFAM_PLAIN = "The wording check did not select a family for a flag."
NOFAM = f"The clause appears to be {CAPT}. {NOFAM_PLAIN}"
NOEST = "The check could not provide a dispute or loss estimate for this clause."


def rej(x):
    return (f"Nothing flagged here. Our first reading of the clause type suggested {CAPT}, but a second, "
            f"independent reading disagreed and {x}, so we are not flagging it.")


# (id, clause, headline, confidence, text, notice)
CASES = [
    ("high", clause([tm(), fm(), cc()]), "Cap on liability", "High", HIGH, NOTICE),
    ("fairly_unusual", clause([tm(), fm(), cc()], unusual_wording=True), "Cap on liability", "Fairly high",
     UNUSUAL, NOTICE),
    ("fairly_type_only", clause([tm(), cc()], method="type_only"), "Cap on liability", "Fairly high",
     TYPE_ONLY, NOTICE),
    ("mod_no_answer", clause([tm(), cc("single_model", None, reason="no_answer")]), "Cap on liability",
     "Moderate", mod(MOD_NA, CLOSE), NOTICE),
    ("mod_spend_cap", clause([tm(), cc("single_model", None, reason="spend_cap")]), "Cap on liability",
     "Moderate", mod("a second, independent reading of the clause type was skipped because this month's budget for paid "
                     "checks is used up, so this rests on one reading only", CLOSE), NOTICE),
    ("mod_rate_limit", clause([tm(), cc("single_model", None, reason="rate_limit")]), "Cap on liability",
     "Moderate", mod("a second, independent reading of the clause type was skipped because the service was busy, so this "
                     "rests on one reading only", CLOSE), NOTICE),
    ("mod_over_limit", clause([tm(), cc("single_model", None, reason="over_limit")]), "Cap on liability",
     "Moderate", mod("a second, independent reading of the clause type was skipped because this section already had many "
                     "flagged clauses, so this rests on one reading only", CLOSE), NOTICE),
    ("mod_missing_step", clause([tm()]), "Cap on liability", "Moderate",
     mod(MOD_NA, CLOSE), NOTICE),
    ("mod_unusual", clause([tm()], unusual_wording=True), "Cap on liability", "Moderate",
     mod(MOD_NA, LOOSE), NOTICE),
    ("mod_type_only", clause([tm()], method="type_only"), "Cap on liability", "Moderate",
     mod(MOD_NA, NOCMP), NOTICE),
    ("mod_no_type_model", clause([fm()]), "Cap on liability", "Moderate",
     mod("only the comparison of its wording with real clauses ran this time, so this rests on that comparison "
                     "alone", CLOSE), NOTICE),
    ("low", clause([tm(), fm(), cc("divergent", 0.453, votes={"jev": "Non-Compete"})]), "Cap on liability",
     "Low", f"This looks like {CAPT}, but a second, independent reading of the clause type took it for a "
     "non-compete clause (terms that bar a party from competing with the other party). In tests, when the two "
     "readings disagreed, the first was right 45% of the time, so this is worth a lawyer's look.", NOTICE),
    ("very_low", clause([], method="keyword", synthetic_outcomes=False), "Cap on liability", "Very low",
     f"This may be {CAPT}, but our main checks were not available, so this rests only on key "
     "words in the text. Treat it as a prompt to look, not a finding.", None),
    ("abs_short", absent("too_short"), "Not checked", None,
     "This is a heading or a fragment too short to assess.", None),
    ("abs_floor", absent("below_floor_any_type", [tm()]), "No wording-family match", None,
     "This wording fell below the initial similarity threshold.", None),
    ("abs_nofam_floor", absent("no_family_of_type_at_floor", [tm()]), "No wording-family match", None, NOFAM, None),
    ("abs_nofam", absent("no_family_of_type", [tm()]), "No wording-family match", None, NOFAM, None),
    ("abs_noest", absent("no_estimate", [tm()]), "No estimate available", None, NOEST, None),
    ("abs_noest_nolabel", absent("no_estimate"), "No estimate available", None, NOEST, None),
    ("abs_rej_nomatch", absent("crosscheck_rejected", [tm(), fm()]), "Nothing flagged", None,
     rej("its wording gave no strong match to real clauses"), None),
    ("abs_rej_nocompare", absent("crosscheck_rejected", [tm()]), "Nothing flagged", None,
     rej("its wording could not be compared with real clauses"), None),
    ("abs_rej_nolabel", absent("crosscheck_rejected"), "Nothing flagged", None,
     "Nothing flagged here. Our first reading of the clause type suggested a clause type we track, but a "
     "second, independent reading disagreed and its wording could not be compared with real clauses, so we "
     "are not flagging it.", None),
    ("abs_fm", absent("force_majeure_guard"), "Nothing flagged", None,
     "Nothing flagged here. This reads as a clause about events outside the parties' control, not a limit on "
     "liability.", None),
    ("abs_nocut", absent("no_family_above_cut"), "No wording-family match", None, NOFAM_PLAIN, None),
    ("abs_nokw", absent("no_keyword"), "Nothing flagged", None, "The keyword check did not return a flag.", None),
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
    assert "an exclusivity clause (" in a and "a non-compete clause (" in b


RUN_FEW = "Running with fewer checks"
RUNS = [
    ("model_unavailable", trace(outcome="model_unavailable"),
     {"headline": "We could not check this text",
      "text": "A service we rely on to read the text is not available right now, so nothing was guessed.",
      "next": "Please try again in a few minutes."}),
    ("error", trace(outcome="error"),
     {"headline": "We could not check this text",
      "text": "Something went wrong on our side before the check finished, so nothing was guessed.",
      "next": "Please try again. If it keeps happening, send us the reference below."}),
    ("spend_cap", trace(fallback_reason="spend_cap"),
     {"headline": RUN_FEW, "text": "This month's budget for paid checks is used up, so wording was not "
      "compared with real clauses and the second, independent reading of each clause type was skipped. Results "
      "are less certain until next month.", "next": None}),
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
        assert "two independent readings of the clause agreed on its type" in text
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


def sentences(s):
    return len(re.findall(r"[.!?](?=\s|$)", s))


def test_sentence_counts():
    for s in filter(None, _strings()):
        assert sentences(s) <= 2, s
        assert not re.search(r"\d", re.sub(r"\b\d{1,3}%", "", s)), s  # only the measured percentage carries a digit
    runs = {name: render(t)["run"] for name, t, _ in RUNS}
    assert sentences(runs["model_unavailable"]["text"]) == 1
    assert sentences(runs["error"]["text"]) == 1


CUAD_LABELS = [
    "Affiliate License-Licensee", "Affiliate License-Licensor", "Anti-Assignment", "Audit Rights",
    "Cap On Liability", "Change Of Control", "Competitive Restriction Exception", "Covenant Not To Sue",
    "Exclusivity", "Governing Law", "Insurance", "Ip Ownership Assignment", "Irrevocable Or Perpetual License",
    "Joint Ip Ownership", "License Grant", "Liquidated Damages", "Minimum Commitment", "Most Favored Nation",
    "No-Solicit Of Customers", "No-Solicit Of Employees", "Non-Compete", "Non-Disparagement",
    "Non-Transferable License", "Post-Termination Services", "Price Restrictions", "Revenue/Profit Sharing",
    "Rofr/Rofo/Rofn", "Source Code Escrow", "Termination For Convenience", "Third Party Beneficiary",
    "Uncapped Liability", "Unlimited/All-You-Can-Eat-License", "Volume Restriction", "Warranty Duration"]
LABELS = list(dict.fromkeys([*CUAD_LABELS, *_KEYWORDS, *DEMO_TYPES, *TYPES]))


def gloss(label):
    return api.plain._GLOSS[" ".join(label.split()).lower()]


def _paths(label):
    """(id, clause, has_pct, other_label)"""
    other = LABELS[(LABELS.index(label) + 1) % len(LABELS)]
    kw = {"clause_type": label}
    out = [
        ("high", clause([tm(label), fm(), cc()], **kw), True, None),
        ("unusual", clause([tm(label), fm(), cc()], unusual_wording=True, **kw), True, None),
        ("type_only", clause([tm(label), cc()], method="type_only", **kw), True, None),
        ("divergent_pct", clause([tm(label), fm(), cc("divergent", 0.453, votes={"j": other})], **kw), True, other),
        ("divergent", clause([tm(label), fm(), cc("divergent", None, votes={"j": other})], **kw), False, other),
        ("keyword", clause([], method="keyword", synthetic_outcomes=False, **kw), False, None),
        ("nofam", absent("no_family_of_type", [tm(label)]), False, None),
        ("rej_nomatch", absent("crosscheck_rejected", [tm(label), fm()]), False, None),
        ("rej_nocompare", absent("crosscheck_rejected", [tm(label)]), False, None),
    ]
    for reason in ("no_answer", "spend_cap", "rate_limit", "over_limit"):
        for wname, wkw in (("close", {}), ("loose", {"unusual_wording": True}), ("type_only", {"method": "type_only"})):
            out.append((f"mod_{reason}_{wname}",
                        clause([tm(label), cc("single_model", None, reason=reason)], **wkw, **kw), False, None))
    return out


@pytest.mark.parametrize("label", LABELS)
def test_every_label_on_every_path(label):
    for pid, cl, has_pct, other in _paths(label):
        text = render(trace(cl))["clauses"][0]["text"]
        assert sentences(text) <= 2, (pid, text)
        assert not [w for w in BANNED if w in text.lower()], (pid, text)
        rest = re.sub(r"\b\d{1,3}%", "", text) if has_pct else text
        assert not re.search(r"\d", rest) and (has_pct or "%" not in text), (pid, text)
        assert gloss(label) in text, (pid, text)
        if other:
            assert gloss(other) in text, (pid, text)


def test_label_coverage():
    assert len(CUAD_LABELS) == 34
    missing = [x for x in LABELS if " ".join(x.split()).lower() not in api.plain._GLOSS]
    assert not missing
    meta = Path(api.plain.__file__).parent / "models" / "legal-bert-cuad-int8" / "meta.json"
    if meta.exists():
        assert json.loads(meta.read_text(encoding="utf-8"))["labels"] == sorted(CUAD_LABELS)


def test_gloss_values_are_plain():
    assert len(api.plain._GLOSS) == 37
    for k, g in api.plain._GLOSS.items():
        assert not re.search(r"\d|%|[.?!]", g), k
        assert not [w for w in BANNED if w in g.lower()], k
        assert not [w for w in ["model", "accuracy", "probab", "statistic", "percent", "score", "confidence",
                                "similar"] if w in g.lower()], k
        assert g[0].islower(), k


def test_unknown_label_is_bare():
    out = render(trace(clause([], clause_type="Zzz")))["clauses"][0]
    assert "a zzz clause" in out["text"] and "(" not in out["text"]


# ---- schema 2: diagnostics, defect summary, precedent rerank ------------------------------------------------------------------

REASONS = ["missing_key", "spend_cap", "credit_out_402", "timeout", "db_offline", "hosted_only_no_local_fallback", "rate_limit_429",
           "model_unavailable_404", "malformed_response", "budget_exceeded", "backend_error", "missing_budget_or_key"]


def test_every_canonical_reason_code_has_a_description():
    from pipeline.trace import REASON_CODES
    assert set(REASONS) == set(REASON_CODES) == set(api.plain.REASON_DESCRIPTIONS)


@pytest.mark.parametrize("reason", REASONS)
def test_render_diagnostic_is_plain_for_every_reason(reason):
    out = api.plain.render_diagnostic({"stage": "embedding", "reason": reason, "recoverable": True, "status_code": 429,
                                       "detail_class": "HTTPStatusError"})
    assert set(out) == {"reason", "headline", "text", "next", "recoverable"} and out["reason"] == reason
    assert all(isinstance(out[k], str) and out[k] for k in ("headline", "text", "next")) and out["recoverable"] is True
    for s in (out["headline"], out["text"], out["next"]):
        assert not [w for w in BANNED if w in s.lower()], s
        assert not re.search(r"\d|None|HTTPStatusError|embedding", s), s  # no status codes, class names or internals
        assert "  " not in s and "\n" not in s
    assert sentences(out["text"]) <= 2 and sentences(out["next"]) <= 2


def test_render_diagnostic_recoverable_follows_the_record_else_the_default():
    assert api.plain.render_diagnostic({"reason": "timeout"})["recoverable"] is True
    assert api.plain.render_diagnostic({"reason": "missing_key"})["recoverable"] is False
    assert api.plain.render_diagnostic({"reason": "timeout", "recoverable": False})["recoverable"] is False
    assert api.plain.render_diagnostic({"reason": "missing_key", "recoverable": "yes"})["recoverable"] is False


@pytest.mark.parametrize("bad", [None, {}, {"reason": "brand_new"}, {"reason": None}, "timeout", 5, []])
def test_render_diagnostic_unknown_or_junk_reads_as_a_generic_failure(bad):
    out = api.plain.render_diagnostic(bad)
    assert out["reason"] == "backend_error" and out["headline"] == "Something went wrong on our side"


def test_render_adds_diagnostics_once_per_reason_and_only_when_present():
    d = lambda reason, **kw: {"stage": "s", "reason": reason, "detail_class": None, "status_code": None, "recoverable": True,
                              "at_ms": 1, **kw}
    t = trace(clause([tm(), fm(), cc()]), schema=2, diagnostics=[d("timeout"), d("rate_limit_429"), d("timeout", stage="t"), "junk"])
    out = render(t)
    assert [x["reason"] for x in out["diagnostics"]] == ["timeout", "rate_limit_429", "backend_error"]
    assert out["clauses"][0]["notice"] == NOTICE  # the fail-closed notice is untouched by diagnostics
    for plain in (render(trace(clause([]))), render(trace(clause([]), schema=2, diagnostics=[], defect_summary=None)),
                  render(trace(diagnostics=None)), render(trace(diagnostics="x"))):
        assert set(plain) == {"run", "clauses"}


def test_schema_1_output_is_unchanged_by_schema_2_support():
    t = trace(*[c[1] for c in CASES], fallback_reason="spend_cap")
    out = render(t)
    assert set(out) == {"run", "clauses"} and out["run"]["headline"] == RUN_FEW


def _defect_trace(**ds):
    steps = [{"step": "rule_routed", "rule_id": "r1"}, {"step": "defect_scored", "rule_id": "r1", "status": "present"}]
    return trace(schema=2, run_steps=steps, defect_summary={"rules_routed": 2, "present": 1, "deduct": 1, "abstain": 0,
                                                              "budget_status": "ok", **ds})


@pytest.mark.parametrize("ds,expected", [
    ({}, "We applied 2 rules to this text; 1 looked present and 1 was set aside."),
    ({"rules_routed": 1, "deduct": 0}, "We applied 1 rule to this text; 1 looked present."),
    ({"deduct": 2, "abstain": 3}, "We applied 2 rules to this text; 1 looked present, 2 were set aside and 3 could not be decided."),
    ({"present": 0, "deduct": 0}, "We applied 2 rules to this text."),
    ({"rules_routed": 0, "present": 0, "deduct": 0}, "We ran the problem checks on this text."),
    ({"budget_status": "exceeded"}, "We applied 2 rules to this text; 1 looked present and 1 was set aside. "
                                    "Some checks were cut short because their budget ran out."),
    ({"budget_status": "unavailable"}, "We applied 2 rules to this text; 1 looked present and 1 was set aside. "
                                       "Some checks could not run because a budget or key is missing."),
])
def test_defect_summary_sentence(ds, expected):
    assert render(_defect_trace(**ds))["defect_summary"] == expected


def test_defect_summary_without_the_summary_dict_counts_the_routed_steps():
    t = trace(run_steps=[{"step": "rule_routed"}, {"step": "rule_routed"}, {"step": "rule_routed"}])
    assert render(t)["defect_summary"] == "We applied 3 rules to this text."
    assert "defect_summary" not in render(trace(run_steps=[{"step": "segment"}]))


@pytest.mark.parametrize("junk", [{"rules_routed": "x", "present": True, "deduct": -1, "abstain": None},
                                  {"rules_routed": None}, {}])
def test_defect_summary_ignores_junk_counts(junk):
    out = render(trace(schema=2, run_steps=[{"step": "rule_routed"}], defect_summary=junk))["defect_summary"]
    assert "None" not in out and "True" not in out and "-1" not in out and out.endswith(".")


@pytest.mark.parametrize("step,expected", [
    ({"candidates": 8, "accepted": 3}, "We put 8 reference clauses in order of how close they are to this text and kept 3."),
    ({"candidates": 1, "accepted": 1}, "We put 1 reference clause in order of how close they are to this text and kept 1."),
    ({"candidates": 5, "accepted": 0}, "We put 5 reference clauses in order of how close they are to this text, and none were close enough to keep."),
    ({"candidates": "x"}, "We put the reference clauses in order of how close they are to this text."),
])
def test_precedent_rerank_sentence(step, expected):
    t = trace(run_steps=[{"step": "precedent_reranked", "model": "cohere/rerank-5-fast", **step}])
    out = render(t)["precedent_rerank"]
    assert out == expected and "cohere" not in out and "rerank" not in out.lower()
    assert "precedent_rerank" not in render(trace(run_steps=[]))


def test_schema_2_rendering_is_pure_and_robust():
    t = _defect_trace()
    t["diagnostics"] = [{"reason": "timeout"}]
    t["run_steps"].append({"step": "precedent_reranked", "candidates": 2, "accepted": 1})
    before = copy.deepcopy(t)
    assert render(t) == render(copy.deepcopy(t)) and t == before
    for bad in ({"diagnostics": [None, 3, {}]}, {"defect_summary": "x"}, {"run_steps": [None, 3, {"step": "precedent_reranked"}]},
                {"defect_summary": []}):
        render(trace(**bad))
