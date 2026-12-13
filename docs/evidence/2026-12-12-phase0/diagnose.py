"""Offline diagnosis of the Phase 0 dev-fast recall regression (cand 748ef9c vs main c1620c5). ZERO model/API calls.

  PYTHONPATH=. .venv/bin/python docs/evidence/2026-12-12-phase0/diagnose.py

Reads only the recorded dev-fast passes (tune split; dev-fast gold is allowed) and the read-only scorer. Writes diagnosis.json.
Key = (case, rule_id, clause_id). Unit for stage attribution = a (key, cand-pass) instance.

Replay engine (replay_pass) re-runs everything AFTER the recorded model answers: reason accept, location, spans, select_rules
(prune + recorded comparative answer), consolidate_doc_siblings (recorded pair answers), dedupe. It is self-checked: at the
recorded config it must reproduce every recorded finding status of all 4 passes, or the script aborts.
VALID counterfactuals: dedupe variants (any), reason decided on recorded P(rule_reason), select/consolidate switched off.
NOT valid (needs live answers): the _reason prompt text, the select/consolidate contrast text, new keys reaching a select or
consolidate question that was never asked (flagged 'unknown'; reported strict = keep recorded case, optimistic = no demotion).
"""
from __future__ import annotations
import copy, json, random, re
from collections import Counter, defaultdict
from pathlib import Path
import pipeline.defects as D
from pipeline.eval.common import ROOT, clauses, digest, load_rows, read_json, read_jsonl
from pipeline.eval.score import score

HERE = Path(__file__).resolve().parent
IDS = sorted((HERE / "devfast-ids.txt").read_text().strip().split(","))
cases = {c["id"]: c for c in load_rows(ROOT, "inputs", split="tune") if c["id"] in set(IDS)}
gold = {g["id"]: g for g in load_rows(ROOT, "gold", split="tune") if g["id"] in cases}
reg, auth = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
RV, RH = reg["version"], digest({"rules": reg, "authorities": auth})
FAMILIES = {r["id"]: set(r["families"]) for r in reg["rules"]}
PASSES = ["main1", "main2", "cand1", "cand2"]
ARMS = {"main": ["main1", "main2"], "cand": ["cand1", "cand2"]}
PRED = {n: {r["id"]: r for r in read_jsonl(HERE / "passes" / f"{n[:-1]}-devfast-{n[-1]}-predictions.jsonl")} for n in PASSES}
TRUTH = {i: {(l["rule_id"], l["clause_id"]) for l in gold[i]["labels"] if l["status"] == "present"} for i in IDS}
SEV = D.SEVERAL
PARTS = {i: {p["id"]: p for p in clauses(cases[i]["text"])} for i in IDS}


def stages(pred):
    return {e["stage"]: e for e in pred["raw"]}


def qmap(pred):
    """q index -> (rule_id, clause_id), from the append order of model findings."""
    st = stages(pred)
    gates = st["applicability"]["answers"]
    n = len(gates)
    qs = sorted(gates, key=lambda k: int(k[1:]))
    model = pred["findings"][len(pred["findings"]) - n:]
    defects = st.get("defects", {"answers": {}})["answers"]
    pos = [q for q in qs if gates[q]["decision"] == "assessable" and defects.get(q, {}).get("decision")]
    # append order: gate-failed (q order), then assessable-but-defect-negative (q order), then defect-positives (q order)
    first = [q for q in qs if gates[q]["decision"] != "assessable"] + [q for q in qs if gates[q]["decision"] == "assessable" and q not in set(pos)]
    seq = model[:len(first)]
    tail = model[len(first):]
    out = {}
    for q, f in zip(first, seq):
        out[q] = (f["rule_id"], f["clause_id"])
    for q, f in zip(pos, tail):
        out[q] = (f["rule_id"], f["clause_id"])
    return out, set(pos), len(pred["findings"]) - n


def classify(f):
    """Stage that decided a recorded finding."""
    r = f["reason"]
    if f["status"] == "present":
        return "present"
    if r == "Rule not applicable.":
        return "gate_not_applicable"
    if r.startswith("Material applicability"):
        return "gate_insufficient"
    if r.startswith("Defect not established"):
        return "defect_below_cut"
    if r.startswith("The candidate defect reason"):
        return "reason_unsubstantiated"
    if r.startswith("A candidate defect lacked"):
        return "location_ungrounded"
    if r.startswith("Candidate evidence offsets"):
        return "evidence_offsets"
    if r.startswith("Another rule family"):
        return "prune_family"
    if r.startswith("Another rule ("):
        return "select_rules"
    if r.startswith("Another same-family"):
        return "consolidate"
    if r.startswith("Same defect is located"):
        return "dedupe"
    return "router_scope"


def key_trace(name, i):
    """Per-key recorded evidence for one case in one pass."""
    pred = PRED[name][i]
    st = stages(pred)
    qm, pos, nscope = qmap(pred)
    tr = {}
    fmap = {(f["rule_id"], f["clause_id"]): f for f in pred["findings"]}
    for q, k in qm.items():
        g = st["applicability"]["answers"][q]
        t = {"stage": classify(fmap[k]), "p_assess": g["probabilities"].get("assessable"), "gate_n": g["samples_used"]}
        d = st.get("defects", {"answers": {}})["answers"].get(q)
        if d:
            t.update(noul=d["noul"], defect_n=d["samples_used"])
        ev = st.get("evidence_and_reason", {"answers": {}})["answers"]
        if q in ev:
            t.update(loc=ev[q]["decision"], p_loc=max(ev[q]["probabilities"].values()), p_ungrounded=ev[q]["probabilities"].get("ungrounded"),
                     p_reason=ev[q + "_reason"]["probabilities"]["rule_reason"], reason_n=ev[q + "_reason"]["samples_used"])
        tr[k] = t
    for f in pred["findings"]:
        k = (f["rule_id"], f["clause_id"])
        if k not in tr:
            tr[k] = {"stage": classify(f)}
    return tr


TR = {n: {i: key_trace(n, i) for i in IDS} for n in PASSES}


def found(n, i):
    return {k for k, t in TR[n][i].items() if t["stage"] == "present"}


# ---------------------------------------------------------------- replay engine
CYCLES = []
CASE_TAG = [None]


def dedupe_replay(present, located, strength, cycle, margin, append_support, cycle_delta=0.0, cycle_policy="stronger"):
    """present: {(r,c): finding}. Returns {(r,c): target} of dropped copies. Verbatim ports of main (cycle=False, margin=0) and cand."""
    def order(c):
        return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(c))]

    def stronger(r, x, y):
        rank = (lambda c: (strength.get((r, c), 0.0), order(c))) if cycle_policy == "stronger" else (lambda c: order(c))
        return x if rank(x) > rank(y) else y

    def holder(r, a):
        seen, cur = [a], a
        while True:
            b = located.get((r, cur))
            if b in (None, "missing_protection") or (r, cur) not in present:
                return None
            if b == cur:
                return cur if cur != a else None
            if b in seen or (r, b) not in present:
                if not cycle:
                    return None
                cyc = seen[seen.index(b):] if b in seen else []
                if len(cyc) != 2:
                    return None
                w = stronger(r, *cyc)
                CYCLES.append((CASE_TAG[0], r, tuple(sorted(cyc)), dict((c, strength.get((r, c), 0.0)) for c in cyc)))
                if w != a and strength.get((r, w), 0.0) - strength.get((r, a), 0.0) < cycle_delta:
                    return None  # sweep only: near-tie cycles keep both
                return w if w != a else None
            seen.append(b)
            cur = b

    drop = {}
    for (r, a) in present:
        t = holder(r, a)
        if t is None:
            continue
        if cycle:
            in_cycle = located.get((r, t)) not in (None, t) and located.get((r, located.get((r, t)))) == t
            if not in_cycle and strength.get((r, a), 0.0) - strength.get((r, t), 0.0) > margin:
                continue
        elif strength.get((r, t), 0.0) < strength.get((r, a), 0.0):
            continue
        drop[(r, a)] = t
    return drop


CFG_MAIN = dict(cycle=False, margin=0.0, append_support=False)
CFG_CAND = dict(cycle=True, margin=D.DEDUPE_STRENGTH_MARGIN, append_support=True)


def donor_decision(donors, i, kind, key, optset=None):
    """Answer of the same question in donor passes (mean probabilities), or "none" when no donor asked it. kind: select|consolidate."""
    ps = []
    for d in donors:
        st = stages(PRED[d][i])
        if kind == "select":
            a = st.get("rule_selection", {"answers": {}})["answers"].get(key)
            if a is not None and {x for x in a["probabilities"] if x != SEV} == optset:
                ps.append(a["probabilities"])
        else:
            c = st.get("consolidation")
            if c:
                for n_, p in enumerate(c["pairs"]):
                    if frozenset(map(tuple, zip(p["rules"], p["clauses"]))) == key:
                        ps.append(c["answers"][f"consolidate_{n_}"]["probabilities"])
    if not ps:
        return "none"
    mean = {l: sum(p[l] for p in ps) / len(ps) for l in ps[0]}
    top = max(mean, key=mean.get)
    return (top if top != SEV and mean[top] >= 0.5 else None), len(ps)


TRANSPLANT = Counter()


def replay_pass(name, *, dedupe_cfg, reason_t=None, select=True, consolidate=True, unknown="strict", donors=()):
    """Re-decide every case of a recorded pass. reason_t: accept rule_reason when recorded decision OR P(rule_reason) >= reason_t."""
    out, unknown_cases, changed = {}, [], 0
    for i in IDS:
        pred = PRED[name][i]
        st = stages(pred)
        qm, pos, nscope = qmap(pred)
        by_id = PARTS[i]
        ev = st.get("evidence_and_reason", {"answers": {}})["answers"]
        base = {(f["rule_id"], f["clause_id"]): f for f in pred["findings"]}
        fnd, located, refs, strength, unk = {}, {}, {}, {}, False
        for q in pos:
            k = qm[q]
            f = copy.deepcopy(base[k])
            p = st["defects"]["answers"][q]["noul"]
            strength[k] = st["applicability"]["answers"][q]["probabilities"]["assessable"] * p
            located[k] = ev[q]["decision"] or ev[q]["choice"]
            refs[k] = {c for c in (ev[q]["decision"], ev[q + "_support"]["decision"]) if c in by_id}
            rr = ev[q + "_reason"]
            ok = rr["decision"] == "rule_reason" or (reason_t is not None and rr["probabilities"]["rule_reason"] >= reason_t)
            f = {kk: v for kk, v in f.items() if kk not in ("evidence_kind", "reason_code")}
            if not ok:
                f.update(status="insufficient_context", probability=None, evidence=[],
                         reason="The candidate defect reason is not established by the supplied context.")
            elif ev[q]["decision"] is None:
                f.update(status="insufficient_context", probability=None, evidence=[], reason="A candidate defect lacked grounded evidence.")
            else:
                loc = ev[q]["decision"]
                span = by_id[k[1]] if loc == "missing_protection" else by_id[loc]
                spans = [{"start": span["start"], "end": span["end"]}]
                sup = ev[q + "_support"]["decision"]
                if sup is not None:
                    extra = {x: by_id[sup][x] for x in ("start", "end")}
                    if extra not in spans:
                        spans.append(extra)
                f.update(status="present", probability=p, evidence=spans, evidence_kind="omission_scope" if loc == "missing_protection" else "clause",
                         reason_code=k[0], reason=next(r["reason"] for r in reg["rules"] if r["id"] == k[0]))
            fnd[k] = f
        # select_rules
        by_clause = defaultdict(list)
        for k, f in fnd.items():
            if f["status"] == "present":
                by_clause[k[1]].append(k)
        rs = st.get("rule_selection", {"answers": {}})["answers"]
        if select:
            groups = {}
            pruned = set()
            for c, ks in by_clause.items():
                if len(ks) < 2:
                    continue
                for a in ks:
                    if any(FAMILIES[b[0]].isdisjoint(FAMILIES[a[0]]) and strength[b] > strength[a] + D.PRUNE_MARGIN for b in ks):
                        pruned.add(a)
                g = [a for a in ks if a not in pruned]
                if len(g) > 1:
                    groups[c] = g
            for a in pruned:
                f = fnd[a]
                f.pop("evidence_kind", None); f.pop("reason_code", None)
                f.update(status="absent", probability=None, evidence=[], reason="Another rule family is clearly stronger on this clause.")
            for c, g in groups.items():
                a = rs.get(f"select_{c}")
                if a is None or {x for x in a["probabilities"] if x != SEV} != {x[0] for x in g}:
                    unk = True
                    continue
                picked = a["decision"]
                if donors:
                    dd = donor_decision(donors, i, "select", f"select_{c}", {x[0] for x in g})
                    if dd != "none":
                        picked = dd[0]; TRANSPLANT["select_overridden"] += 1
                    else:
                        TRANSPLANT["select_kept_cand"] += 1
                if picked is not None:
                    for k in g:
                        if k[0] != picked:
                            f = fnd[k]
                            f.pop("evidence_kind", None); f.pop("reason_code", None)
                            f.update(status="absent", probability=None, evidence=[], reason=f"Another rule ({picked}) names the defect established on this clause.")
        # consolidate_doc_siblings
        if consolidate:
            cons = st.get("consolidation", {"answers": {}, "pairs": []})
            rec = {frozenset(map(tuple, zip(p["rules"], p["clauses"]))): f"consolidate_{n}" for n, p in enumerate(cons["pairs"])}
            present = [k for k, f in fnd.items() if f["status"] == "present"]
            pairs = []
            for x, a in enumerate(present):
                for b in present[x + 1:]:
                    if a[0] == b[0] or a[1] == b[1] or FAMILIES[a[0]].isdisjoint(FAMILIES[b[0]]):
                        continue
                    if b[1] in refs.get(a, ()) or a[1] in refs.get(b, ()):
                        pairs.append((a, b))
            for a, b in pairs:
                key = rec.get(frozenset([a, b]))
                if key is None:
                    unk = True
                    continue
                picked = cons["answers"][key]["decision"]
                if donors:
                    dd = donor_decision(donors, i, "consolidate", frozenset([a, b]))
                    if dd != "none":
                        picked = dd[0]; TRANSPLANT["consolidate_overridden"] += 1
                    else:
                        TRANSPLANT["consolidate_kept_cand"] += 1
                if picked is None or picked == SEV:
                    continue
                if fnd[a]["status"] != "present" or fnd[b]["status"] != "present":
                    continue
                loser = b if a[0] == picked else a
                f = fnd[loser]
                f.pop("evidence_kind", None); f.pop("reason_code", None)
                f.update(status="absent", probability=None, evidence=[], reason=f"Another same-family rule ({picked}) is the operative defect for this obligation elsewhere in the document.")
        # dedupe
        present = {k: f for k, f in fnd.items() if f["status"] == "present"}
        CASE_TAG[0] = (name, i)
        if D.DEDUPE:
            drop = dedupe_replay(present, located, strength, **dedupe_cfg)
            if dedupe_cfg["append_support"]:
                for k, t in drop.items():
                    for sp in present[k]["evidence"]:
                        if sp not in present[(k[0], t)]["evidence"]:
                            present[(k[0], t)]["evidence"].append(dict(sp))
            for k, t in drop.items():
                f = fnd[k]
                f.pop("evidence_kind", None); f.pop("reason_code", None)
                f.update(status="absent", probability=None, evidence=[], reason=f"Same defect is located in {t}, which is reported.")
        new = copy.deepcopy(pred)
        for f in new["findings"]:
            k = (f["rule_id"], f["clause_id"])
            if k in fnd:
                f.clear(); f.update(fnd[k])
        if unk:
            unknown_cases.append(i)
            if unknown == "strict":
                new = pred
        out[i] = new
    return out, unknown_cases


def scored(preds):
    s = score([cases[i] for i in IDS], [gold[i] for i in IDS], [preds[i] for i in IDS], rule_version=RV, rule_hash=RH)
    t = s["summary"]
    return {"exact": t["exact_cases"], "exact_pct": round(100 * t["exact_case_accuracy"], 1), "tp": t["tp"], "fp": t["fp"], "fn": t["fn"]}, s


def sig(preds):
    return {i: {(f["rule_id"], f["clause_id"]): (f["status"], tuple((e["start"], e["end"]) for e in f.get("evidence", []))) for f in p["findings"]} for i, p in preds.items()}


def check_qmap():
    """Gate-failed q's must map to findings whose status is the gate decision; positives to findings with probability == recorded noul."""
    for n in PASSES:
        for i in IDS:
            pred = PRED[n][i]; st = stages(pred); qm, pos, _ = qmap(pred)
            fm = {(f["rule_id"], f["clause_id"]): f for f in pred["findings"]}
            for q, a in st["applicability"]["answers"].items():
                f = fm[qm[q]]
                if a["decision"] != "assessable":
                    assert f["status"] == a["decision"], (n, i, q)
                elif q not in pos:
                    d = st["defects"]["answers"][q]
                    assert f["reason"].startswith("Defect not established") and abs((f["probability"] or d["noul"]) - d["noul"]) < 1e-9 or f["probability"] is None, (n, i, q, f["reason"])
                else:
                    assert abs(st["defects"]["answers"][q]["noul"] - (fm[qm[q]]["probability"] if fm[qm[q]]["probability"] is not None else st["defects"]["answers"][q]["noul"])) < 1e-9
    return "q->key map verified (gate decisions and defect probabilities line up)"


def self_check():
    for n in PASSES:
        cfg = CFG_MAIN if n.startswith("main") else CFG_CAND
        new, unk = replay_pass(n, dedupe_cfg=cfg, unknown="optimistic")
        bad = [i for i in IDS if sig(new)[i] != sig(PRED[n])[i]]
        assert not bad, (n, len(bad), bad[:3])
        assert not unk, (n, unk[:3])
    return "replay at recorded config reproduces status+evidence of all 150 cases in all 4 passes"


if __name__ == "__main__":
    out = {"qmap_check": check_qmap(), "self_check": self_check()}
    # ---- recorded scores
    rec = {n: scored(PRED[n])[0] for n in PASSES}
    out["recorded"] = rec
    # ---- Q1: cand misses of keys main found
    fnd_by = {n: {i: found(n, i) for i in IDS} for n in PASSES}

    def tp_count(arm, i, k):
        return sum(k in fnd_by[n][i] for n in ARMS[arm])
    cause_rule, details = Counter(), []
    gains = Counter()
    for i in IDS:
        for k in TRUTH[i]:
            m, c = tp_count("main", i, k), tp_count("cand", i, k)
            if m >= 1:
                for n in ARMS["cand"]:
                    if k not in fnd_by[n][i]:
                        t = TR[n][i][k]
                        cause_rule[(t["stage"], k[0])] += 1
                        mt = [TR[x][i][k] for x in ARMS["main"]]
                        details.append({"case": i, "rule": k[0], "clause": k[1], "main_tp_passes": m, "cand_tp_passes": c, "cand_pass": n,
                                        "cand_stage": t["stage"], "cand": {x: t.get(x) for x in ("p_assess", "noul", "p_loc", "p_ungrounded", "p_reason", "reason_n")},
                                        "main": [{x: y.get(x) for x in ("stage", "p_assess", "noul", "p_reason", "reason_n")} for y in mt]})
            if c >= 1:
                for n in ARMS["main"]:
                    if k not in fnd_by[n][i] and m < 2:
                        pass
    out["q1_details"] = details
    out["q1_cause_by_rule"] = {f"{s}|{r}": v for (s, r), v in sorted(cause_rule.items())}
    out["q1_cause_totals"] = dict(Counter(d["cand_stage"] for d in details))
    out["q1_cause_totals_robust"] = dict(Counter(d["cand_stage"] for d in details if d["main_tp_passes"] == 2 and d["cand_tp_passes"] == 0))
    # reverse direction: keys cand found (>=1) and main missed in pass -> gains, same attribution on main side
    rev = Counter()
    for i in IDS:
        for k in TRUTH[i]:
            if tp_count("cand", i, k) >= 1:
                for n in ARMS["main"]:
                    if k not in fnd_by[n][i]:
                        rev[TR[n][i][k]["stage"]] += 1
    out["q1_reverse_main_miss_of_cand_found"] = dict(rev)
    # reason-stage probabilities distribution (all gold-positive defect positives, by arm)
    def pr(arm, gold_pos):
        v = []
        for n in ARMS[arm]:
            for i in IDS:
                for k, t in TR[n][i].items():
                    if "p_reason" in t and ((k in TRUTH[i]) == gold_pos):
                        v.append(t["p_reason"])
        return v

    def summ(v):
        v = sorted(v)
        return {"n": len(v), "mean": round(sum(v) / len(v), 3) if v else None, "below_0.5": sum(x < 0.5 for x in v),
                "in_0.35_0.5": sum(0.35 <= x < 0.5 for x in v), "in_0.5_0.65": sum(0.5 <= x < 0.65 for x in v)}
    out["p_reason_dist"] = {f"{a}_{'goldpos' if g else 'goldneg'}": summ(pr(a, g)) for a in ARMS for g in (True, False)}
    # ---- Q2: FP flows
    def fp_keys(n, i):
        return found(n, i) - TRUTH[i]
    added, removed = Counter(), Counter()
    added_coc, removed_by_rule = Counter(), Counter()
    for c in ARMS["cand"]:
        for i in IDS:
            for k in fp_keys(c, i):
                if not any(k in fp_keys(m, i) for m in ARMS["main"]):
                    ms = "/".join(TR[m][i][k]["stage"] for m in ARMS["main"])
                    added[(k[0], ms)] += 1
            for m_ in ARMS["main"]:
                pass
            seen = set()
            for m in ARMS["main"]:
                for k in fp_keys(m, i):
                    if k not in seen and k not in fnd_by[c][i]:
                        seen.add(k)
                        removed[(TR[c][i][k]["stage"], k[0])] += 1
    out["q2_cand_fp_new_vs_main_stage"] = {f"{r}|main:{s}": v for (r, s), v in sorted(added.items())}
    out["q2_main_fp_removed_by_cand_stage"] = {f"{s}|{r}": v for (s, r), v in sorted(removed.items())}
    out["q2_removed_totals"] = dict(Counter({s: sum(v for (ss, _), v in removed.items() if ss == s) for s, _ in removed}))
    coc = {}
    for n in PASSES:
        coc[n] = sorted(f"{i}:{k[1]}" for i in IDS for k in fp_keys(n, i) if k[0] == "COC_TRIGGER")
    out["q2_coc_trigger_fp_keys"] = coc
    # COC_TRIGGER FP in cand pass: what happened to that key in other passes + competing rule
    coc_detail = []
    for c in ARMS["cand"]:
        for i in IDS:
            for k in fp_keys(c, i):
                if k[0] == "COC_TRIGGER":
                    coc_detail.append({"case": i, "clause": k[1], "cand_pass": c, "gold_rules_on_clause": sorted(r for r, cl in TRUTH[i] if cl == k[1]),
                                       "stages_in_other_passes": {n: TR[n][i][k]["stage"] for n in PASSES if n != c},
                                       "p_reason": TR[c][i][k].get("p_reason"), "noul": TR[c][i][k].get("noul")})
    out["q2_coc_trigger_fp_detail"] = coc_detail
    # FP by rule per pass
    fpr = {}
    for n in PASSES:
        cnt, fnc = Counter(), Counter()
        for i in IDS:
            for k in fp_keys(n, i):
                cnt[k[0]] += 1
            for k in TRUTH[i] - found(n, i):
                fnc[k[0]] += 1
        fpr[n] = {"fp": dict(cnt), "fn": dict(fnc)}
    out["fp_fn_by_rule"] = fpr
    # ---- Q3 noise
    def flips(a, b):
        r = {"tp_flip": 0, "fp_flip": 0}
        for i in IDS:
            r["tp_flip"] += len((found(a, i) & TRUTH[i]) ^ (found(b, i) & TRUTH[i]))
            r["fp_flip"] += len((found(a, i) - TRUTH[i]) ^ (found(b, i) - TRUTH[i]))
        r["keys_changed_total"] = r["tp_flip"] + r["fp_flip"]
        r["cases_with_any_change"] = sum(found(a, i) != found(b, i) for i in IDS)
        return r
    out["q3_flips"] = {"main1_vs_main2": flips("main1", "main2"), "cand1_vs_cand2": flips("cand1", "cand2"),
                       "main1_vs_cand1": flips("main1", "cand1"), "main2_vs_cand2": flips("main2", "cand2"),
                       "main1_vs_cand2": flips("main1", "cand2"), "main2_vs_cand1": flips("main2", "cand1")}
    # case-clustered bootstrap of (cand - main) arm-mean FN / FP / exact (cases resampled, passes averaged)
    per = {}
    for n in PASSES:
        _, s = scored(PRED[n])
        per[n] = {i: None for i in IDS}
    def case_metric(n, i):
        f = found(n, i)
        return (len(TRUTH[i] - f), len(f - TRUTH[i]))
    pc = {n: {i: case_metric(n, i) for i in IDS} for n in PASSES}
    exact_case = {}
    for n in PASSES:
        exact_case[n] = {}
        for i in IDS:
            s = score([cases[i]], [gold[i]], [PRED[n][i]], rule_version=RV, rule_hash=RH)["summary"]["exact_cases"]
            exact_case[n][i] = s
    def arm_vals(arm, i, idx):
        return sum(pc[n][i][idx] for n in ARMS[arm]) / 2
    rng = random.Random(0)
    boots = {"fn": [], "fp": [], "exact": []}
    for _ in range(5000):
        pick = [IDS[rng.randrange(len(IDS))] for _ in IDS]
        boots["fn"].append(sum(arm_vals("cand", i, 0) - arm_vals("main", i, 0) for i in pick))
        boots["fp"].append(sum(arm_vals("cand", i, 1) - arm_vals("main", i, 1) for i in pick))
        boots["exact"].append(sum((sum(exact_case[n][i] for n in ARMS["cand"]) - sum(exact_case[n][i] for n in ARMS["main"])) / 2 for i in pick))
    def ci(v):
        v = sorted(v)
        return [round(v[125], 2), round(v[4874], 2)]
    out["q3_bootstrap_cand_minus_main_per_pass"] = {
        "fn": {"point": round(sum(arm_vals("cand", i, 0) - arm_vals("main", i, 0) for i in IDS), 2), "ci95": ci(boots["fn"])},
        "fp": {"point": round(sum(arm_vals("cand", i, 1) - arm_vals("main", i, 1) for i in IDS), 2), "ci95": ci(boots["fp"])},
        "exact_cases": {"point": round(sum((sum(exact_case[n][i] for n in ARMS["cand"]) - sum(exact_case[n][i] for n in ARMS["main"])) / 2 for i in IDS), 2), "ci95": ci(boots["exact"])}}
    out["q3_within_arm_pass_fn"] = {n: sum(v[0] for v in pc[n].values()) for n in PASSES}
    out["q3_within_arm_pass_fp"] = {n: sum(v[1] for v in pc[n].values()) for n in PASSES}
    # ---- Q4 counterfactuals
    grid = {}
    for n in PASSES:
        for dname, dcfg in (("dedupe_main", CFG_MAIN), ("dedupe_cand", CFG_CAND), ("dedupe_cycle_only", dict(cycle=True, margin=0.0, append_support=True)),
                            ("dedupe_margin_only", dict(cycle=False, margin=D.DEDUPE_STRENGTH_MARGIN, append_support=False))):
            for t in (None, 0.45, 0.4, 0.35):
                for mode in ("strict", "optimistic"):
                    new, unk = replay_pass(n, dedupe_cfg=dcfg, reason_t=t, unknown=mode)
                    if t is None and mode == "optimistic":
                        continue
                    s, _ = scored(new)
                    s["unknown_question_cases"] = len(unk)
                    grid[f"{n}|{dname}|reason_t={t}|{mode}"] = s
        for nm, kw in (("no_select_no_consolidate", dict(select=False, consolidate=False)), ("no_select", dict(select=False)), ("no_consolidate", dict(consolidate=False))):
            new, _ = replay_pass(n, dedupe_cfg=CFG_MAIN if n.startswith("main") else CFG_CAND, unknown="optimistic", **kw)
            grid[f"{n}|recorded_dedupe|{nm}"] = scored(new)[0]
    out["q4_grid"] = grid

    # ---- anatomy additions
    # demotion quality per stage and arm: gold-positive keys demoted (recall cost) vs gold-negative keys demoted (FP removed), per pass
    DEM = ["reason_unsubstantiated", "location_ungrounded", "prune_family", "select_rules", "consolidate", "dedupe", "defect_below_cut", "gate_insufficient", "gate_not_applicable"]
    dq = {}
    for arm, ns in ARMS.items():
        for st_ in DEM:
            tpl = sum(1 for n in ns for i in IDS for k, t in TR[n][i].items() if t["stage"] == st_ and k in TRUTH[i]) / 2
            fpr_ = sum(1 for n in ns for i in IDS for k, t in TR[n][i].items() if t["stage"] == st_ and k not in TRUTH[i]) / 2
            dq.setdefault(st_, {})[arm] = {"gold_pos_demoted_per_pass": tpl, "gold_neg_demoted_per_pass": fpr_}
    out["demotion_quality_per_pass"] = dq
    # dedupe anatomy in recorded passes
    anat = []
    for n in PASSES:
        for i in IDS:
            for k, t in TR[n][i].items():
                if t["stage"] == "dedupe":
                    fr = next(f for f in PRED[n][i]["findings"] if (f["rule_id"], f["clause_id"]) == k)
                    h = re.search(r"located in (\S+),", fr["reason"]).group(1)
                    hk = (k[0], h)
                    # was it a 2-cycle?
                    ev = stages(PRED[n][i])["evidence_and_reason"]["answers"]
                    qm, _, _ = qmap(PRED[n][i])
                    inv = {v: q for q, v in qm.items()}
                    cyc = hk in inv and (ev[inv[hk]]["decision"] or ev[inv[hk]]["choice"]) == k[1]
                    anat.append({"pass": n, "case": i, "rule": k[0], "dropped": k[1], "holder": h, "two_cycle": bool(cyc),
                                 "dropped_is_gold": k in TRUTH[i], "holder_is_gold": hk in TRUTH[i],
                                 "holder_present_final": hk in found(n, i)})
    out["dedupe_anatomy"] = anat
    cnt = Counter((a["pass"][:4], a["two_cycle"], a["dropped_is_gold"], a["holder_is_gold"]) for a in anat)
    out["dedupe_anatomy_counts"] = {f"{a}|cycle={c}|dropped_gold={d}|holder_gold={h}": v for (a, c, d, h), v in sorted(cnt.items(), key=str)}
    # consolidation / selection anatomy for COC-family keys
    cons = []
    for n in PASSES:
        for i in IDS:
            st = stages(PRED[n][i])
            c = st.get("consolidation")
            if c:
                for j, p in enumerate(c["pairs"]):
                    a = c["answers"][f"consolidate_{j}"]
                    ks = list(zip(p["rules"], p["clauses"]))
                    cons.append({"pass": n, "case": i, "pairs": [f"{r}@{cl}" for r, cl in ks], "gold": [k in TRUTH[i] for k in ks],
                                 "strength": [round(x, 2) for x in p["strength"]], "picked": a["decision"],
                                 "probs": {k_: round(v, 2) for k_, v in a["probabilities"].items()}})
    out["consolidation_pairs"] = cons
    sel = []
    for n in PASSES:
        for i in IDS:
            st = stages(PRED[n][i])
            s_ = st.get("rule_selection")
            if s_:
                for q, a in s_["answers"].items():
                    cid = q[len("select_"):]
                    sel.append({"pass": n, "case": i, "clause": cid, "options": sorted(x for x in a["probabilities"]), "picked": a["decision"],
                                "probs": {k_: round(v, 2) for k_, v in a["probabilities"].items()},
                                "gold_rules_on_clause": sorted(r for r, cl in TRUTH[i] if cl == cid)})
    out["selection_questions"] = sel
    # recorded-answer quality of select and consolidate questions: did the pick land on a gold rule
    def pick_ok(pass_prefix):
        r = Counter()
        for s_ in sel:
            if s_["pass"].startswith(pass_prefix) and s_["picked"] is not None:
                r["pick_gold" if s_["picked"] in s_["gold_rules_on_clause"] else "pick_not_gold"] += 1
            elif s_["pass"].startswith(pass_prefix):
                r["no_pick"] += 1
        return dict(r)
    out["select_pick_quality"] = {a: pick_ok(a) for a in ARMS}

    # two-cycle winner policy: which clause of each 2-clause cycle is gold (unordered cycle counted once per pass)
    CYCLES.clear()
    for n in PASSES:
        replay_pass(n, dedupe_cfg=CFG_CAND, unknown="optimistic")
    uniq = {}
    for (n, i), r, cyc, st_ in CYCLES:
        uniq[(n, i, r, cyc)] = st_
    def order_(c):
        return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(c))]
    pol = {}
    for arm in ("main", "cand"):
        c = Counter()
        for (n, i, r, cyc), st_ in uniq.items():
            if not n.startswith(arm):
                continue
            ga, gb = ((r, cyc[0]) in TRUTH[i]), ((r, cyc[1]) in TRUTH[i])
            c[f"gold={int(ga)+int(gb)}"] += 1
            if ga != gb:
                gold_c = cyc[0] if ga else cyc[1]
                strong = max(cyc, key=lambda x: (st_[x], order_(x)))
                later = max(cyc, key=order_)
                earlier = min(cyc, key=order_)
                c["one_gold:stronger_picks_gold"] += strong == gold_c
                c["one_gold:later_picks_gold"] += later == gold_c
                c["one_gold:earlier_picks_gold"] += earlier == gold_c
        pol[arm] = dict(c)
    out["two_cycle_policy"] = pol

    # approximate contrast reversion: replay cand with MAIN's recorded select/consolidate answers wherever main asked the same question
    tp = {}
    for n in ("cand1", "cand2"):
        for dname, dcfg in (("dedupe_cand", CFG_CAND), ("dedupe_main", CFG_MAIN)):
            TRANSPLANT.clear()
            new, unk = replay_pass(n, dedupe_cfg=dcfg, unknown="optimistic", donors=("main1", "main2"))
            s = scored(new)[0]
            s["coverage"] = dict(TRANSPLANT)
            tp[f"{n}|{dname}"] = s
    out["q4_transplant_main_select_consolidate_answers_into_cand"] = tp
    cp = {}
    for arm in ARMS:
        c = Counter()
        for p in cons:
            if p["pass"].startswith(arm):
                if sum(p["gold"]) == 1 and p["picked"] not in (None, SEV):
                    c["one_gold:picked_gold"] += p["gold"][[x.split("@")[0] for x in p["pairs"]].index(p["picked"])]
                    c["one_gold:picked_total"] += 1
                c["pairs"] += 1
                c["no_pick"] += p["picked"] in (None, SEV)
        cp[arm] = dict(c)
    out["consolidate_pick_quality"] = cp

    # two-cycle winner = later clause regardless of strength (dev-fast observation; confirm on val-2 before adopting)
    lat = {}
    for n in PASSES:
        for mname, kw in (("later_policy", dict(cycle_policy="later")), ("later_policy+reason_t0.45", dict(cycle_policy="later"))):
            t = 0.45 if "reason" in mname else None
            new, unk = replay_pass(n, dedupe_cfg=dict(CFG_CAND, **kw), reason_t=t, unknown="strict")
            s = scored(new)[0]; s["unknown_question_cases"] = len(unk)
            lat[f"{n}|{mname}"] = s
    out["q4_cycle_later_policy"] = lat
    for arm, ns in ARMS.items():
        for key in ("later_policy",):
            out.setdefault("q4_cycle_later_policy_arm_mean", {})[f"{arm}|{key}"] = {
                m: round(sum(lat[f"{n}|{key}"][m] for n in ns) / 2, 2) for m in ("exact", "fp", "fn")}
    # dedupe two-cycle tie-break sensitivity (dev-fast tuning only; confirm on val-2)
    sweep = {}
    for n in PASSES:
        for delta in (0.0, 0.02, 0.05, 0.1, 0.2, 1.0):
            cfg = dict(CFG_CAND, cycle_delta=delta)
            new, _ = replay_pass(n, dedupe_cfg=cfg, unknown="optimistic")
            sweep[f"{n}|cycle_delta={delta}"] = scored(new)[0]
    out["dedupe_cycle_delta_sweep"] = sweep
    (HERE / "diagnosis.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    print("wrote diagnosis.json", len(grid), "grid rows")
