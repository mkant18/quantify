"""Plain-language layer: turns a schema-1 run trace into sentences a lawyer can read. Pure."""

NOTICE = ("The dispute and loss figures for this clause are made up. They are simulated to show how the "
          "tool will work and are not based on real disputes. Do not rely on them for any decision.")
_ELSEWHERE = "Nothing flagged here. This clause does not closely resemble any of the clause types we track."
_SKIP = {
    "spend_cap": "The second check was skipped because this month's budget for paid checks is used up",
    "rate_limit": "The second check was skipped because the service was busy",
    "over_limit": "The second check was skipped because this section already had many flagged clauses",
}
_RUN_ERR = "We could not check this text"
_FEWER = "Running with fewer checks"
_KEYWORDS = {"headline": "Running on key words only",
             "text": "Our main checks are not available right now, so results rest only on key words in the "
                     "text. Treat them as prompts to look, not findings.", "next": None}


def _step(steps, name):
    for s in steps:
        if isinstance(s, dict) and s.get("step") == name:
            return s
    return None


def _type(label):
    """'a cap on liability clause'; a generic phrase when the label is missing."""
    label = " ".join(label.split()).lower() if isinstance(label, str) else ""
    if not label:
        return "a clause type we track"
    return ("an " if label[0] in "aeiou" else "a ") + label + " clause"


def _pct(x):
    return f"{round(x * 100)}%" if isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 1 else None


def _abstained(o, steps):
    reason = o.get("abstain_reason")
    label = (_step(steps, "type_model") or {}).get("label")
    if reason == "too_short":
        return "Not checked", "Not checked: this is a heading or a fragment too short to assess."
    if reason in ("no_family_of_type_at_floor", "no_family_of_type", "no_estimate") and label:
        return "Nothing flagged", (f"Nothing flagged here. It reads as {_type(label)}, and we hold no close "
                                   "example of that type to compare it with.")
    if reason == "crosscheck_rejected":
        sim = (_step(steps, "family_match") or {}).get("similarity")
        x = "the wording could not be compared" if sim is None else "the wording gave no strong match"
        return "Nothing flagged", (f"Nothing flagged here. Our first check suggested {_type(label)}, but a "
                                   f"second check disagreed and {x}, so we are not flagging it.")
    if reason == "force_majeure_guard":
        return "Nothing flagged", ("Nothing flagged here. This reads as a clause about events outside the "
                                  "parties' control, not a limit on liability.")
    return "Nothing flagged", _ELSEWHERE


def _flagged(o, steps):
    label = o.get("clause_type") or (_step(steps, "type_model") or {}).get("label")
    t = _type(label)
    head = label.strip()[:1].upper() + label.strip()[1:].lower() if isinstance(label, str) and label.strip() \
        else "Clause flagged"
    method, unusual = o.get("method"), bool(o.get("unusual_wording"))
    c = _step(steps, "crosscheck") or {}
    status = c.get("status")
    pct = _pct(c.get("held_out_accuracy"))
    notice = NOTICE if o.get("synthetic_outcomes") is not False else None  # fail closed

    if method == "keyword":
        return head, "Very low", (f"This may be {t}. Our main checks were not available, so this rests only "
                                  "on key words in the text. Treat it as a prompt to look, not a finding."), notice
    if status == "verified":
        if method == "embedding" and not unusual:
            tail = f"; in tests on public contracts that kind of result was right {pct} of the time" if pct else ""
            return head, "High", (f"This looks like {t}. Two independent checks agreed on the clause type{tail}. "
                                  "Its wording is close to a known group of real clauses."), notice
        acc = f" ({pct} right in tests on public contracts)" if pct else ""
        if method == "embedding":
            return head, "Fairly high", (f"This looks like {t}, but it is worded unlike the examples we hold. Two "
                                         f"independent checks agreed on the clause type{acc}; the comparison to "
                                         "known wording is loose."), notice
        return head, "Fairly high", (f"This looks like {t}. Two independent checks agreed on the clause type{acc}. "
                                     "We could not compare its wording this time, so the example shown is the most "
                                     "common wording of this type, not a match to your draft."), notice
    if status == "divergent":
        votes = c.get("votes")
        other = next(iter(votes.values()), None) if isinstance(votes, dict) else None
        read = _type(other) if other else "something else"
        acc = f" In tests, when the two disagreed, the first was right {pct} of the time." if pct else ""
        return head, "Low", (f"This looks like {t}, but a second check read it as {read}.{acc} "
                             "Worth a lawyer's look."), notice
    if _step(steps, "type_model") is None and method == "embedding":
        why = "Only the wording comparison ran this time"
    else:
        why = _SKIP.get(c.get("reason"), "The second check did not finish this time")
    if method == "embedding":
        wording = (" It is worded unlike the examples we hold, so the comparison to known wording is loose."
                   if unusual else " Its wording is close to a known group of real clauses.")
    elif method == "type_only":
        wording = (" We could not compare its wording this time, so the example shown is the most common "
                   "wording of this type, not a match to your draft.")
    else:
        wording = ""
    return head, "Moderate", f"This looks like {t}. {why}, so this rests on one check only.{wording}", notice


def _clause(cl):
    cl = cl if isinstance(cl, dict) else {}
    steps = cl.get("steps") if isinstance(cl.get("steps"), list) else []
    o = cl.get("outcome") if isinstance(cl.get("outcome"), dict) else {}
    if o.get("flagged"):
        headline, conf, text, notice = _flagged(o, steps)
    else:
        (headline, text), conf, notice = _abstained(o, steps), None, None
    return {"headline": headline, "confidence": conf, "text": text, "notice": notice}


def _run(t):
    outcome, fb = t.get("outcome"), t.get("fallback_reason")
    if outcome == "model_unavailable":
        return {"headline": _RUN_ERR, "text": "We could not check this text because one of our models is not "
                "available right now. Nothing was guessed.", "next": "Please try again in a few minutes."}
    if outcome != "ok":
        return {"headline": _RUN_ERR, "text": "Something went wrong on our side before the check finished. "
                "Nothing was guessed.", "next": "Please try again. If it keeps happening, send us the "
                "reference below."}
    # Key words only is the weakest result, so it is said first even when a missing wording comparison also applies.
    if fb in ("no_type_model", "no_estimates") or t.get("path") in ("keyword", "memory_keyword"):
        return dict(_KEYWORDS)
    if fb == "spend_cap":
        return {"headline": _FEWER, "text": "This month's budget for paid checks is used up, so wording was "
                "not compared and the second check was skipped. Results are less certain until next month.",
                "next": None}
    if fb in ("credit_out_402", "no_embedder"):
        return {"headline": _FEWER, "text": "The wording comparison is not available right now, so clauses "
                "were identified by type only. Results are less certain.", "next": None}
    return None


def render(trace):
    t = trace if isinstance(trace, dict) else {}
    return {"run": _run(t), "clauses": [_clause(c) for c in (t.get("clauses") or [])]}
