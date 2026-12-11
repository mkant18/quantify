"""Plain-language layer: turns a run trace (schema 1, or schema 2 which only adds `diagnostics` and `defect_summary`) into sentences a
lawyer can read. Pure. Schema-2 parts appear in the output only when the trace carries them, so a schema-1 trace renders unchanged."""

NOTICE = ("The dispute and loss figures for this clause are made up: we invented them to show how the "
          "tool will work, and they are not based on real disputes. Do not rely on them for any decision.")
_ELSEWHERE = "Nothing flagged here. The check did not return a wording-family flag."
_SKIP = {
    "spend_cap": "was skipped because this month's budget for paid checks is used up",
    "rate_limit": "was skipped because the service was busy",
    "over_limit": "was skipped because this section already had many flagged clauses",
}
_GLOSS = {  # key: normalised lower-case label
    "affiliate license-licensee": "terms that let companies related to the licence holder use the licence too",
    "affiliate license-licensor": "terms under which companies related to the party granting a licence also grant rights, or have their rights included",
    "anti-assignment": "terms that limit a party's right to transfer the contract to someone else without consent",
    "audit rights": "terms that let a party inspect the other party's books or records",
    "cap on liability": "terms that limit how much a party can be made to pay if something goes wrong",
    "change of control": "terms that apply when ownership or control of a party changes",
    "competitive restriction exception": "terms that make exceptions to a limit on competing or on dealing with others",
    "covenant not to sue": "a promise not to bring certain legal claims against the other party",
    "exclusivity": "terms that require a party to deal only with the other party, or bar it from dealing with others",
    "governing law": "terms that name which place's law applies to the contract",
    "insurance": "terms that require a party to carry insurance",
    "ip ownership assignment": "terms that transfer ownership of intellectual property from one party to the other",
    "irrevocable or perpetual license": "terms that grant a licence that cannot be withdrawn or has no end date",
    "joint ip ownership": "terms under which the parties own intellectual property together",
    "license grant": "terms that give a party permission to use the other party's property or rights",
    "liquidated damages": "terms that fix in advance what a party pays if it breaks the contract",
    "minimum commitment": "terms that require a party to buy, sell or pay at least a set amount",
    "most favored nation": "terms that promise a party terms at least as good as those given to others",
    "no-solicit of customers": "terms that bar a party from approaching the other party's customers",
    "no-solicit of employees": "terms that bar a party from hiring or approaching the other party's staff",
    "non-compete": "terms that bar a party from competing with the other party",
    "non-disparagement": "terms that bar a party from criticizing the other party in public",
    "non-transferable license": "terms that grant a licence the holder cannot pass on to anyone else",
    "post-termination services": "terms about services or duties a party owes after the contract ends",
    "price restrictions": "terms that limit whether or how much prices can change",
    "revenue/profit sharing": "terms that require a party to share its revenue or profit with the other",
    "rofr/rofo/rofn": "terms that give a party a first chance to buy, make an offer or negotiate before others",
    "source code escrow": "terms that place software source code with a third party, to be released to the customer if certain events happen",
    "termination for convenience": "terms that let a party end the contract without having to give a reason",
    "third party beneficiary": "terms that let someone who is not a party to the contract enforce or benefit from it",
    "uncapped liability": "terms under which a party's liability for some losses has no upper limit",
    "unlimited/all-you-can-eat-license": "terms that grant a licence with no limit on how much it can be used",
    "volume restriction": "terms that add a fee or need consent once use passes a set level",
    "warranty duration": "terms that set how long a warranty lasts",
    "efforts": "terms that set how hard a party must try to achieve something",
    "indemnity": "terms under which one party covers the other's losses from certain claims",
    "termination": "terms that set when and how the contract can be ended",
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
    """'a cap on liability clause (gloss)'; bare when the label has no gloss, generic when it is missing."""
    label = " ".join(label.split()).lower() if isinstance(label, str) else ""
    if not label:
        return "a clause type we track"
    gloss = _GLOSS.get(label)
    return ("an " if label[0] in "aeiou" else "a ") + label + " clause" + (f" ({gloss})" if gloss else "")


def _pct(x):
    return f"{round(x * 100)}%" if isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 1 else None


def _abstained(o, steps):
    reason = o.get("abstain_reason")
    label = (_step(steps, "type_model") or {}).get("label")
    if reason == "too_short":
        return "Not checked", "This is a heading or a fragment too short to assess."
    if reason in ("no_family_of_type_at_floor", "no_family_of_type", "no_family_above_cut"):
        detail = f"The clause appears to be {_type(label)}. " if label else ""
        return "No wording-family match", f"{detail}The wording check did not select a family for a flag."
    if reason == "no_estimate":
        return "No estimate available", "The check could not provide a dispute or loss estimate for this clause."
    if reason == "below_floor_any_type":
        return "No wording-family match", "This wording fell below the initial similarity threshold."
    if reason == "no_keyword":
        return "Nothing flagged", "The keyword check did not return a flag."
    if reason == "crosscheck_rejected":
        sim = (_step(steps, "family_match") or {}).get("similarity")
        x = ("its wording could not be compared with real clauses" if sim is None
             else "its wording gave no strong match to real clauses")
        return "Nothing flagged", (f"Nothing flagged here. Our first reading of the clause type suggested {_type(label)}, "
                                   f"but a second, independent reading disagreed and {x}, so we are not flagging it.")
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
        return head, "Very low", (f"This may be {t}, but our main checks were not available, so this rests only "
                                  "on key words in the text. Treat it as a prompt to look, not a finding."), notice
    if status == "verified":
        if method == "embedding" and not unusual:
            tail = f"; in tests on public contracts that kind of result was right {pct} of the time" if pct else ""
            return head, "High", (f"This looks like {t}, and two independent readings of the clause agreed on its type{tail}. "
                                  "Its wording is close to a known group of real clauses."), notice
        acc = f" ({pct} right in tests on public contracts)" if pct else ""
        if method == "embedding":
            return head, "Fairly high", (f"This looks like {t}, and two independent readings of the clause agreed on "
                                         f"its type{acc}. It is worded unlike the real clauses we hold, so the "
                                         "comparison to known wording is loose."), notice
        return head, "Fairly high", (f"This looks like {t}, and two independent readings of the clause agreed on its type{acc}. "
                                     "We could not compare its wording this time, so the sample wording in the "
                                     "details is the most common wording of this type, not a match to your draft."), notice
    if status == "divergent":
        votes = c.get("votes")
        other = next(iter(votes.values()), None) if isinstance(votes, dict) else None
        read = _type(other) if other else "something else"
        if pct:
            tail = f" In tests, when the two readings disagreed, the first was right {pct} of the time, so this is worth a lawyer's look."
        else:
            tail = " Worth a lawyer's look."
        return head, "Low", (f"This looks like {t}, but a second, independent reading of the clause type took it "
                             f"for {read}.{tail}"), notice
    if _step(steps, "type_model") is None and method == "embedding":
        why = "only the comparison of its wording with real clauses ran this time, so this rests on that comparison alone"
    else:
        why = ("a second, independent reading of the clause type "
               + _SKIP.get(c.get("reason"), "did not finish this time") + ", so this rests on one reading only")
    if method == "embedding":
        wording = (" It is worded unlike the real clauses we hold, so the comparison to known wording is loose."
                   if unusual else " Its wording is close to a known group of real clauses.")
    elif method == "type_only":
        wording = (" We could not compare its wording this time, so the sample wording in the details is the "
                   "most common wording of this type, not a match to your draft.")
    else:
        wording = ""
    return head, "Moderate", f"This looks like {t}, but {why}.{wording}", notice


def _retrieval_status(steps):
    status = _step(reversed(steps), "retrieval_status")
    if status and status.get("result") in ("found", "none") and status.get("coverage") in (
        "complete", "partial", "not_checked", "unavailable"
    ):
        reasons = status.get("reasons")
        return {"result": status["result"], "coverage": status["coverage"],
                "reasons": [r for r in reasons if isinstance(r, str)] if isinstance(reasons, list) else []}
    return None


def _precedent_note(steps, status, flagged: bool) -> str | None:
    if status is None:
        final = next((s for s in reversed(steps) if isinstance(s, dict) and s.get("step") == "precedents"
                      and ("count" in s or "case_names" in s)), {})
        count = final.get("count")
        names = final.get("case_names")
        found = (isinstance(count, int) and not isinstance(count, bool) and count > 0
                 or isinstance(names, list) and bool(names))
    else:
        found = status["result"] == "found"
    if not found:
        return None
    if flagged:
        return ("This is retrieval only: a reviewed reference clause was found. It does not add or strengthen "
                "the clause flag.")
    return ("This is retrieval only: a reviewed reference clause was found. It does not add a flag or establish "
            "litigation risk for this draft.")


def _clause(cl):
    cl = cl if isinstance(cl, dict) else {}
    steps = cl.get("steps") if isinstance(cl.get("steps"), list) else []
    o = cl.get("outcome") if isinstance(cl.get("outcome"), dict) else {}
    if o.get("flagged"):
        headline, conf, text, notice = _flagged(o, steps)
    else:
        (headline, text), conf, notice = _abstained(o, steps), None, None
    status = _retrieval_status(steps)
    precedent_note = _precedent_note(steps, status, bool(o.get("flagged")))
    return {"headline": headline, "confidence": conf, "text": text, "notice": notice,
            **({"precedent_note": precedent_note} if precedent_note else {}),
            **({"retrieval_status": status} if status else {})}


def _run(t):
    outcome, fb = t.get("outcome"), t.get("fallback_reason")
    if outcome == "model_unavailable":
        return {"headline": _RUN_ERR, "text": "A service we rely on to read the text is not available right "
                "now, so nothing was guessed.", "next": "Please try again in a few minutes."}
    if admission := _step(t.get("run_steps") or [], "analyze_admission"):
        count, limit = admission["meaningful_clauses"], admission["limit"]
        return {"headline": "This section has too many clauses",
                "text": f"This section has {count} clauses to check and one request supports up to {limit}. "
                        "We checked none of this section.",
                "next": "Split this section at complete clause boundaries, then check each piece separately."}
    if outcome != "ok":
        return {"headline": _RUN_ERR, "text": "Something went wrong on our side before the check finished, "
                "so nothing was guessed.", "next": "Please try again. If it keeps happening, send us the "
                "reference below."}
    # Key words only is the weakest result, so it is said first even when a missing wording comparison also applies.
    if fb in ("no_type_model", "no_estimates") or t.get("path") in ("keyword", "memory_keyword"):
        return dict(_KEYWORDS)
    if fb == "spend_cap":
        return {"headline": _FEWER, "text": "This month's budget for paid checks is used up, so wording was "
                "not compared with real clauses and the second, independent reading of each clause type was skipped. Results are less certain until next month.",
                "next": None}
    if fb in ("credit_out_402", "no_embedder"):
        return {"headline": _FEWER, "text": "The wording comparison is not available right now, so clauses "
                "were identified by type only. Results are less certain.", "next": None}
    return None


_DEFECT_STAGES = {"rule_routed", "applicability_vote", "defect_scored", "reason_confirmed", "evidence_grounded", "rule_selected", "deduped"}
_GENERIC = "backend_error"
REASON_DESCRIPTIONS = {  # reason code -> (headline, text, next, recoverable by default)
    "missing_key": ("A paid check is not set up",
                    "A key that one of our paid checks needs is not set up on our side, so that check did not run.",
                    "Tell us, so we can finish the setup.", False),
    "spend_cap": ("This month's budget is used up",
                  "This month's budget for paid checks is used up, so those checks were skipped.",
                  "They will work again when the new month starts.", True),
    "credit_out_402": ("A paid service has run out of credit",
                       "The credit that pays for one of our checks has run out, so that check was skipped.",
                       "Tell us, so we can top it up.", True),
    "timeout": ("A check took too long",
                "One of our checks did not answer in time, so it was skipped.",
                "Please try again.", True),
    "db_offline": ("Our saved records are not available",
                   "We could not reach the place where we keep earlier results, so this run may not be saved.",
                   "Please try again in a few minutes.", True),
    "hosted_only_no_local_fallback": ("This check needs an online service",
                                      "This check can only run on an online service and has no backup on this machine, so it was skipped.",
                                      "Check the online connection and try again.", False),
    "rate_limit_429": ("The service was busy",
                       "A service we rely on asked us to slow down, so one check was skipped.",
                       "Please try again in a minute.", True),
    "model_unavailable_404": ("A checking service could not be found",
                              "A service we rely on is no longer available under the name we use for it, so that check was skipped.",
                              "Tell us, so we can switch it.", False),
    "malformed_response": ("A service gave an answer we could not read",
                           "A service we rely on replied in a form we could not read, so nothing was guessed from it.",
                           "Please try again.", True),
    "budget_exceeded": ("The budget for these checks was reached",
                        "These checks have a spending limit of their own, and it was reached, so the rest were skipped.",
                        "Raise the limit or try a smaller section.", True),
    _GENERIC: ("Something went wrong on our side",
               "A check failed on our side, so it was skipped and nothing was guessed.",
               "Please try again. If it keeps happening, send us the reference below.", True),
    "missing_budget_or_key": ("A budget or key is missing",
                              "These checks need a spending limit and a key, and one of them is not set up, so they did not run.",
                              "Tell us, so we can finish the setup.", False),
}


def render_diagnostic(item) -> dict:
    """One schema-2 diagnostic as {reason, headline, text, next, recoverable}. An unknown code reads as a generic failure."""
    item = item if isinstance(item, dict) else {}
    reason = item.get("reason") if item.get("reason") in REASON_DESCRIPTIONS else _GENERIC
    headline, text, nxt, recoverable = REASON_DESCRIPTIONS[reason]
    flag = item.get("recoverable")
    return {"reason": reason, "headline": headline, "text": text, "next": nxt,
            "recoverable": flag if isinstance(flag, bool) else recoverable}


def _diagnostics(t):
    items = t.get("diagnostics")
    out, seen = [], set()
    for d in items if isinstance(items, list) else []:
        r = render_diagnostic(d)
        if r["reason"] not in seen:  # a reason that repeats across clauses is said once
            seen.add(r["reason"])
            out.append(r)
    return out


def _count(n, one, many):
    return f"{n} {one if n == 1 else many}"


def _defect_summary(t):
    steps = [s for s in (t.get("run_steps") or []) if isinstance(s, dict) and s.get("step") in _DEFECT_STAGES]
    ds = t.get("defect_summary") if isinstance(t.get("defect_summary"), dict) else None
    if not steps and ds is None:
        return None
    ds = ds or {}

    def n(key, fallback=0):
        v = ds.get(key)
        return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else fallback
    routed = n("rules_routed", sum(1 for s in steps if s["step"] == "rule_routed"))
    present, deduct, abstain = n("present"), n("deduct"), n("abstain")
    head = (f"We applied {_count(routed, 'rule', 'rules')} to this text" if routed else "We ran the problem checks on this text")
    parts = [f"{present} looked present" if present else "", f"{deduct} " + ("was" if deduct == 1 else "were") + " set aside" if deduct else "",
             f"{abstain} could not be decided" if abstain else ""]
    parts = [p for p in parts if p]
    text = head + ("; " + ", ".join(parts[:-1]) + (" and " if len(parts) > 1 else "") + parts[-1] if parts else "") + "."
    budget = ds.get("budget_status")
    if budget == "exceeded":
        text += " Some checks were cut short because their budget ran out."
    elif budget == "unavailable":
        text += " Some checks could not run because a budget or key is missing."
    return text


def _rerank(t):
    step = next((s for s in reversed(t.get("run_steps") or []) if isinstance(s, dict) and s.get("step") == "precedent_reranked"), None)
    if step is None:
        return None
    c, a = step.get("candidates"), step.get("accepted")
    if not all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in (c, a)):
        return "We put the reference clauses in order of how close they are to this text."
    if a == 0:
        return f"We put {_count(c, 'reference clause', 'reference clauses')} in order of how close they are to this text, and none were close enough to keep."
    return (f"We put {_count(c, 'reference clause', 'reference clauses')} in order of how close they are to this text "
            f"and kept {a}.")


def render(trace):
    t = trace if isinstance(trace, dict) else {}
    out = {"run": _run(t), "clauses": [_clause(c) for c in (t.get("clauses") or [])]}
    for key, value in (("diagnostics", _diagnostics(t)), ("defect_summary", _defect_summary(t)), ("precedent_rerank", _rerank(t))):
        if value:  # schema-2 parts show up only when the trace has them
            out[key] = value
    return out
