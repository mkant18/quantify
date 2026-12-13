"""Offline replay of everything AFTER the recorded model answers of defects-2.7 (cand passes). ZERO model calls.

replay(pred, i, cfg) re-decides every (rule, clause) from the pooled recorded answers: gate (+ calibrated abstention and probe),
defect cut, location (K-dependent cut, ungrounded margin, pair-mass), support, reason (screened / unscreened cut), rule selection
(prune + recorded comparative answer), document consolidation (recorded pair answers) and the real DefectDetector.dedupe.
Tunables are module globals of pipeline.defects / pipeline.abstention, patched in-process only while a replay runs.

Validity: a counterfactual is REPLAYABLE when every answer it needs was recorded (raising any cut; lowering the reason / support /
select cuts; dedupe variants; abstention thresholds on probed keys). When it needs an answer that was never asked (e.g. a lowered
defect or location cut creating a new candidate), the key is flagged UNKNOWN: strict mode keeps the recorded finding, oracle mode
resolves it to gold (an upper bound, never a claim).
"""
from __future__ import annotations
import contextlib
from core import *

DEFAULT = dict(gate_cut=.5, na_cut=.5, ic_majority=abstention.IC_MAJORITY, ic_signalled=abstention.IC_SIGNALLED_FLOOR,
               defect_absent_cut=abstention.DEFECT_ABSENT_CUT, defect_cut=.5, loc_excess=D.LOCATION_EXCESS, loc_floor=D.LOCATION_FLOOR,
               loc_margin=D.LOCATION_UNGROUNDED_MARGIN, support_cut=.5, pair_cut=D.PAIR_LOCATION_CUT, pair=True,
               reason_cut=.5, unscreened_cut=D.UNSCREENED_REASON_CUT, prune_margin=D.PRUNE_MARGIN, select=True, consolidate=D.CONSOLIDATE_DOC_SIBLINGS,
               dedupe_margin=D.DEDUPE_STRENGTH_MARGIN, pair_dedupe=True, dedupe_policy="recorded", support_relax=False, sev_ratio=getattr(D, "SELECT_LAGGARD_RATIO", 0.0), sev_floor=getattr(D, "SELECT_LAGGARD_FLOOR", .2),
               reject_status=D.REJECT_STATUS, router_family_status=D.ROUTER_FAMILY_SKIP_STATUS,
               pair_q=D.PAIR_QUESTION, pair_floor=D.PAIR_QUESTION_FLOOR, promote_noul=D.PROBE_PROMOTE_NOUL, promote_floor=D.PROBE_PROMOTE_GATE_FLOOR,
               basis_defect_cut={}, basis_reason_cut={}, strength_floor=0.0, select_policy="recorded", strength_mode="gate*noul")


@contextlib.contextmanager
def patched(cfg):
    old = (abstention.IC_MAJORITY, abstention.IC_SIGNALLED_FLOOR, abstention.DEFECT_ABSENT_CUT, D.PAIR_LOCATION_CUT,
           D.UNSCREENED_REASON_CUT, D.PRUNE_MARGIN, D.DEDUPE_STRENGTH_MARGIN, D.CUTS["reason"])
    abstention.IC_MAJORITY, abstention.IC_SIGNALLED_FLOOR, abstention.DEFECT_ABSENT_CUT = cfg["ic_majority"], cfg["ic_signalled"], cfg["defect_absent_cut"]
    D.PAIR_LOCATION_CUT, D.UNSCREENED_REASON_CUT, D.PRUNE_MARGIN, D.DEDUPE_STRENGTH_MARGIN = cfg["pair_cut"], cfg["unscreened_cut"], cfg["prune_margin"], cfg["dedupe_margin"]
    D.CUTS["reason"] = cfg["reason_cut"]
    try:
        yield
    finally:
        (abstention.IC_MAJORITY, abstention.IC_SIGNALLED_FLOOR, abstention.DEFECT_ABSENT_CUT, D.PAIR_LOCATION_CUT,
         D.UNSCREENED_REASON_CUT, D.PRUNE_MARGIN, D.DEDUPE_STRENGTH_MARGIN, D.CUTS["reason"]) = old


def gate_of(ans, cfg):
    label, p = ans["choice"], ans["probabilities"][ans["choice"]]
    if cfg["gate_cut"] == .5 and cfg["na_cut"] == .5 and ans.get("decision"):
        return ans["decision"]  # the recorded decision (probabilities are rounded in the record: a .500 tie can be .4996)
    if label == "assessable" and p >= cfg["gate_cut"]:
        return "assessable"
    return "absent" if label == "not_applicable" and p >= cfg["na_cut"] else "insufficient_context"


def loc_of(ans, labels, cfg):
    return D.accepted_location(ans, labels, excess=cfg["loc_excess"], floor=cfg["loc_floor"], ungrounded_margin=cfg["loc_margin"])


def decide_key(i, st, q, rule, part, cfg, signalled, rec_cfg):
    """-> dict(status, stage, prob, loc, sup, unk, strength, located, refs, tr). Pure function of recorded answers."""
    labels = {p["id"] for p in PARTS[i]} | {"missing_protection", "ungrounded"}
    g = st["applicability"]["answers"][q]
    d_ans = st.get("defects", {"answers": {}})["answers"].get(q)
    probes = set(st.get("defects", {}).get("probes", []))
    ev = st.get("evidence_and_reason", {"answers": {}})["answers"]
    out = dict(status="absent", stage=None, prob=None, unk=False, strength=0.0, tr={"p_assess": g["probabilities"].get("assessable"),
               "p_na": g["probabilities"].get("not_applicable"), "p_ic": g["probabilities"].get("insufficient_context"), "gate_n": g["samples_used"]})
    tr = out["tr"]
    gd = gate_of(g, cfg)
    promoted = False
    pq = st.get("defects_pair", {"answers": {}})["answers"].get(q + "_pair")
    if gd == "insufficient_context":
        v = abstention.resolve_shortfall(g["probabilities"], signalled=signalled)
        tr["abstention"] = v
        if v == abstention.ABSENT:
            return {**out, "status": "absent", "stage": "gate_abstain_absent"}
        if v == abstention.IC:
            return {**out, "status": "insufficient_context", "stage": "gate_ic"}
        if q not in probes or d_ans is None:
            return {**out, "unk": True, "stage": "gate_probe_unasked"}
        p = d_ans["noul"]; tr["noul"] = p
        if abstention.probed_decision(p) == abstention.ABSENT:
            return {**out, "status": "absent", "prob": p, "stage": "gate_probe_absent"}
        if not (cfg["promote_floor"] <= g["probabilities"].get("assessable", 0.0) < D.CUTS["gate"] and p >= cfg["promote_noul"]):
            return {**out, "status": "insufficient_context", "stage": "gate_probe_ic"}
        promoted = True
    if gd == "absent":
        return {**out, "status": "absent", "stage": "gate_na"}
    # assessable under cfg: needs a recorded (non-probe) defect answer
    elif not promoted and (d_ans is None or q in probes):
        return {**out, "unk": True, "stage": "gate_now_assessable_unasked"}
    p = d_ans["noul"]; tr.update(noul=p, defect_n=d_ans["samples_used"])
    if pq is not None and cfg["pair_q"]:  # defects-2.7 pairwise question: replaces the defect answer only when the defect decider accepts it
        tr["pair_p"] = pq["noul"]
        if pq["noul"] >= max(cfg["defect_cut"], cfg["basis_defect_cut"].get(rule["basis"], 0.0)):
            p = pq["noul"]; tr["noul"] = p; tr["pair_promoted"] = True
    out["strength"] = g["probabilities"]["assessable"] * p
    if p < max(cfg["defect_cut"], cfg["basis_defect_cut"].get(rule["basis"], 0.0)) or out["strength"] < cfg["strength_floor"]:
        return {**out, "status": "absent", "prob": p if p < .5 else None, "stage": "defect_below_cut"}
    if q not in ev:
        return {**out, "unk": True, "stage": "defect_now_positive_unasked"}
    # --- location / support / reason
    le = ev[q]
    tr.update(loc_top=max(le["probabilities"], key=le["probabilities"].get), loc_ptop=max(le["probabilities"].values()),
              p_ungrounded=le["probabilities"].get("ungrounded"), p_target=le["probabilities"].get(part["id"]), loc_n=le["samples_used"])
    loc = loc_of(le, labels, cfg)
    pair = None
    if loc is None and cfg["pair"]:
        pair = D.pair_location(CANDS[i], rule, part, le, labels)
    location = pair[0] if pair else loc
    sa = ev[q + "_support"]
    sup_dec = D.accepted(sa, labels - {"missing_protection", "ungrounded"} | {"none"}, {"none"}, cfg["support_cut"])
    support = sup_dec or (pair[1] if pair else None)
    tr.update(pair_grounded=bool(pair), support=support, loc_decided=location,
              pair_mass=(sum(le["probabilities"].get(c, 0) for c in D._pair_partners(CANDS[i], rule, part["id"], labels) | {part["id"]})
                         if rule["basis"] == "drafting" else None))
    if location is None:
        return {**out, "status": cfg["reject_status"], "stage": "loc_ungrounded"}
    rkey = q + "_reason"
    if rkey not in ev:
        return {**out, "unk": True, "stage": "reason_unasked", "loc": location, "sup": support}
    # reason answer was conditioned on the recorded (location, support); a different pair makes it approximate -> unknown
    rl = rec_cfg["_ls"].get(q, (location, support))
    if (location != rl[0]) if cfg["support_relax"] else ((location, support) != rl):
        return {**out, "unk": True, "stage": "reason_cond_changed", "loc": location, "sup": support}
    rc = max(D.reason_cut(CANDS[i], rule), cfg["basis_reason_cut"].get(rule["basis"], 0.0))
    ra = ev[rkey]
    pr = ra["probabilities"]["rule_reason"]
    tr.update(p_reason=pr, reason_cut=rc, reason_n=ra["samples_used"], screened=D.screen_supports(CANDS[i], rule))
    if D.accepted(ra, {"rule_reason", "unsubstantiated"}, {"unsubstantiated"}, rc) != "rule_reason":
        return {**out, "status": cfg["reject_status"], "stage": "reason_reject", "loc": location, "sup": support}
    out["strength"] = {"gate*noul": out["strength"], "noul": p, "noul*reason": p * pr, "gate*noul*reason": out["strength"] * pr, "reason": pr}[cfg["strength_mode"]]
    by = BYID[i]
    span = by[part["id"]] if location == "missing_protection" else by[location]
    spans = [{"start": span["start"], "end": span["end"]}]
    if support is not None:
        extra = {x: by[support][x] for x in ("start", "end")}
        if extra not in spans:
            spans.append(extra)
    return {**out, "status": "present", "stage": "present", "prob": p, "loc": location, "sup": support, "spans": spans,
            "located": location or le["choice"], "refs": {c for c in (location, support) if c in by}}


def _order(c):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(c))]


def dedupe_variant(findings, located, strength, pair_map, policy, margin):
    """Alternative dedupe policies, evaluated offline only.
    pair_first: apply the candidate-pair rule (later clause holds) BEFORE the chain walk, so a chain copy on the later clause of a
                conflict pair is not dropped in favour of the earlier clause.
    earlier:    a two-clause cycle / candidate pair is held by the EARLIER clause."""
    present = {(f["rule_id"], f["clause_id"]): f for f in findings if f["status"] == "present"}
    gone, drops = set(), []

    def pair_pass():
        for r, pairs in (pair_map or {}).items():
            for early, late in sorted(pairs):
                ke, kl = (r, early), (r, late)
                if ke in present and kl in present and ke not in gone and kl not in gone and (
                        strength.get(ke, 0.0) - strength.get(kl, 0.0) <= margin):
                    loser, win = (ke, late) if policy != "earlier" else (kl, early)
                    drops.append((loser, win)); gone.add(loser)
    if policy in ("pair_first", "earlier"):
        pair_pass()

    def holder(r, a):
        seen, cur = [a], a
        while True:
            b = located.get((r, cur))
            if b in (None, "missing_protection") or (r, cur) not in present or (r, cur) in gone:
                return None
            if b == cur:
                return cur if cur != a else None
            if b in seen or (r, b) not in present:
                cyc = seen[seen.index(b):] if b in seen else []
                if len(cyc) != 2:
                    return None
                w = max(cyc, key=_order) if policy != "earlier" else min(cyc, key=_order)
                return w if w != a else None
            seen.append(b); cur = b
    for (r, a) in list(present):
        if (r, a) in gone:
            continue
        if policy == "drafting_only" and RULES[r]["basis"] != "drafting":
            continue
        t = holder(r, a)
        if t is None or (r, t) in gone:
            continue
        in_cycle = located.get((r, t)) not in (None, t) and located.get((r, located.get((r, t)))) == t
        if not in_cycle and strength.get((r, a), 0.0) - strength.get((r, t), 0.0) > margin:
            continue
        drops.append(((r, a), t)); gone.add((r, a))
    if policy not in ("pair_first", "earlier") and pair_map:
        pair_pass()
    for (r, a), t in drops:
        held = present[(r, t)] if (r, t) in present else None
        if held is not None:
            for sp in present[(r, a)].get("evidence", []):
                if sp not in held["evidence"]:
                    held["evidence"].append(dict(sp))
    for (r, a), t in drops:
        D.absent(present[(r, a)], f"Same defect is located in {t}, which is reported.")


_REC_LS = {}


def recorded_ls(pred, i):
    """(location, support) each positive key had when the reasons were asked (the recorded config)."""
    key = (id(pred), i)
    if key not in _REC_LS:
        st = stages(pred)
        out = {}
        labels = {p["id"] for p in PARTS[i]} | {"missing_protection", "ungrounded"}
        ev = st.get("evidence_and_reason", {"answers": {}})["answers"]
        for q in ev:
            if q.endswith("_support") or q.endswith("_reason"):
                continue
            rule, part = routed(i)[int(q[1:])]
            le = ev[q]
            loc = D.accepted_location(le, labels)
            pair = D.pair_location(CANDS[i], rule, part, le, labels) if loc is None else None
            location = pair[0] if pair else loc
            sa = ev[q + "_support"]
            sup = D.accepted(sa, labels - {"missing_protection", "ungrounded"} | {"none"}, {"none"}, .5) or (pair[1] if pair else None)
            out[q] = (location, sup)
        _REC_LS[key] = out
    return _REC_LS[key]


def replay(pred, i, cfg=None, oracle=False):
    """Returns (new_pred, info). info: keys -> decision dicts, unknown (list of unresolved keys / select / consolidate)."""
    cfg = {**DEFAULT, **(cfg or {})}
    st = stages(pred)
    c = cases[i]
    signalled = bool(context_signals.missing_context_signals(c.get("brief"), c.get("facts")))
    base = {(f["rule_id"], f["clause_id"]): f for f in pred["findings"]}
    dec, unknown = {}, []
    rec = {"_ls": recorded_ls(pred, i)}
    with patched(cfg):
        for q in st["applicability"]["answers"]:
            rule, part = routed(i)[int(q[1:])]
            k = (rule["id"], part["id"])
            r = decide_key(i, st, q, rule, part, cfg, signalled, rec)
            dec[k] = r
            if r["unk"]:
                unknown.append(("key", k, r["stage"]))
        fnd = {k: copy.deepcopy(base[k]) for k in dec}
        for k, r in dec.items():
            f = fnd[k]
            for x in ("evidence_kind", "reason_code"):
                f.pop(x, None)
            if r["unk"]:
                if oracle:
                    gl = GLAB[i].get(k)
                    if gl and gl["status"] == "present":
                        r.update(status="present", prob=.9, spans=[dict(e) for e in gl["evidence"]], located=k[1], refs=set(), stage="oracle_present")
                        f.update(status="present", probability=.9, evidence=[dict(e) for e in gl["evidence"]], reason=RULES[k[0]]["reason"], reason_code=k[0])
                    else:
                        r.update(status="absent"); f.update(status="absent", probability=None, evidence=[])
                else:
                    r.update(status=base[k]["status"], strength=0.0, stage="recorded_kept")
                    r["located"] = k[1]; r["refs"] = set(); r["prob"] = base[k].get("probability")
                continue
            f.update(status=r["status"], probability=r["prob"], evidence=r.get("spans", []) if r["status"] == "present" else [])
            if r["status"] == "present":
                f.update(evidence_kind="omission_scope" if r["loc"] == "missing_protection" else "clause", reason_code=k[0], reason=RULES[k[0]]["reason"])
            else:
                f["reason"] = r["stage"]
        # ---- select_rules
        def demote(k, stage, why):
            fnd[k].pop("evidence_kind", None); fnd[k].pop("reason_code", None)
            fnd[k].update(status="absent", probability=None, evidence=[], reason=why)
            dec[k]["status"] = "absent"; dec[k]["stage"] = stage
        strength = {k: r["strength"] for k, r in dec.items()}
        present = lambda: [k for k, f in fnd.items() if f["status"] == "present"]
        by_clause = defaultdict(list)
        for k in present():
            by_clause[k[1]].append(k)
        rs = st.get("rule_selection", {"answers": {}})["answers"]
        pruned, groups = set(), {}
        for cid, ks in by_clause.items():
            if len(ks) < 2:
                continue
            for a in ks:
                if any(FAMILIES[b[0]].isdisjoint(FAMILIES[a[0]]) and strength[b] > strength[a] + cfg["prune_margin"] for b in ks):
                    pruned.add(a)
            g = [a for a in ks if a not in pruned]
            if len(g) > 1:
                groups[cid] = g
        sel_unknown = False
        if cfg["select_policy"] == "strength":
            for cid, ks in by_clause.items():
                if len(ks) > 1:
                    top = max(ks, key=lambda x: strength[x])
                    for a in ks:
                        if a != top and not FAMILIES[a[0]] & FAMILIES[top[0]]:
                            demote(a, "prune_family", "weaker other-family")
        elif cfg["select_policy"] == "strength_all":
            for cid, ks in by_clause.items():
                if len(ks) > 1:
                    top = max(ks, key=lambda x: strength[x])
                    for a in ks:
                        if a != top:
                            demote(a, "select_rules", "weaker rule on clause")
        if cfg["select"] and cfg["select_policy"] == "recorded":
            for a in pruned:
                demote(a, "prune_family", "Another rule family is clearly stronger on this clause.")
            for cid, g in groups.items():
                a = rs.get(f"select_{cid}")
                if a is None or {x for x in a["probabilities"] if x != SEV} != {x[0] for x in g}:
                    sel_unknown = True; unknown.append(("select", cid, None)); continue
                picked = D.accepted(a, {x[0] for x in g} | {SEV}, {SEV}, D.CUTS["select"])
                if picked is not None:
                    for k in g:
                        if k[0] != picked:
                            demote(k, "select_rules", f"Another rule ({picked})")
                elif cfg["sev_ratio"] > 0:  # defects-2.8 candidate: relative select mass of a rule left standing by no pick
                    for k in D.select_laggards(a, [x[0] for x in g], cfg["sev_ratio"], cfg["sev_floor"]):
                        demote((k, cid), "select_rules", f"Another rule is far stronger on this clause ({k} lags)")
        # ---- consolidate
        if cfg["consolidate"]:
            cons = st.get("consolidation", {"answers": {}, "pairs": []})
            recp = {frozenset(map(tuple, zip(p["rules"], p["clauses"]))): f"consolidate_{n}" for n, p in enumerate(cons["pairs"])}
            pk = present()
            for x, a in enumerate(pk):
                for b in pk[x + 1:]:
                    if a[0] == b[0] or a[1] == b[1] or FAMILIES[a[0]].isdisjoint(FAMILIES[b[0]]):
                        continue
                    if b[1] in dec[a].get("refs", ()) or a[1] in dec[b].get("refs", ()):
                        key = recp.get(frozenset([a, b]))
                        if key is None:
                            sel_unknown = True; unknown.append(("consolidate", (a, b), None)); continue
                        ans = cons["answers"][key]
                        picked = D.accepted(ans, {a[0], b[0], SEV}, {SEV}, D.CUTS["select"])
                        if picked is None or fnd[a]["status"] != "present" or fnd[b]["status"] != "present":
                            continue
                        demote(b if a[0] == picked else a, "consolidate", f"Another same-family rule ({picked})")
        # ---- dedupe (the real implementation)
        pres = {k: r for k, r in dec.items() if fnd[k]["status"] == "present"}
        if D.DEDUPE:
            raw = []
            located = {k: dec[k].get("located", k[1]) for k in dec if k in pres}
            pm = D.cross_clause_pairs(CANDS[i], list(RULES.values())) if cfg["pair_dedupe"] else None
            before = {k: fnd[k]["status"] for k in fnd}
            if cfg["dedupe_policy"] == "recorded":
                D.DefectDetector.dedupe(list(fnd.values()), raw, located, {k: strength[k] for k in pres}, pm)
            else:
                dedupe_variant(list(fnd.values()), located, {k: strength[k] for k in pres}, pm, cfg["dedupe_policy"], cfg["dedupe_margin"])
            for k in fnd:
                if before[k] == "present" and fnd[k]["status"] == "absent":
                    dec[k]["status"] = "absent"; dec[k]["stage"] = "dedupe"
    new = copy.deepcopy(pred)
    for f in new["findings"]:
        k = (f["rule_id"], f["clause_id"])
        if k in fnd:
            f.clear(); f.update(fnd[k])
        elif cfg["router_family_status"] != "insufficient_context" and f["reason"].startswith("No basis for this rule"):
            f["status"] = cfg["router_family_status"]
    return new, {"dec": dec, "unknown": unknown, "sel_unknown": sel_unknown}


def sig(pred):
    return {(f["rule_id"], f["clause_id"]): (f["status"], tuple((e["start"], e["end"]) for e in f.get("evidence", []))) for f in pred["findings"]}


def self_check():
    """Replay at the recorded config must reproduce status + evidence of every finding in every cand pass."""
    n = 0
    for k, preds in PRED.items():
        if k[1] != "cand":
            continue
        for i, p in preds.items():
            new, info = replay(p, i)
            assert not info["unknown"], (k, i, info["unknown"][:2])
            a, b = sig(new), sig(p)
            bad = {x for x in a if a[x] != b[x]}
            assert not bad, (k, i, sorted(bad)[:3], [(a[x], b[x]) for x in sorted(bad)[:2]])
            n += 1
    return f"replay at the recorded config reproduces status+evidence of every finding in {n} case-passes"
