"""Per-case, per-pass error attribution for defects-2.7 (cand arm). Offline; uses the replay engine's key decisions."""
from __future__ import annotations
from replay27 import *

ROUTER_KINDS = [("Governing law", "router_governing_law"), ("Jurisdiction outside", "router_jurisdiction"), ("No deal brief", "router_no_brief"),
                ("No basis for this rule", "router_family_gate"), ("A document or record", "router_missing_record"),
                ("Clause outside rule", "router_graph_scope")]


def router_stage(reason):
    for pre, tag in ROUTER_KINDS:
        if reason.startswith(pre):
            return tag
    return "router_other"


def clause_ids_of(i, spans):
    out = set()
    for s in spans:
        for p in PARTS[i]:
            if p["start"] <= s["start"] < s["end"] <= p["end"]:
                out.add(p["id"])
    return sorted(out)


def snippet(i, cid, n=300):
    t = next(p for p in PARTS[i] if p["id"] == cid)
    txt = cases[i]["text"][t["start"]:t["end"]].replace("\n", " ")
    return txt[:n] + ("..." if len(txt) > n else "")


def margins_fp(tr, rule):
    """Distance above each stage's cut for a finding that passed every stage; the smallest is the weakest link."""
    m = {}
    if tr.get("p_assess") is not None:
        m["gate"] = tr["p_assess"] - .5
    if tr.get("noul") is not None:
        m["defect"] = tr["noul"] - .5
    if tr.get("loc_ptop") is not None and not tr.get("pair_grounded"):
        m["location"] = min(tr["loc_ptop"] - D.location_cut(len(PARTS_N[0])) if False else 1.0, 1.0)
    if tr.get("p_reason") is not None:
        m["reason"] = tr["p_reason"] - tr["reason_cut"]
    return m


PARTS_N = [None]


def analyse_pass(pred, i, split):
    """Returns (exact, issues). issue: dict(kind, key, stage, ...)."""
    exact, det = score_case(pred, i)
    new, info = replay(pred, i)
    dec = info["dec"]
    pm = {(f["rule_id"], f["clause_id"]): f for f in pred["findings"]}
    truth = TRUTH[i]
    found = {k for k, f in pm.items() if f["status"] == "present"}
    labels = GLAB[i]
    issues = []
    labels_n = len({p["id"] for p in PARTS[i]}) + 2
    loc_cut = D.location_cut(labels_n)

    def stage_of(k):
        if k in dec:
            return dec[k]["stage"], dec[k]["tr"]
        return router_stage(pm[k]["reason"]), {}

    for k in sorted(truth - found):
        stg, tr = stage_of(k)
        issues.append(dict(kind="FN", key=k, stage=stg, status=pm[k]["status"], tr=tr, basis=RULES[k[0]]["basis"],
                           screened=D.screen_supports(CANDS[i], RULES[k[0]])))
    for k in sorted(found - truth):
        stg, tr = stage_of(k)
        issues.append(dict(kind="FP", key=k, stage="present", tr=tr, basis=RULES[k[0]]["basis"], gold_status=(labels[k]["status"] if k in labels else None),
                           strength=dec[k]["strength"] if k in dec else None, loc_cut=loc_cut))
    for k in det["wrong_evidence"]:
        k = tuple(k)
        g_clauses = sorted({c for e in labels[k]["evidence"] for c in clause_ids_of(i, [e])})
        issues.append(dict(kind="WRONG_EVIDENCE", key=k, stage="evidence", pred_clauses=clause_ids_of(i, pm[k]["evidence"]), gold_clauses=g_clauses,
                           tr=dec[k]["tr"] if k in dec else {}, basis=RULES[k[0]]["basis"]))
    for k, l in labels.items():
        if l["status"] == "present" or k not in pm:
            continue
        if pm[k]["status"] != l["status"] and k not in found - truth:
            stg, tr = stage_of(k)
            issues.append(dict(kind="STATUS", key=k, stage=stg, gold_status=l["status"], pred_status=pm[k]["status"], tr=tr, basis=RULES[k[0]]["basis"]))
    for k in truth & found:
        if labels[k].get("authority_ids") and set(labels[k]["authority_ids"]) != set(pm[k].get("authority_ids", [])):
            issues.append(dict(kind="AUTH", key=k, stage="authority"))
    if pred["status"] != "completed":
        issues.append(dict(kind="ERROR", key=None, stage="execution"))
    # mechanism tags that need case context
    fns = [x for x in issues if x["kind"] == "FN"]
    fps = [x for x in issues if x["kind"] == "FP"]
    for x in fns:
        r, c = x["key"]
        x["anchor_swap"] = any(y["key"][0] == r for y in fps)
        if x["stage"] == "dedupe":
            hold = [t for t in [k for k in dec] if False]
    for x in fps:
        r, c = x["key"]
        if any(y["key"][0] == r for y in fns):
            x["mech"] = "anchor_swap"
        elif any(y["key"][1] == c and y["key"][0] != r for y in fns):
            x["mech"] = "rule_swap_same_clause"
        elif any(k[1] == c and k[0] != r and k in truth for k in truth):
            x["mech"] = "sibling_rule_same_clause"
        elif any(k[0] == r and k in truth & found for k in truth):
            x["mech"] = "duplicate_same_rule_other_clause"
        elif any(k[1] == c and k[0] != r for k in truth) or any(k[0] != r and k[1] == c for k in found & truth):
            x["mech"] = "sibling_rule_same_clause"
        elif cases[i]["kind"] == "clean":
            x["mech"] = "clean_case_flag"
        elif cases[i]["kind"] == "insufficient_context":
            x["mech"] = "context_case_flag"
        elif truth:
            x["mech"] = "extra_in_faulty_case"
        else:
            x["mech"] = "faulty_case_no_gold_found"
        tr = x["tr"]
        m = {}
        if tr.get("p_assess") is not None: m["gate"] = round(tr["p_assess"] - .5, 3)
        if tr.get("noul") is not None: m["defect"] = round(tr["noul"] - .5, 3)
        if tr.get("loc_ptop") is not None:
            if tr.get("pair_grounded"):
                m["location(pair)"] = round((tr.get("pair_mass") or 0) - D.PAIR_LOCATION_CUT, 3)
            else:
                m["location"] = round(min(tr["loc_ptop"] - loc_cut, tr["loc_ptop"] - (tr.get("p_ungrounded") or 0) - D.LOCATION_UNGROUNDED_MARGIN), 3)
        if tr.get("p_reason") is not None: m["reason"] = round(tr["p_reason"] - tr["reason_cut"], 3)
        x["margins"] = m
        if m:
            x["weakest_stage"] = min(m, key=m.get)
            x["weakest_margin"] = m[x["weakest_stage"]]
    if fns:
        for x in fns:
            if x["stage"] in ("dedupe", "prune_family", "select_rules", "consolidate"):
                x["anchor_swap"] = x.get("anchor_swap") or False
    return bool(exact), issues


def cluster_tag(x):
    if x["kind"] == "FN":
        s = x["stage"]
        if x.get("anchor_swap") and s not in ("gate_na",):
            return "FN:anchor_swap(%s)" % s
        return "FN:" + s
    if x["kind"] == "FP":
        return "FP:" + x["mech"]
    if x["kind"] == "STATUS":
        return "STATUS:gold_%s_pred_%s@%s" % (x["gold_status"], x["pred_status"], x["stage"])
    return x["kind"] + ":" + x["stage"]
