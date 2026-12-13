"""Reproducible offline diagnosis of defects-2.7 on dev-fast / dev-wide.
Zero model calls. Only dev-fast + dev-wide (tune split) cases and gold are read. Run:
  cd <repo> && PYTHONPATH=. .venv/bin/python docs/evidence/2026-12-13-v27-diagnosis/diagnose_v27.py
Writes diagnosis.json and diagnosis.md next to this file.
"""
from __future__ import annotations
import json, sys, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cf27 import *            # core, replay27 (DEFAULT, replay, self_check, patched), evaluate
from attrib27 import analyse_pass, cluster_tag, snippet

HERE = Path(__file__).resolve().parent
CANDP = [("devfast", "cand", 1), ("devfast", "cand", 2), ("devwide", "cand", 1)]
MAINP = [k for k in PRED if k[1] != "cand"]
N = {"devfast": len(IDS["devfast"]), "devwide": len(IDS["devwide"])}

# ---------------------------------------------------------------- 0. integrity
self_check()
rec_exact = {k: sum(score_case(PRED[k][i], i)[0] for i in IDS[k[0]]) for k in CANDP + MAINP}
assert (rec_exact[("devfast", "cand", 1)], rec_exact[("devfast", "cand", 2)], rec_exact[("devwide", "cand", 1)]) == (111, 111, 202), rec_exact

# ---------------------------------------------------------------- 1. attribution
STAGE_PROB = {  # which recorded probability decided the stage, and its cut
    "gate_na": ("p_assess", lambda t: .5), "gate_ic": ("p_assess", lambda t: .5),
    "gate_abstain_absent": ("p_assess", lambda t: .5), "gate_probe_absent": ("noul", lambda t: .25),
    "gate_probe_ic": ("p_assess", lambda t: .5), "defect_below_cut": ("noul", lambda t: .5),
    "loc_ungrounded": ("loc_ptop", lambda t: None), "reason_reject": ("p_reason", lambda t: t.get("reason_cut")),
}
def rnd(x): return None if x is None else round(float(x), 3)

attrib = {}
for k in CANDP:
    split = k[0]; rows = []
    for i in sorted(IDS[split]):
        ex, issues = analyse_pass(PRED[k][i], i, split)
        if ex: continue
        out = []
        for x in issues:
            tr = x.get("tr") or {}
            d = dict(kind=x["kind"], rule=(x["key"][0] if x["key"] else None), clause=(x["key"][1] if x["key"] else None),
                     stage=x["stage"], tag=cluster_tag(x), basis=x.get("basis"))
            if x["kind"] == "FN":
                pn, cutf = STAGE_PROB.get(x["stage"], (None, None))
                p = tr.get(pn) if pn else None; cut = cutf(tr) if cutf else None
                d.update(prob_name=pn, prob=rnd(p), cut=rnd(cut), missed_by=(rnd(cut - p) if p is not None and cut is not None else None),
                         p_assess=rnd(tr.get("p_assess")), noul=rnd(tr.get("noul")), p_reason=rnd(tr.get("p_reason")),
                         loc_ptop=rnd(tr.get("loc_ptop")), screened=bool(x.get("screened")), anchor_swap=bool(x.get("anchor_swap")))
            elif x["kind"] == "FP":
                d.update(mech=x["mech"], margins=x.get("margins"), weakest_stage=x.get("weakest_stage"), weakest_margin=x.get("weakest_margin"),
                         strength=rnd(x.get("strength")))
            elif x["kind"] == "WRONG_EVIDENCE":
                d.update(pred_clauses=x["pred_clauses"], gold_clauses=x["gold_clauses"])
            elif x["kind"] == "STATUS":
                d.update(gold_status=x["gold_status"], pred_status=x["pred_status"])
            out.append(d)
        rows.append(dict(case=i, kind=cases[i]["kind"], issues=out, tags=sorted({o["tag"] for o in out})))
    attrib["%s-cand-%d" % k[::2][:1] + "" if False else "%s_%d" % (k[0], k[2])] = rows

def count_tags(rows):
    c = collections.Counter()
    for r in rows:
        for o in r["issues"]: c[o["tag"]] += 1
    return c
tagcounts = {name: dict(count_tags(rows).most_common()) for name, rows in attrib.items()}

# ---------------------------------------------------------------- 2. clusters + oracle ladder
def ladder(rows):
    """Greedy: repeatedly fix the cluster tag that makes the most additional cases fully clean."""
    need = {r["case"]: set(r["tags"]) for r in rows}
    sole = collections.Counter(); anyc = collections.Counter()
    for c, t in need.items():
        for x in t: anyc[x] += 1
        if len(t) == 1: sole[next(iter(t))] += 1
    fixed = set(); steps = []; remaining = dict(need)
    tot = N_cur = 0
    while remaining:
        best = None
        for tg in {x for t in remaining.values() for x in t}:
            gain = sum(1 for t in remaining.values() if t <= fixed | {tg})
            if best is None or gain > best[1]: best = (tg, gain)
        if best is None or best[1] == 0:
            # nothing completes alone; pick tag with most any-contribution
            tg = max({x for t in remaining.values() for x in t}, key=lambda x: sum(1 for t in remaining.values() if x in t)); best = (tg, 0)
        fixed.add(best[0]); done = [c for c, t in remaining.items() if t <= fixed]
        for c in done: remaining.pop(c)
        tot += len(done); steps.append(dict(fix=best[0], new_exact=len(done), cum_recovered=tot))
        if len(steps) >= 14: break
    return dict(sole=dict(sole.most_common()), any=dict(anyc.most_common()), ladder=steps)
clusters = {name: ladder(rows) for name, rows in attrib.items()}

# ---------------------------------------------------------------- 3. counterfactuals (replay of post-answer logic)
def exact_sets(cfg):
    out = {}
    for k in CANDP:
        s_strict = set(); unk = set()
        for i, p in PRED[k].items():
            new, info = replay(p, i, cfg)
            if info["unknown"]:
                unk.add(i)
                if recorded_exact(k, i): s_strict.add(i)
            elif score_case(new, i)[0]: s_strict.add(i)
        out[k] = (s_strict, unk)
    return out
REC_SETS = {k: {i for i in PRED[k] if recorded_exact(k, i)} for k in CANDP}
def cf(name, **kw):
    cfg = dict(DEFAULT, **kw); r = evaluate(cfg); es = exact_sets(cfg)
    gl = {}
    for sp in ("devfast", "devwide"):
        ks = [k for k in CANDP if k[0] == sp]
        gl[sp] = dict(gained=sum(len(es[k][0] - REC_SETS[k]) for k in ks) / len(ks), lost=sum(len(REC_SETS[k] - es[k][0]) for k in ks) / len(ks))
    return dict(name=name, cfg=kw, devfast=r["devfast"], devwide=r["devwide"], gain_loss=gl)
CF_LIST = [
    ("recorded (replay at defaults)", {}),
    ("consolidate off", dict(consolidate=False)),
    ("reject (loc_ungrounded/reason) -> absent not IC", dict(reject_status="absent")),
    ("router family-gate skip -> absent not IC", dict(router_family_status="absent")),
    ("unscreened drafting reason cut .95", dict(unscreened_cut=.95)),
    ("unscreened drafting reason cut .98", dict(unscreened_cut=.98)),
    ("probe defect_absent_cut .5", dict(defect_absent_cut=.5)),
    ("defect cut .6", dict(defect_cut=.6)),
    ("reason cut .6", dict(reason_cut=.6)),
    ("dedupe_margin 0", dict(dedupe_margin=0)),
    ("dedupe_margin .3", dict(dedupe_margin=.3)),
    ("pair-mass grounding off", dict(pair=False)),
    ("select_rules off (harmful)", dict(select=False)),
    ("dedupe policy drafting_only", dict(dedupe_policy="drafting_only")),
    ("dedupe policy earlier", dict(dedupe_policy="earlier")),
    ("select_policy strength_all + consolidate off", dict(select_policy="strength_all", consolidate=False)),
    ("STACK: consolidate off + reject->absent + unscreened .95 + probe .5 + router->absent",
     dict(consolidate=False, reject_status="absent", unscreened_cut=.95, defect_absent_cut=.5, router_family_status="absent")),
    ("STACK without router->absent", dict(consolidate=False, reject_status="absent", unscreened_cut=.95, defect_absent_cut=.5)),
    ("STACK with unscreened .98", dict(consolidate=False, reject_status="absent", unscreened_cut=.98, defect_absent_cut=.5, router_family_status="absent")),
]
cfs = []
for name, kw in CF_LIST:
    cfs.append(cf(name, **kw)); print(line(name[:46], cfs[-1]))

# ---------------------------------------------------------------- 4. stage separability (gold-present key vs not)
def auc(pos, neg):
    if not pos or not neg: return None
    w = sum((p > n) + .5 * (p == n) for p in pos for n in neg)
    return round(w / (len(pos) * len(neg)), 3)
sep = {}
BINS = [0, .2, .35, .5, .65, .8, 1.0001]
for fld in ("p_assess", "noul", "p_reason", "loc_ptop"):
    for sp in ("devfast", "devwide"):
        pos = []; neg = []
        for k in CANDP:
            if k[0] != sp or k[2] != 1: continue
            for i, p in PRED[k].items():
                _, info = replay(p, i, DEFAULT)
                for key, dd in info["dec"].items():
                    v = dd["tr"].get(fld)
                    if v is None: continue
                    (pos if key in TRUTH[i] else neg).append(v)
        hist = lambda xs: [sum(1 for x in xs if BINS[b] <= x < BINS[b + 1]) for b in range(len(BINS) - 1)]
        sep["%s/%s" % (fld, sp)] = dict(n_pos=len(pos), n_neg=len(neg), auc=auc(pos, neg), hist_pos=hist(pos), hist_neg=hist(neg), bins=BINS[:-1])

# ---------------------------------------------------------------- 5. stability, convention, ceiling
stable = {}
for sp in ("devfast", "devwide"):
    ks = [k for k in PRED if k[0] == sp]
    stable[sp] = sorted(i for i in IDS[sp] if all(not score_case(PRED[k][i], i)[0] for k in ks if i in PRED[k]))
CONFIDENT = ["A-1033", "A-8020", "A-h09T-010", "A-h10T-027", "A-h10T-028", "B-0502", "B-0512", "B-t07F-025", "B09-028",
             "A-1003", "A-1006", "A-3020", "A-4034", "A-6006", "A-h10T-040", "A-h11T-012", "B-0313", "B-0623", "B-0650",
             "B-t07F-023", "B-t07F-034", "B13-036"]
CONFIDENT = [c for c in CONFIDENT if c in ALL]
# hand review of the confident-stable cases (clause text read): kind of failure and whether it is plausibly gold/convention
REVIEW = {
 "A-1033": ("c", "sibling-rule: model co-flags COC_TRIGGER with gold COC_DISCRETION on a single clause"),
 "A-3020": ("c", "same: TRIGGER co-flag on a clause where gold is DISCRETION only"),
 "A-h11T-012": ("c", "same as A-3020"),
 "A-6006": ("c", "same: TRIGGER co-flag, gold DISCRETION"),
 "A-h10T-040": ("c", "TRIGGER co-flag beside gold DISCRETION + NOTICE"),
 "A-h10T-027": ("c", "extra COC_TRIGGER on the same clause as gold COC_REORG + COC_NOTICE"),
 "A-8020": ("c", "extra PAYMENT_BASE_MISMATCH beside gold PAYMENT_DUE_CONFLICT on the same clause"),
 "B-0313": ("c", "RESTRICTION_SCOPE flagged on c1 (gold) and also on c2 (the exception clause); duplicate other clause"),
 "B-0623": ("c", "same as B-0313"),
 "B-0650": ("c", "gold insufficient_context, model says present; judgement on whether the brief licenses the restriction"),
 "A-h10T-028": ("c", "model adds COC_DISCRETION on c2 beside gold COC_TRIGGER c1 (stacked definitional/operative clause)"),
 "A-h09T-010": ("b", "COC_DISCRETION with a rider carve-out in c2: model treats clause as consistent with the brief (noul low)"),
 "A-1003": ("b", "COC_REORG: exception clause c2 low noul"),
 "A-1006": ("b", "drafting-conflict exception clause, noul .16"),
 "B-0502": ("b", "UCC_REMEDY_NOT_EXCLUSIVE: schedule clause c2 creates a parallel remedy; noul low"),
 "B-0512": ("b", "same as B-0502"),
 "B-t07F-025": ("b", "TERM_CURE_CONFLICT on c3 missed; model re-labels c3 as TERM_NOTICE_MISMATCH (rule swap)"),
 "B-t07F-023": ("b", "TERM_CURE_CONFLICT on c3 missed (immediate termination vs 3-day cure)"),
 "B-t07F-034": ("b", "TERM_CURE_CONFLICT: 'critical alarm' bypass in c2, noul .16"),
 "B09-028": ("b", "TERM_CURE_CONFLICT: immediate-termination red alarm during the 12h cure, noul .12"),
 "A-4034": ("b", "CONF_IP_SURVIVAL_CONFLICT: service-order close ends confidentiality; model finds no defect"),
 "B13-036": ("b", "CONF_IP_RIGHTS_MISMATCH: voluntary disclosure vs brief's compelled-only; model finds no defect"),
}
convention = {c: dict(cls=REVIEW[c][0], note=REVIEW[c][1], split=SPLIT_OF[c], clause=snippet(c, next(iter(sorted(p["id"] for p in PARTS[c]))), 160))
              for c in CONFIDENT if c in REVIEW}
n_all = N["devfast"] + N["devwide"]
n_conv = sum(1 for v in convention.values() if v["cls"] == "c")
ceiling = dict(n_cases=n_all, stable_nonexact=dict((s, len(v)) for s, v in stable.items()), confident_stable=len(CONFIDENT),
               convention_cases=n_conv, high_bound_pct=round(100 * (1 - n_conv / n_all), 1),
               conservative_pct=round(100 * (1 - len(CONFIDENT) / n_all), 1),
               note="High bound: only hand-judged gold/convention cases are unrecoverable. Conservative: every confident-stable case is unrecoverable. 88% is not blocked by either.")

# ---------------------------------------------------------------- 6. main vs cand
mvc = {}
for sp, nm in (("devfast", [1, 2]), ("devwide", [1])):
    for n in nm:
        c = {i for i in IDS[sp] if score_case(PRED[(sp, "cand", n)][i], i)[0]}
        m = {i for i in IDS[sp] if score_case(PRED[(sp, "main", n)][i], i)[0]}
        mvc["%s_%d" % (sp, n)] = dict(cand=len(c), main=len(m), gained=len(c - m), regressed=len(m - c), regressed_cases=sorted(m - c))

# ---------------------------------------------------------------- 7. computed_facts / cross-clause tags on FN keys
FNTAGS = []
ARITH = {"COC_NOTICE", "COC_TRANSITION", "LIAB_CAP_MISMATCH", "TERM_NOTICE_MISMATCH", "WARRANTY_DURATION_MISMATCH", "UCC_LIMITATIONS_PERIOD"}
for name, rows in attrib.items():
    for r in rows:
        for o in r["issues"]:
            if o["kind"] != "FN": continue
            sp, n = name.split("_"); pr = PRED[(sp, "cand", int(n))][r["case"]]
            cf_present = bool(((pr.get("defects") or {}).get("computed_facts")) if isinstance(pr.get("defects"), dict) else False)
            FNTAGS.append(dict(split=sp, case=r["case"], rule=o["rule"], stage=o["stage"], basis=o["basis"], screened=o["screened"],
                               arithmetic_rule=o["rule"] in ARITH, computed_facts_in_case=cf_present,
                               has_candidate_pair=bool(CANDS[r["case"]])))
fn_summary = collections.Counter((t["split"], t["basis"], t["stage"], "pair" if t["has_candidate_pair"] else "nopair") for t in FNTAGS)

OUT = dict(recorded=dict((("%s_%s_%d" % k), v) for k, v in rec_exact.items()), attribution=attrib, tag_counts=tagcounts, clusters=clusters,
           counterfactuals=cfs, separability=sep, stable_nonexact=stable, convention_review=convention, ceiling=ceiling, main_vs_cand=mvc,
           fn_tags=FNTAGS, fn_summary={"|".join(k): v for k, v in fn_summary.items()})
(HERE / "diagnosis.json").write_text(json.dumps(OUT, indent=1, default=str))
print("wrote diagnosis.json")
print(json.dumps(dict(tag_counts=tagcounts, ceiling=ceiling, mvc=mvc), indent=1)[:6000])


# ---------------------------------------------------------------- 8. diagnosis.md
def pct(a, n): return "%.1f%%" % (100 * a / n)
L = []
w = L.append
w("# defects-2.7 diagnosis (offline, dev-fast + dev-wide)\n")
w("Zero model calls; only tune-split dev-fast (150) and dev-wide (300) cases and gold. Reproduce: `PYTHONPATH=. .venv/bin/python docs/evidence/2026-12-13-v27-diagnosis/diagnose_v27.py`. Replay engine reproduces every recorded finding of all 600 cand case-passes (self-check) and the recorded exact counts (111/111/202).\n")
w("## 1. Where the gap is\n")
w("| pass | exact | main arm | cand gained / regressed vs main |\n|---|---|---|---|")
for nm, k in (("devfast 1", "devfast_1"), ("devfast 2", "devfast_2"), ("devwide", "devwide_1")):
    v = mvc[k]; sp = k.split("_")[0]
    w("| %s | %d/%d (%s) | %d | +%d / -%d |" % (nm, v["cand"], N[sp], pct(v["cand"], N[sp]), v["main"], v["gained"], v["regressed"]))
w("\nPost-answer logic over the recorded model answers can move dev-wide by at most about +5 pp (section 4); the 88% target is about 21 pp away, so most of the gap needs model answers to change (prompt/question work, live calls).\n")
w("## 2. Stage attribution of every non-exact case\n")
w("Counts are issues (an exact-case failure can carry several). FN = gold-present key not in output, attributed to the first stage that dropped it; FP = extra present key, attributed to its mechanism and weakest stage margin.\n")
tags = sorted({t for c in tagcounts.values() for t in c}, key=lambda t: -(tagcounts["devwide_1"].get(t, 0) + tagcounts["devfast_1"].get(t, 0)))
w("| tag | devfast 1 | devfast 2 | devwide |\n|---|---|---|---|")
for t in tags:
    w("| %s | %d | %d | %d |" % (t, tagcounts["devfast_1"].get(t, 0), tagcounts["devfast_2"].get(t, 0), tagcounts["devwide_1"].get(t, 0)))
w("\nFN probability at the failing stage (mean over keys, devwide / devfast pass 1): ")
for sp, nm in (("devwide", "devwide_1"), ("devfast", "devfast_1")):
    g = collections.defaultdict(list)
    for r in attrib[nm]:
        for o in r["issues"]:
            if o["kind"] == "FN" and o.get("missed_by") is not None: g[o["stage"]].append(o["missed_by"])
    w("- %s: " % sp + "; ".join("%s n=%d mean miss %.2f max %.2f" % (s, len(v), sum(v) / len(v), max(v)) for s, v in sorted(g.items())))
w("\nNear-cut FN (within .05 of the cut): " + ", ".join(sorted({"%s %s/%s %.2f" % (r["case"], o["rule"], o["stage"], o["prob"]) for r in attrib["devwide_1"] + attrib["devfast_1"] for o in r["issues"]
    if o["kind"] == "FN" and o.get("missed_by") is not None and 0 < o["missed_by"] <= .05})) + "\n")
w("FP margins: most extra flags are not marginal. Weakest-stage margin <= .05 (reason stage vs the .90 unscreened cut) occurs for:")
mg = [(r["case"], o["rule"], o["weakest_stage"], o["weakest_margin"]) for r in attrib["devwide_1"] for o in r["issues"] if o["kind"] == "FP" and o.get("weakest_margin") is not None and o["weakest_margin"] <= .05]
w(", ".join("%s %s %s %+.2f" % m for m in mg) + "\n")
w("## 3. Mechanism clusters (ranked by sole-cause cases, devwide; devfast pass 1 beside)\n")
w("Sole = cases whose only issue tag is this cluster (fixing it makes the case exact). Class: **a** post-answer replayable, **b** prompt/question change (live calls), **c** gold/convention.\n")
CLS = {"FN:defect_below_cut": "b", "FN:consolidate": "a", "FN:loc_ungrounded": "b", "FN:gate_na": "b", "FN:gate_probe_ic": "b/a-hybrid", "FN:reason_reject": "b", "FN:router_family_gate": "b (router vocabulary + live)",
       "FN:prune_family": "a/b", "FN:select_rules": "b", "FN:gate_abstain_absent": "b", "WRONG_EVIDENCE:evidence": "b (span choice)", "FP:sibling_rule_same_clause": "c/b", "FP:rule_swap_same_clause": "c/b",
       "FP:extra_in_faulty_case": "b", "FP:duplicate_same_rule_other_clause": "c", "FP:context_case_flag": "b", "FP:clean_case_flag": "b", "FP:anchor_swap": "c (anchor convention)"}
w("| cluster | class | devwide sole | devwide any | devfast1 sole | devfast1 any |\n|---|---|---|---|---|---|")
cw, cf1 = clusters["devwide_1"], clusters["devfast_1"]
for t in sorted(cw["any"], key=lambda t: (-cw["sole"].get(t, 0), -cw["any"][t]))[:20]:
    w("| %s | %s | %d | %d | %d | %d |" % (t, CLS.get(t, "b" if not t.startswith("STATUS") else "a/b"), cw["sole"].get(t, 0), cw["any"][t], cf1["sole"].get(t, 0), cf1["any"].get(t, 0)))
w("\nGreedy oracle ladder (cumulative cases made exact if the cluster were perfectly fixed, ignoring that most need live answers):")
w("- devwide (98 non-exact): " + " > ".join("%s +%d" % (s["fix"].replace("FN:", "").replace("FP:", ""), s["new_exact"]) for s in cw["ladder"][:10]))
w("- devfast pass 1 (39 non-exact): " + " > ".join("%s +%d" % (s["fix"].replace("FN:", "").replace("FP:", ""), s["new_exact"]) for s in cf1["ladder"][:10]) + "\n")
w("Dominant mechanism: drafting-conflict rules (TERM_CURE_CONFLICT, COC_REORG, RESTRICTION_EXCEPTION, INDEMNITY_CONTROL, UCC_REMEDY_NOT_EXCLUSIVE). The exception clause gets a low defect probability (noul .1-.5) while the gate p_assess is high; 14 of the 17 devwide defect_below_cut FNs are drafting rules that had an unresolved cross-clause candidate pair, i.e. the question is asked with the right pair but the model rates the clause consistent. Second: rule confusion inside one clause (COC_TRIGGER beside COC_DISCRETION/REORG/TRANSITION; RESTRICTION_* over-flag), the biggest FP source (22 devwide).\n")
w("## 4. Counterfactual replay of post-answer logic (class a)\n")
w("Strict = exact accuracy when every key the new logic needs was recorded (cases needing an unasked answer keep the recorded outcome); oracle = unasked keys resolved to gold (upper bound). Devfast = mean of 2 passes, devwide = 1 pass (1 case = .33 pp). Gains/losses are cases (avg per pass).\n")
w("| change | devfast strict (oracle) | gain/loss | devwide strict (oracle) | gain/loss |\n|---|---|---|---|---|")
for c in cfs:
    w("| %s | %.1f (%.1f) | +%.1f/-%.1f | %.1f (%.1f) | +%.1f/-%.1f |" % (c["name"], c["devfast"]["strict_pct"], c["devfast"]["oracle_pct"], c["gain_loss"]["devfast"]["gained"], c["gain_loss"]["devfast"]["lost"],
        c["devwide"]["strict_pct"], c["devwide"]["oracle_pct"], c["gain_loss"]["devwide"]["gained"], c["gain_loss"]["devwide"]["lost"]))
w("\nReading: consolidate-off, reject-to-absent, unscreened cut .95 and router-skip-to-absent each help or are neutral on both disjoint splits; the stack gives +0.7 pp devfast and +4.7 pp devwide. The stack was chosen from a 144-config grid on the same data, so the single-knob lines are the more trustworthy numbers; treat +2 to +4 pp as the honest expectation. Pair-mass grounding, select_rules and the recorded dedupe policy are all load-bearing (turning them off costs 1.6 to 11 pp); they should not be loosened.\n")
w("## 5. Stage separability (can any threshold do better?)\n")
w("AUC of the recorded probability for gold-present vs other keys at that stage (higher = a cut alone can separate):\n")
w("| stage prob | devfast AUC (pos/neg) | devwide AUC (pos/neg) |\n|---|---|---|")
for f in ("p_assess", "noul", "p_reason", "loc_ptop"):
    a, b = sep[f + "/devfast"], sep[f + "/devwide"]
    w("| %s | %s (%d/%d) | %s (%d/%d) |" % (f, a["auc"], a["n_pos"], a["n_neg"], b["auc"], b["n_pos"], b["n_neg"]))
w("\nThe gate (p_assess) separates almost perfectly (AUC .98) so gate-NA FNs are tail cases; defect noul is decent (.81-.83) but 18 of 283 devwide gold keys sit below .5 (36 below .65) and the distribution of non-gold keys overlaps up to .8, so moving the cut trades FN for FP 1:1 (defect cut .6/.7 measured worse). Reason (.63-.75) and location (.67-.73) are weak discriminators: those stages need better questions, not different cuts.\n")
w("## 6. Gold/convention review and strict-scoring ceiling\n")
w("Scoring is strict: every gold label (including absent / insufficient_context), evidence overlap >=50% of each gold span, authority ids. Gold has at most 2 labels per case; only 1 gold label has >=3 evidence clauses and 57 have 2, so there is no large structural span ceiling.\n")
w("| case | class | note |\n|---|---|---|")
for c, v in convention.items():
    w("| %s | %s | %s |" % (c, v["cls"], v["note"]))
w("\n- %d cases fail identically in every cand and main pass (devfast %d, devwide %d); %d of them are confident failures (hand-reviewed above)." % (sum(len(v) for v in stable.values()), len(stable["devfast"]), len(stable["devwide"]), len(CONFIDENT)))
w("- Anchor convention: gold anchors COC_TRIGGER on the operative termination clause (c2, evidence c1+c2); the model anchors on the definition (c1) and dedupe drops c2 (A-1025, A-2013 devfast; A-3013, A-3014, A-1026 devwide). Dedupe itself is accurate (keeps the gold holder in 34/37 drops).")
w("- Status strictness: router skips and probe-IC return insufficient_context where gold says absent (B-0325, B-t08F-043 and 7 devwide STATUS cases); reject-to-absent recovers some of these.")
w("- **Ceiling estimate**: if all %d confident-stable cases were unrecoverable, strict accuracy tops out at %.1f%%; if only the %d hand-judged convention cases are, %.1f%%. Neither blocks 88%%: no clear gold error was found, and the convention-class cases are 2.4%% to 4.9%% of 450. The gap to 88%% is model-side.\n" % (len(CONFIDENT), ceiling["conservative_pct"], n_conv, ceiling["high_bound_pct"]))
w("## 7. computed_facts / cross-clause tags on FN keys\n")
fdw = [t for t in FNTAGS if t["split"] == "devwide"]
w("- devwide FN keys: %d; on a drafting rule with a candidate pair: %d; screened (candidate pair resolved for the rule): %d; rule has an arithmetic topic: %d; case had computed_facts: %d." % (
    len(fdw), sum(1 for t in fdw if t["basis"] == "drafting" and t["has_candidate_pair"]), sum(1 for t in fdw if t["screened"]), sum(1 for t in fdw if t["arithmetic_rule"]), sum(1 for t in fdw if t["computed_facts_in_case"])))
w("- Misses are not caused by missing candidates: nearly all drafting FNs had a candidate pair, so the candidate generator finds the pair but the defect question answers 'consistent'. Three UCC legal FNs (A-4007, B-0602, B-t08F-013) never reach the model (router family-gate regex).\n")
w("## 8. Top fix candidates\n")
by = {c["name"]: c for c in cfs}
def g(n, sp):
    c = by[n]; return "%+.1f" % (c[sp]["strict_pct"] - by["recorded (replay at defaults)"][sp]["strict_pct"])
TOP = [
 ("1", "a", "consolidate off (let both siblings stand)", "consolidate off", "Low; both splits positive; drops a 10-case FN cluster on devwide"),
 ("2", "a", "reject (location-ungrounded / reason-reject) outputs absent not IC", "reject (loc_ungrounded/reason) -> absent not IC", "Low; fixes gold-absent STATUS cases; confirm IC gold labels are rare after it"),
 ("3", "a", "unscreened drafting reason cut .95 (from .90)", "unscreened drafting reason cut .95", "Low-medium; trims RESTRICTION_* FPs sitting 0.002-0.05 over the cut; costs nothing on devfast"),
 ("4", "a", "router family-gate skip returns absent not IC", "router family-gate skip -> absent not IC", "Low; 2 STATUS cases"),
 ("5", "a", "probe defect_absent_cut .5", "probe defect_absent_cut .5", "Low; tiny"),
 ("6", "a", "stack of 1-5", "STACK: consolidate off + reject->absent + unscreened .95 + probe .5 + router->absent", "Medium (selected on same data; expect +2 to +4 pp on dev-wide)"),
 ("7", "b", "drafting-conflict defect question: make the model compare the exception clause against the governing clause explicitly (noul .1-.5 on 17 devwide + 12 devfast FNs)", None, "Medium; INV-9: must be schema-driven (basis/family fields), not per-rule"),
 ("8", "b", "promote gate_probe_ic (p_assess .47-.49, probe noul .87-.99): ask location/reason when probe noul is high", None, "Medium; 5 devwide FNs; needs live location+reason answers"),
 ("9", "b", "router family-gate vocabulary for UCC legal rules (3 devwide FNs); location question for loc_ungrounded (7 devwide)", None, "Low-medium; needs live calls for newly routed pairs"),
 ("10", "b/c", "rule-confusion within one clause (COC_TRIGGER vs DISCRETION/REORG, RESTRICTION_* over-flag; 22 devwide FP) via a comparative question across sibling rules sharing a clause", None, "Medium-high; part of this is gold convention (class c)"),
]
w("| # | class | candidate | devfast pp | devwide pp | risk |\n|---|---|---|---|---|---|")
for n, cl, txt, key, risk in TOP:
    if key: w("| %s | %s | %s | %s | %s | %s |" % (n, cl, txt, g(key, "devfast"), g(key, "devwide"), risk))
    else: w("| %s | %s | %s | n/a (live) | oracle cap in ladder | %s |" % (n, cl, txt, risk))
w("\nAlso: COC_TRIGGER anchor convention (dedupe keeps the definition clause; 5 cases) is a gold/annotation decision; the dedupe policy variants tested all lost accuracy, so do not change dedupe code without a gold decision.\n")
w("## Appendix: every non-exact case, devwide (pass 1)\n")
def fmt(o):
    if o["kind"] == "FN":
        return "FN %s/%s %s%s" % (o["rule"], o["clause"], o["stage"], (" %s=%.2f cut=%s" % (o["prob_name"], o["prob"], o["cut"])) if o.get("prob") is not None else "")
    if o["kind"] == "FP": return "FP %s/%s %s%s" % (o["rule"], o["clause"], o["mech"], (" weak=%s %+.2f" % (o["weakest_stage"], o["weakest_margin"])) if o.get("weakest_stage") else "")
    if o["kind"] == "WRONG_EVIDENCE": return "EVID %s pred%s gold%s" % (o["rule"], o["pred_clauses"], o["gold_clauses"])
    if o["kind"] == "STATUS": return "STATUS %s gold %s pred %s @%s" % (o["rule"], o["gold_status"], o["pred_status"], o["stage"])
    return o["kind"]
for nm in ("devwide_1", "devfast_1"):
    w("\n### %s\n\n| case | kind | issues |\n|---|---|---|" % nm)
    for r in attrib[nm]:
        w("| %s | %s | %s |" % (r["case"], r["kind"], "; ".join(fmt(o) for o in r["issues"])))
(HERE / "diagnosis.md").write_text("\n".join(L) + "\n")
print("wrote diagnosis.md", len(L))
