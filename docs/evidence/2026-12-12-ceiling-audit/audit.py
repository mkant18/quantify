#!/usr/bin/env python3
"""Blinded two-reviewer ceiling audit for the 2026-12-12 val error set (plan sections 2.3 and 3.8).

Measures how much of the val error is unrecoverable (gold-wrong, gold-incomplete / sibling overlap, anchor-convention
ambiguity, lawyer-ambiguous) versus a true detector gap. Two reviewers from different vendors read each case's contract, brief,
facts, rubric (rules.json entries for the gold rules and their same-family siblings), cited authorities and gold labels. Neither
sees any detector prediction or the other reviewer.

  --dry-run      (default when OPENROUTER_API_KEY is unset) builds every prompt, counts tokens, prints an exact quote. No network.
  live           needs OPENROUTER_API_KEY in the environment and --budget-usd.
  --report-only  rebuilds agreement / ceiling reports from the cache. Free.
  --self-check   offline tests (kappa, ceiling, ledger caps, resume, blinding, selection). Free.

Read-only on benchmarks/contracts, rules.json, authorities.json, score.py, gate.py. Only the tune split is ever loaded (val is a tune
subset); holdout is never opened.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))

PASSES = REPO / "docs/evidence/2026-12-12-main-vs-baseline/passes"
SPLITS = REPO / "docs/evidence/recursive-improvement/splits.json"
PLAN = REPO / "docs/plans/2026-12-12-path-to-perfect.md"
PROMPT_FILE = HERE / "reviewer_prompt.md"
URL = "https://openrouter.ai/api/v1/chat/completions"
MODELS_URL = "https://openrouter.ai/api/v1/models"
KEY_ENV = "OPENROUTER_API_KEY"
BT = chr(96)

CLASSES = ["gold_correct", "gold_wrong", "gold_incomplete_or_sibling_overlap", "anchor_convention_ambiguity", "lawyer_ambiguous"]
VERDICTS = {"correct", "wrong", "incomplete", "anchor_convention", "ambiguous"}

# Plan section 2.3 hand audit (25 cases). Plan class -> reviewer class: "true detector gap" means the gold was right.
_GAP = "B-0188 B10-006 A-4020 A-h09T-019 B-0226 B12-050 B09-007 A-h12T-003 A-h09T-037 B-0277 B-0203 B09-003 B-t07F-021 B12-001 B-t07F-016 B-t07F-018 A-h07T-004 A-h10T-024 A-3004".split()
HAND = {**{i: "gold_correct" for i in _GAP},
        **{i: "anchor_convention_ambiguity" for i in "A-1002 B-0315 A-1027 A-2014".split()},
        **{i: "gold_incomplete_or_sibling_overlap" for i in "B-t08F-027 A-h07T-009".split()}}
# Few-shot exemplars. The hand audit found no gold_wrong or lawyer_ambiguous case, so there is no exemplar for those classes.
EXEMPLARS = ["B-0188", "B10-006", "A-1002", "B-t08F-027"]

# USD per million tokens, read from the public https://openrouter.ai/api/v1/models on 2026-12-12 (no key needed).
MODELS = {
    "anthropic/claude-sonnet-5.5": {"in": 2.0, "out": 10.0, "max_tokens": 1500, "assumed_out": 650, "reasoning": None},
    "openai/gpt-5.6-terra-pro": {"in": 2.0, "out": 12.0, "max_tokens": 4000, "assumed_out": 2150, "reasoning": {"effort": "low"}},
}
PRICE_READ_ON = "2026-12-12"
GLOBAL_CAP_USD = 15.0
RESERVE_CPT = 3.0  # reservation assumes 3 chars per token so the cap can never be undercut by a token-count error


# ---------------------------------------------------------------- selection

def val_ids() -> list[str]:
    return json.loads(SPLITS.read_text())["ids"]["val"]


def load_val():
    from pipeline.eval.common import ROOT, load_rows
    ids = val_ids()
    keep = set(ids)
    cases = {c["id"]: c for c in load_rows(ROOT, "inputs", split="tune") if c["id"] in keep}
    gold = {g["id"]: g for g in load_rows(ROOT, "gold", split="tune") if g["id"] in keep}
    assert len(cases) == len(gold) == len(ids) == 300, (len(cases), len(gold), len(ids))
    assert all(c["split"] == "tune" for c in cases.values())
    return ids, cases, gold


def exact_counts(ids, cases, gold) -> dict:
    """Exact-right passes (0..5) per val case, scored with the repo scorer exactly as taxonomy.py / analyze.py do."""
    from pipeline.eval.common import ROOT, digest, read_json, read_jsonl
    from pipeline.eval.score import score
    reg, auth = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
    rv, rh = reg["version"], digest({"rules": reg, "authorities": auth})
    files = sorted(PASSES.glob("*-predictions.jsonl"))
    n = dict.fromkeys(ids, 0)
    for f in files:
        preds = {r["id"]: r for r in read_jsonl(f)}
        assert set(preds) == set(ids), f"{f.name}: prediction ids differ from val"
        for i in ids:
            n[i] += score([cases[i]], [gold[i]], [preds[i]], rule_version=rv, rule_hash=rh)["summary"]["exact_cases"]
    n["__passes__"] = len(files)
    return n


def select(n: dict, hand=HAND) -> dict:
    passes = n["__passes__"]
    ids = [i for i in n if i != "__passes__"]
    always = [i for i in ids if n[i] == 0]
    mixed = [i for i in ids if 0 < n[i] < passes]
    err = set(always) | set(mixed)
    audit = [i for i in always + mixed if i not in hand]
    return {"passes": passes, "val": len(ids), "always_wrong": len(always), "mixed": len(mixed), "always_right": len(ids) - len(always) - len(mixed),
            "hand_total": len(hand), "hand_in_error_set": sum(h in err for h in hand), "hand_not_in_error_set": sorted(set(hand) - err),
            "hand_always_wrong": sum(h in set(always) for h in hand), "hand_mixed": sum(h in set(mixed) for h in hand),
            "audit_ids": audit, "audit_n": len(audit), "audit_always_wrong": sum(i in set(always) for i in audit),
            "audit_mixed": sum(i in set(mixed) for i in audit)}


def check_hand_against_plan() -> list:
    """Symmetric difference between HAND and the case ids named in section 2.3 of the plan (empty list = identical)."""
    text = PLAN.read_text()
    sec = text[text.index("### 2.3"):text.index("### 2.4")]
    found = set(re.findall(BT + r"([AB][\w]*-[\w-]+)" + BT, sec))
    return sorted(set(HAND) ^ found)


# ---------------------------------------------------------------- prompts

def _rules():
    from pipeline.eval.common import ROOT, read_json
    return read_json(ROOT / "rules.json")["rules"], {a["id"]: a for a in read_json(ROOT / "authorities.json")["authorities"]}


def render_case(case, gold, rules, auths, compact=False) -> str:
    from pipeline.eval.common import clauses
    cl = clauses(case["text"])
    labels = gold["labels"]
    cited = {l["clause_id"] for l in labels}
    out = [f"CASE {case['id']}  (family: {case['family']}; jurisdiction: {case['jurisdiction']}; client side: {case['client_side']})",
           "BRIEF: " + (case.get("brief") or "(none)"),
           "FACTS: " + json.dumps(case.get("facts"), ensure_ascii=False, sort_keys=True),
           "CONTRACT CLAUSES:"]
    for c in cl:
        if compact and c["id"] not in cited:
            continue
        out.append(f"[{c['id']}] {c['text']}")
    gold_rules = {l["rule_id"] for l in labels}
    rr = [r for r in rules if case["family"] in r["families"] or r["id"] in gold_rules]
    out.append("RUBRIC (gold rules marked *, others are same-family siblings):")
    for r in rr:
        if compact and r["id"] not in gold_rules:
            out.append(f" {r['id']} [{r['basis']}] {r['title']}. (sibling, definition omitted in this example)")
            continue
        out.append(f"{'*' if r['id'] in gold_rules else ' '}{r['id']} [{r['basis']}] {r['title']}. Question: {r['question']} Applies when: {r['applicability']} "
                   f"Needs: {r['context_requirements']} Defect: {r['reason']}")
    ids = sorted({a for l in labels for a in l.get("authority_ids", [])})
    if ids and not compact:
        out.append("AUTHORITIES CITED BY GOLD:")
        for a in ids:
            x = auths.get(a)
            if x:
                out.append(f"{a}: {x['title']} ({x.get('pinpoint', '')}). Rule: {x['rule_summary']} Applies: {x['applicability']} Exceptions: {x['exceptions']}")
    out.append("GOLD LABELS:")
    for k, l in enumerate(labels):
        quotes = [case["text"][e["start"]:e["end"]] for e in l.get("evidence", [])]
        out.append(f"#{k} rule={l['rule_id']} clause={l['clause_id']} status={l['status']} authorities={l.get('authority_ids', [])}\n"
                   f"   evidence: {json.dumps(quotes, ensure_ascii=False)}\n   gold reason: {l.get('reason', '')}\n   gold repair: {l.get('repair', '')}")
    return "\n".join(out)


def system_prompt(cases, gold, rules, auths, shots=EXEMPLARS) -> str:
    ex = [f"--- EXAMPLE (hand-audited verdict: {HAND[i]}) ---\n{render_case(cases[i], gold[i], rules, auths, compact=True)}\nVERDICT: {HAND[i]}" for i in shots]
    return PROMPT_FILE.read_text().replace("{{EXEMPLARS}}", "\n\n".join(ex) if ex else "(none)")


def user_prompt(case, gold, rules, auths) -> str:
    return render_case(case, gold, rules, auths) + "\n\nAudit this case now. Return the JSON object only."


def messages(sysp, userp):
    return [{"role": "system", "content": sysp}, {"role": "user", "content": userp}]


def prompt_hash(model, msgs) -> str:
    return hashlib.sha256(json.dumps([model, msgs], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


_TOK = None


def token_counter():
    """(function, description): tiktoken o200k if installed and its vocabulary loads offline, else chars/4."""
    global _TOK
    if _TOK is None:
        try:
            import tiktoken
            enc = tiktoken.get_encoding("o200k_base")
            _TOK = (lambda s: len(enc.encode(s)), "tiktoken o200k_base (exact for GPT, approximate for Claude)")
        except Exception:
            _TOK = (lambda s: -(-len(s) // 4), "chars/4 fallback (tiktoken unavailable offline)")
    return _TOK


# ---------------------------------------------------------------- statistics

def cohen_kappa(a: list, b: list):
    n = len(a)
    if n == 0 or n != len(b):
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    if pe == 1:
        return 1.0 if po == 1 else 0.0
    return (po - pe) / (1 - pe)


def ceiling(classes: dict, n_exact: dict, total=300, anchor_strict_recovery=0.5, mixed_recoverable=True):
    """classes: case -> class for every audited case (hand-audited included). Cases not listed are always-right (recoverable).
    Unrecoverable under strict single-anchor scoring: gold_wrong, gold_incomplete_or_sibling_overlap, lawyer_ambiguous count 1;
    anchor_convention_ambiguity counts (1 - anchor_strict_recovery); under bilateral anchor scoring anchor cases count 0.
    A case the detector scored exact in >=1 pass is demonstrably achievable and counts 0 when mixed_recoverable."""
    hard = {"gold_wrong", "gold_incomplete_or_sibling_overlap", "lawyer_ambiguous"}
    h = a = demo = 0
    for c, k in classes.items():
        if mixed_recoverable and n_exact.get(c, 0) >= 1:
            demo += k != "gold_correct"
            continue
        h += k in hard
        a += k == "anchor_convention_ambiguity"
    return {"hard_unrecoverable": h, "anchor_cases": a, "mixed_demonstrably_achievable_not_counted": demo, "total": total,
            "strict": 1 - (h + a * (1 - anchor_strict_recovery)) / total, "strict_if_no_anchor_recovered": 1 - (h + a) / total,
            "bilateral": 1 - h / total}


def consensus(ra: dict, rb: dict, adjud: dict, hand: dict):
    """Per case final / low / high class. An unadjudicated disagreement resolves to the worse class for low and the better for high."""
    rank = {"gold_correct": 0, "anchor_convention_ambiguity": 1, "lawyer_ambiguous": 2, "gold_incomplete_or_sibling_overlap": 3, "gold_wrong": 4}
    final, low, high, open_ = {}, {}, {}, []
    for c in set(ra) & set(rb):
        x, y = ra[c], rb[c]
        if x == y:
            final[c] = low[c] = high[c] = x
        elif c in adjud:
            final[c] = low[c] = high[c] = adjud[c]
        else:
            lo, hi = sorted((x, y), key=rank.get)
            low[c], high[c] = hi, lo
            open_.append(c)
    for c, k in hand.items():
        final[c] = low[c] = high[c] = k
    return final, low, high, sorted(open_)


# ---------------------------------------------------------------- ledger

class BudgetExceeded(RuntimeError):
    pass


class Ledger:
    """SQLite pre-dispatch reservations, same discipline as pipeline/eval/budget.py BudgetTransport: reserve before the request, settle
    after, any pending/unknown row halts automatic dispatch. Spend = reported usage.cost for completed calls, the reservation for
    anything uncertain. Cap = --budget-usd for this ledger, and ledger + --prior-spend-usd must stay under the $15.00 programme cap."""

    def __init__(self, path: Path, budget_usd: float, prior_usd: float = 0.0, global_cap=GLOBAL_CAP_USD, accept_unknown=False):
        if not 0 < budget_usd <= global_cap:
            raise ValueError(f"--budget-usd must be in (0, {global_cap}]")
        self.path, self.budget, self.prior, self.global_cap, self.accept_unknown = path, budget_usd, prior_usd, global_cap, accept_unknown
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._c() as c:
            c.execute("CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY, model TEXT, case_id TEXT, prompt_hash TEXT, reserved_usd REAL, "
                      "status TEXT, cost_usd REAL, input_tokens INTEGER, output_tokens INTEGER, basis TEXT, at REAL)")

    def _c(self):
        return sqlite3.connect(self.path, timeout=30, isolation_level=None)

    @staticmethod
    def exposure(c):
        return c.execute("SELECT coalesce(sum(CASE WHEN status='completed' THEN cost_usd WHEN status='rejected' THEN 0 ELSE reserved_usd END),0) FROM calls").fetchone()[0]

    def reserve(self, model, case_id, phash, usd) -> int:
        c = self._c()
        try:
            c.execute("BEGIN IMMEDIATE")
            bad = c.execute("SELECT count(*) FROM calls WHERE status NOT IN ('completed','rejected')").fetchone()[0]
            if bad and not self.accept_unknown:
                raise BudgetExceeded("ledger holds a pending/unknown call; dispatch halted (inspect, then rerun with --accept-unknown to count it at its reservation)")
            spent = self.exposure(c)
            if spent + usd > self.budget + 1e-12:
                raise BudgetExceeded(f"would exceed --budget-usd: spent/reserved {spent:.4f} + this call's worst case {usd:.4f} > {self.budget:.4f}")
            if self.prior + spent + usd > self.global_cap + 1e-12:
                raise BudgetExceeded(f"would exceed the $" + f"{self.global_cap:.2f} programme cap with prior spend {self.prior:.4f}")
            rid = c.execute("INSERT INTO calls(model,case_id,prompt_hash,reserved_usd,status,at) VALUES(?,?,?,?,'pending',?)",
                            (model, case_id, phash, usd, time.time())).lastrowid
            c.execute("COMMIT")
            return rid
        except BaseException:
            if c.in_transaction:
                c.execute("ROLLBACK")
            raise
        finally:
            c.close()

    def settle(self, rid, status, cost=None, tin=None, tout=None, basis=None):
        c = self._c()
        try:
            c.execute("UPDATE calls SET status=?, cost_usd=?, input_tokens=?, output_tokens=?, basis=? WHERE id=?", (status, cost, tin, tout, basis, rid))
        finally:
            c.close()

    def summary(self):
        c = self._c()
        try:
            rows = c.execute("SELECT model,status,count(*),coalesce(sum(cost_usd),0),coalesce(sum(input_tokens),0),coalesce(sum(output_tokens),0) FROM calls GROUP BY model,status").fetchall()
            return {"exposure_usd": self.exposure(c), "prior_usd": self.prior, "budget_usd": self.budget,
                    "rows": [dict(zip(("model", "status", "calls", "cost_usd", "input_tokens", "output_tokens"), r)) for r in rows]}
        finally:
            c.close()


# ---------------------------------------------------------------- reviewer calls

def parse_review(text: str, n_labels: int):
    """Strict validation. Returns (dict, None) or (None, reason)."""
    t = re.sub(r"^" + BT * 3 + r"(?:json)?\s*|\s*" + BT * 3 + r"$", "", text.strip())
    try:
        d = json.loads(t)
    except ValueError:
        m = re.search(r"\{.*\}", t, re.S)
        try:
            d = json.loads(m.group(0)) if m else None
        except ValueError:
            d = None
    if not isinstance(d, dict):
        return None, "not a JSON object"
    if d.get("class") not in CLASSES:
        return None, f"bad class {d.get('class')!r}"
    conf = d.get("confidence")
    if not isinstance(conf, (int, float)) or isinstance(conf, bool) or not 0 <= conf <= 1:
        return None, "bad confidence"
    notes = d.get("gold_label_notes")
    if not isinstance(notes, list) or len(notes) != n_labels:
        return None, f"gold_label_notes must have {n_labels} entries"
    for k, x in enumerate(notes):
        if not isinstance(x, dict) or x.get("verdict") not in VERDICTS or not isinstance(x.get("note"), str) or x.get("index") != k:
            return None, f"bad gold_label_notes[{k}]"
    if not isinstance(d.get("missing_defects", []), list) or not isinstance(d.get("rationale", ""), str):
        return None, "bad missing_defects/rationale"
    d.setdefault("missing_defects", [])
    d.setdefault("rationale", "")
    return d, None


def openrouter_post(model, msgs, key, timeout=240):
    import httpx
    spec = MODELS[model]
    body = {"model": model, "messages": msgs, "temperature": 0, "max_tokens": spec["max_tokens"],
            "response_format": {"type": "json_object"}, "usage": {"include": True}, "provider": {"require_parameters": True}}
    if spec["reasoning"]:
        body["reasoning"] = spec["reasoning"]
    r = httpx.post(URL, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=timeout)
    return r.status_code, (r.json() if "json" in r.headers.get("content-type", "") else {})


class Reviewer:
    def __init__(self, model, ledger: Ledger, cache_dir: Path, post):
        self.model, self.ledger, self.post = model, ledger, post
        self.dir = cache_dir / model.replace("/", "__")
        self.dir.mkdir(parents=True, exist_ok=True)

    def path(self, case_id, phash):
        return self.dir / f"{case_id}.{phash[:12]}.json"

    def review(self, case_id, msgs, n_labels, in_chars):
        phash = prompt_hash(self.model, msgs)
        p = self.path(case_id, phash)
        if p.exists():
            return json.loads(p.read_text()), "cache"
        spec = MODELS[self.model]
        usd = in_chars / RESERVE_CPT * spec["in"] / 1e6 + spec["max_tokens"] * spec["out"] / 1e6
        rid = self.ledger.reserve(self.model, case_id, phash, usd)
        try:
            status, body = self.post(self.model, msgs)
        except Exception as e:  # timeout etc.: the request may have been billed, so the reservation stands as 'unknown'
            self.ledger.settle(rid, "unknown")
            raise RuntimeError(f"{self.model} {case_id}: transport failure {type(e).__name__}; ledger row left unknown") from None
        if status >= 400:
            self.ledger.settle(rid, "rejected")
            raise RuntimeError(f"{self.model} {case_id}: HTTP {status}")
        u = body.get("usage") or {}
        tin, tout = u.get("prompt_tokens"), u.get("completion_tokens")
        if isinstance(u.get("cost"), (int, float)):
            cost, basis = float(u["cost"]), "reported"
        elif isinstance(tin, int) and isinstance(tout, int):
            cost, basis = tin * spec["in"] / 1e6 + tout * spec["out"] / 1e6, "list_price"
        else:
            cost, basis = usd, "reservation"
        self.ledger.settle(rid, "completed", cost, tin, tout, basis)
        served = body.get("model", "")
        if not served.startswith(self.model):
            raise RuntimeError(f"{self.model} {case_id}: provider served {served!r}; stop")
        if cost > usd * 1.0001:
            raise BudgetExceeded(f"actual cost {cost:.4f} exceeded reservation {usd:.4f}; stop")
        choice = (body.get("choices") or [{}])[0]
        parsed, why = parse_review((choice.get("message") or {}).get("content") or "", n_labels)
        rec = {"case_id": case_id, "model": self.model, "prompt_hash": phash, "cost_usd": cost, "input_tokens": tin, "output_tokens": tout,
               "finish_reason": choice.get("finish_reason")}
        if parsed is None:
            rec.update(invalid=why)
            return rec, "invalid"  # spend counted, nothing cached: a later run re-asks
        rec.update(parsed)
        p.write_text(json.dumps(rec, ensure_ascii=False))
        return rec, "live"


# ---------------------------------------------------------------- reports

def load_results(cache_dir, model, wanted: dict):
    d = cache_dir / model.replace("/", "__")
    return {c: json.loads(p.read_text()) for c, h in wanted.items() if (p := d / f"{c}.{h[:12]}.json").exists()}


def confusion(a: dict, b: dict):
    m = {x: {y: 0 for y in CLASSES} for x in CLASSES}
    for c in set(a) & set(b):
        m[a[c]][b[c]] += 1
    return m


def build_reports(audit_ids, calib_ids, res: dict, n_exact, adjud, out: Path, anchor_rec=0.5, shots=EXEMPLARS):
    """res: model -> case -> record. Writes report.json, agreement.md and per-reviewer JSONL; returns the report dict."""
    ms = list(res)
    rep = {"models": ms}
    cls = {m: {c: r["class"] for c, r in res[m].items()} for m in ms}
    if len(ms) == 2:
        a, b = cls[ms[0]], cls[ms[1]]
        ca = [c for c in audit_ids if c in a and c in b]
        dis = [c for c in ca if a[c] != b[c]]
        rep["agreement"] = {"cases_both_reviewed": len(ca), "of": len(audit_ids), "exact_agreement": (len(ca) - len(dis)) / len(ca) if ca else None,
                            "kappa_5class": cohen_kappa([a[c] for c in ca], [b[c] for c in ca]),
                            "kappa_gold_correct_vs_not": cohen_kappa([a[c] == "gold_correct" for c in ca], [b[c] == "gold_correct" for c in ca]),
                            "disagreements": len(dis), "confusion_rows_reviewer1_cols_reviewer2": confusion({c: a[c] for c in ca}, {c: b[c] for c in ca}),
                            "class_counts": {m: dict(Counter(cls[m][c] for c in ca)) for m in ms}}
        rep["disagreement_list"] = [{"case_id": c, **{m: {"class": cls[m][c], "confidence": res[m][c]["confidence"], "rationale": res[m][c]["rationale"],
                                                          "missing_defects": res[m][c]["missing_defects"]} for m in ms}} for c in dis]
        final, low, high, open_ = consensus({c: a[c] for c in ca}, {c: b[c] for c in ca}, adjud, dict(HAND))
        rep["ceiling"] = {"note": "val total 300; 149 always-right cases are recoverable by construction; the 25 hand-audited cases enter with plan classes",
                          "unreviewed_audit_cases": sorted(set(audit_ids) - set(ca)), "open_disagreements_unadjudicated": open_,
                          "adjudicated_cases": sorted(c for c in adjud if c in dis),
                          "point_agreed_plus_adjudicated_open_taken_as_better": ceiling(high, n_exact, anchor_strict_recovery=anchor_rec),
                          "pessimistic_open_disagreements_take_worse": ceiling(low, n_exact, anchor_strict_recovery=anchor_rec),
                          "agreed_only_open_disagreements_dropped": ceiling({c: k for c, k in final.items() if c not in open_}, n_exact, anchor_strict_recovery=anchor_rec),
                          "anchor_strict_recovery_assumed": anchor_rec, "final_class_counts_agreed_or_adjudicated": dict(Counter(final.values()))}
    if calib_ids:
        rep["calibration_vs_hand_audit"] = {}
        for m in ms:
            cs = [c for c in calib_ids if c in cls[m] and c not in shots]
            gc = [c for c in cs if HAND[c] == "gold_correct"]
            rep["calibration_vs_hand_audit"][m] = {
                "n_scored_excluding_exemplars": len(cs), "accuracy": sum(cls[m][c] == HAND[c] for c in cs) / len(cs) if cs else None,
                "kappa_vs_hand": cohen_kappa([cls[m][c] for c in cs], [HAND[c] for c in cs]),
                "gold_correct_recall": sum(cls[m][c] == "gold_correct" for c in gc) / len(gc) if gc else None,
                "hand_non_gold_correct": {c: {"hand": HAND[c], "reviewer": cls[m][c]} for c in cs if HAND[c] != "gold_correct"},
                "false_alarms_on_hand_gold_correct": {c: cls[m][c] for c in gc if cls[m][c] != "gold_correct"}}
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False))
    for m in ms:
        with open(out / f"reviewer-{m.replace('/', '__')}.jsonl", "w") as f:
            for c in [*audit_ids, *calib_ids]:
                if c in res[m]:
                    f.write(json.dumps(res[m][c], ensure_ascii=False) + "\n")
    if "agreement" in rep:
        g = rep["agreement"]
        lines = [f"# Ceiling audit agreement ({', '.join(ms)})", "",
                 f"kappa (5 class) = {g['kappa_5class']}, kappa (gold_correct vs not) = {g['kappa_gold_correct_vs_not']}, agreement = {g['exact_agreement']}, "
                 f"{g['disagreements']} disagreements for human adjudication.", "",
                 "Adjudicate by writing {case_id: class} JSON and rerunning with --report-only --adjudications FILE.", "", "## Disagreements"]
        for d in rep["disagreement_list"]:
            lines.append(f"- {d['case_id']}: " + " | ".join(f"{m} -> {d[m]['class']} ({d[m]['confidence']}): {d[m]['rationale']}" for m in ms))
        (out / "agreement.md").write_text("\n".join(lines) + "\n")
    return rep


# ---------------------------------------------------------------- quote

def build_all(shots=EXEMPLARS):
    ids, cases, gold = load_val()
    rules, auths = _rules()
    sysp = system_prompt(cases, gold, rules, auths, shots)
    users = {i: user_prompt(cases[i], gold[i], rules, auths) for i in ids}
    return ids, cases, gold, rules, auths, sysp, users


def quote(sysp, users, audit_ids, calib_ids, models, count):
    rows = {}
    for m in models:
        spec = MODELS[m]
        for label, group in (("audit_126", audit_ids), ("calibration_25", calib_ids)):
            chars = [len(sysp) + len(users[i]) for i in group]
            tin = sum(count(sysp) + count(users[i]) for i in group)
            tout = len(group) * spec["assumed_out"]
            rows[(m, label)] = {"calls": len(group), "input_tokens": tin, "output_tokens": tout, "usd": tin * spec["in"] / 1e6 + tout * spec["out"] / 1e6,
                                "usd_if_3_chars_per_token": sum(-(-c // 3) for c in chars) * spec["in"] / 1e6 + tout * spec["out"] / 1e6,
                                "usd_worst_case": sum(c / RESERVE_CPT * spec["in"] / 1e6 + spec["max_tokens"] * spec["out"] / 1e6 for c in chars)}
    return rows


def print_quote(rows, models, cdesc):
    L = [f"Tokenizer: {cdesc}", f"Prices: USD per 1M tokens (in/out) from {MODELS_URL} read {PRICE_READ_ON}: " + "; ".join(f"{m} {MODELS[m]['in']:g}/{MODELS[m]['out']:g}" for m in models),
         "Output assumption per call: " + "; ".join(f"{m} {MODELS[m]['assumed_out']} tok" + (" (650 JSON + 1500 low-effort reasoning, billed as output)" if MODELS[m]["reasoning"] else "") for m in models),
         "USD@3c/t = same quote if the text tokenizes at 3 chars/token; USD worst = every call hitting max_tokens (what --budget-usd is checked against).", "",
         f"{'set':<16}{'model':<30}{'calls':>6}{'in tok':>10}{'out tok':>10}{'USD':>9}{'USD@3c/t':>10}{'USD worst':>10}"]
    keys = ("calls", "input_tokens", "output_tokens", "usd", "usd_if_3_chars_per_token", "usd_worst_case")
    for label in ("audit_126", "calibration_25"):
        for m in models:
            r = rows[(m, label)]
            L.append(f"{label:<16}{m:<30}{r['calls']:>6}{r['input_tokens']:>10}{r['output_tokens']:>10}{r['usd']:>9.4f}{r['usd_if_3_chars_per_token']:>10.4f}{r['usd_worst_case']:>10.4f}")
        t = {k: sum(rows[(m, label)][k] for m in models) for k in keys}
        L.append(f"{label:<16}{'TOTAL':<30}{t['calls']:>6}{t['input_tokens']:>10}{t['output_tokens']:>10}{t['usd']:>9.4f}{t['usd_if_3_chars_per_token']:>10.4f}{t['usd_worst_case']:>10.4f}")
    both = {k: sum(rows[(m, l)][k] for m in models for l in ("audit_126", "calibration_25")) for k in keys}
    L += ["", f"126 + 25 calibration, both models: {both['calls']} calls, {both['input_tokens']} in / {both['output_tokens']} out tokens, expected USD {both['usd']:.4f} "
          f"(USD {both['usd_if_3_chars_per_token']:.4f} at 3 chars/token, worst case USD {both['usd_worst_case']:.4f})"]
    return "\n".join(L)


def fetch_prices():
    """Unauthenticated GET of the public models list: {model: (in, out)} USD per 1M tokens for the configured models."""
    import httpx
    data = httpx.get(MODELS_URL, timeout=30).json()["data"]
    return {m["id"]: (float(m["pricing"]["prompt"]) * 1e6, float(m["pricing"]["completion"]) * 1e6) for m in data if m["id"] in MODELS}


# ---------------------------------------------------------------- self-check

def self_check():
    ok = []

    def t(name, cond):
        ok.append((name, bool(cond)))
        print(("PASS " if cond else "FAIL ") + name)

    t("kappa known value 0.5", abs(cohen_kappa(list("aabb"), list("abbb")) - 0.5) < 1e-12)
    t("kappa perfect = 1", cohen_kappa(list("abab"), list("abab")) == 1.0)
    t("kappa chance = 0", abs(cohen_kappa(list("aabb"), list("abab"))) < 1e-12)
    t("kappa constant agree = 1", cohen_kappa(list("aaaa"), list("aaaa")) == 1.0)
    cl = {**{f"w{i}": "gold_wrong" for i in range(10)}, **{f"i{i}": "gold_incomplete_or_sibling_overlap" for i in range(6)},
          **{f"l{i}": "lawyer_ambiguous" for i in range(4)}, **{f"a{i}": "anchor_convention_ambiguity" for i in range(20)}, **{f"g{i}": "gold_correct" for i in range(60)}}
    ce = ceiling(cl, {"w0": 2}, anchor_strict_recovery=0.5)
    t("ceiling hard=19 (mixed w0 not counted)", ce["hard_unrecoverable"] == 19)
    t("ceiling bilateral = 1-19/300", abs(ce["bilateral"] - (1 - 19 / 300)) < 1e-12)
    t("ceiling strict = 1-(19+10)/300", abs(ce["strict"] - (1 - 29 / 300)) < 1e-12)
    t("ceiling strict worst = 1-39/300", abs(ce["strict_if_no_anchor_recovered"] - (1 - 39 / 300)) < 1e-12)
    t("ceiling without mixed rule counts w0", ceiling(cl, {"w0": 2}, mixed_recoverable=False)["hard_unrecoverable"] == 20)
    f, lo, hi, op = consensus({"x": "gold_correct", "y": "gold_wrong", "z": "gold_wrong"}, {"x": "gold_correct", "y": "gold_correct", "z": "lawyer_ambiguous"}, {"z": "gold_correct"}, {})
    t("consensus agreed / adjudicated / open", f["x"] == "gold_correct" and f["z"] == "gold_correct" and op == ["y"] and lo["y"] == "gold_wrong" and hi["y"] == "gold_correct")
    good = json.dumps({"class": "gold_correct", "confidence": 0.9, "gold_label_notes": [{"index": 0, "rule_id": "R", "clause_id": "c1", "verdict": "correct", "note": "ok"}], "missing_defects": [], "rationale": "r"})
    t("parse accepts fenced json", parse_review(BT * 3 + "json\n" + good + "\n" + BT * 3, 1)[0] is not None)
    t("parse rejects wrong label count", parse_review(good, 2)[0] is None)
    t("parse rejects bad class", parse_review(good.replace("gold_correct", "maybe"), 1)[0] is None)
    ids, cases, gold, rules, auths, sysp, users = build_all()
    n = exact_counts(ids, cases, gold)
    sel = select(n)
    t("5 passes", sel["passes"] == 5)
    t("102 always-wrong + 49 mixed", (sel["always_wrong"], sel["mixed"]) == (102, 49))
    t("all 25 hand-audited ids are inside the 151", sel["hand_in_error_set"] == 25)
    t("audit set is 126 and disjoint from hand", sel["audit_n"] == 126 and not set(sel["audit_ids"]) & set(HAND))
    t("HAND equals the plan 2.3 table ids", check_hand_against_plan() == [])
    t("only tune-split val cases loaded", all(cases[i]["split"] == "tune" for i in ids))
    leak = [w for w in ("predict", "detector said", "main1", "baseline1", "exact_cases") if any(w in users[i].lower() for i in sel["audit_ids"])]
    t(f"user prompts carry no detector output {leak}", not leak)
    t("system prompt shows no audit-set case id", not any(i in sysp for i in sel["audit_ids"]))
    t("exemplars are hand-audited ids", all(e in HAND for e in EXEMPLARS))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        calls = []
        m = "anthropic/claude-sonnet-5.5"
        cur = {}

        def fake(model, msgs):
            calls.append(model)
            body = json.dumps({"class": "gold_correct", "confidence": 0.8, "missing_defects": [], "rationale": "r",
                               "gold_label_notes": [{"index": k, "rule_id": "r", "clause_id": "c1", "verdict": "correct", "note": "n"} for k in range(cur["n"])]})
            return 200, {"model": model, "usage": {"prompt_tokens": 5000, "completion_tokens": 300, "cost": 0.01}, "choices": [{"finish_reason": "stop", "message": {"content": body}}]}
        sample = sel["audit_ids"][:3]

        def run(rv, c):
            cur["n"] = len(gold[c]["labels"])
            return rv.review(c, messages(sysp, users[c]), cur["n"], len(sysp) + len(users[c]))
        led = Ledger(td / "l.sqlite", budget_usd=1.0)
        rv = Reviewer(m, led, td / "cache", fake)
        hows = [run(rv, c)[1] for c in sample]
        t("fake live: 3 calls", len(calls) == 3 and hows == ["live"] * 3)
        hows = [run(rv, c)[1] for c in sample]
        t("resume is free: cache hits, no new calls", len(calls) == 3 and hows == ["cache"] * 3)
        t("ledger spend = 3 x 0.01", abs(led.summary()["exposure_usd"] - 0.03) < 1e-9)

        def refuses(ledger, cache):
            try:
                run(Reviewer(m, ledger, cache, fake), sample[0])
            except BudgetExceeded:
                return True
            return False
        t("--budget-usd refuses dispatch before any call", refuses(Ledger(td / "t.sqlite", budget_usd=0.001), td / "c2") and len(calls) == 3)
        t("$15 programme cap with prior spend enforced", refuses(Ledger(td / "p.sqlite", budget_usd=5.0, prior_usd=14.999), td / "c3") and len(calls) == 3)
        led.settle(led.reserve(m, "zz", "h", 0.001), "unknown")
        try:
            led.reserve(m, "zz2", "h2", 0.001)
            halted = False
        except BudgetExceeded:
            halted = True
        t("an unknown ledger row halts dispatch", halted)
        res = {mm: {c: json.loads(next((td / "cache" / m.replace("/", "__")).glob(f"{c}.*.json")).read_text()) for c in sample} for mm in [m, "openai/gpt-5.6-terra-pro"]}
        rep = build_reports(sample, [], res, n, {}, td / "out")
        t("report builds, kappa defined for identical reviewers", rep["agreement"]["kappa_5class"] == 1.0 and (td / "out" / "agreement.md").exists())
    bad = [k for k, c in ok if not c]
    print(f"{len(ok) - len(bad)}/{len(ok)} checks passed")
    return 0 if not bad else 1


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="build prompts and print an exact quote; no network (default without a key)")
    ap.add_argument("--budget-usd", type=float, help="hard cap on this audit's spend (required live); refuses any call whose worst case could exceed it")
    ap.add_argument("--prior-spend-usd", type=float, default=0.0, help="USD already spent elsewhere under the $15.00 programme cap")
    ap.add_argument("--calibration", action="store_true", help="also review the 25 hand-audited cases (agreement with the hand audit)")
    ap.add_argument("--calibration-only", action="store_true", help="review only the 25 hand-audited cases")
    ap.add_argument("--models", default=",".join(MODELS), help="comma list; default both reviewers")
    ap.add_argument("--limit", type=int, help="only the first N cases of each selection (smoke test)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--shots", type=int, default=len(EXEMPLARS), help="few-shot exemplars from the hand audit (0..4); fewer shots = cheaper prompts")
    ap.add_argument("--cache-dir", type=Path, default=REPO / ".cache/ceiling-audit")
    ap.add_argument("--out-dir", type=Path, default=HERE / "results")
    ap.add_argument("--adjudications", type=Path, help="JSON {case_id: class} from human adjudication of disagreements")
    ap.add_argument("--anchor-strict-recovery", type=float, default=0.5, help="share of anchor-ambiguity cases assumed recoverable under strict scoring")
    ap.add_argument("--report-only", action="store_true", help="rebuild reports from the cache; no dispatch")
    ap.add_argument("--fetch-prices", action="store_true", help="unauthenticated GET of public prices; abort if any rose above the embedded table")
    ap.add_argument("--accept-unknown", action="store_true", help="resume after an unknown ledger row, counting it at its reservation")
    ap.add_argument("--self-check", action="store_true")
    a = ap.parse_args()
    if a.self_check:
        return self_check()
    models = a.models.split(",")
    for m in models:
        if m not in MODELS:
            ap.error(f"unknown model {m}; known: {list(MODELS)}")
    if a.fetch_prices:
        for m, (pi, po) in fetch_prices().items():
            if m in models and (pi > MODELS[m]["in"] + 1e-9 or po > MODELS[m]["out"] + 1e-9):
                sys.exit(f"price rose for {m}: now {pi}/{po}, table {MODELS[m]['in']}/{MODELS[m]['out']}; update MODELS and re-quote")
            print(f"price check {m}: {pi:g}/{po:g} (table {MODELS[m]['in']:g}/{MODELS[m]['out']:g})")
    key = os.environ.get(KEY_ENV)
    dry = a.dry_run or (not key and not a.report_only)
    shots = EXEMPLARS[:a.shots]
    ids, cases, gold, rules, auths, sysp, users = build_all(shots)
    n = exact_counts(ids, cases, gold)
    sel = select(n)
    print("selection:", json.dumps({k: v for k, v in sel.items() if k != "audit_ids"}))
    if (sel["always_wrong"], sel["mixed"], sel["audit_n"]) != (102, 49, 126):
        print("WARNING: selection differs from the plan's 102 + 49 - 25 = 126")
    count, cdesc = token_counter()
    if dry:
        rows = quote(sysp, users, sel["audit_ids"], list(HAND), models, count)
        text = print_quote(rows, models, cdesc)
        print(text)
        (HERE / "quote.txt").write_text(text + "\n")
        print("DRY RUN: no network, no spend.")
        return 0
    audit_ids = [] if a.calibration_only else sel["audit_ids"]
    calib_ids = list(HAND) if (a.calibration or a.calibration_only) else []
    if a.limit:
        audit_ids, calib_ids = audit_ids[:a.limit], calib_ids[:a.limit]
    adj = json.loads(a.adjudications.read_text()) if a.adjudications else {}
    wanted_ids = [*audit_ids, *calib_ids]
    hashes = {m: {c: prompt_hash(m, messages(sysp, users[c])) for c in wanted_ids} for m in models}
    if not a.report_only:
        if a.budget_usd is None:
            ap.error("--budget-usd is required for a live run")
        ledger = Ledger(a.cache_dir / "ledger.sqlite", a.budget_usd, a.prior_spend_usd, accept_unknown=a.accept_unknown)
        post = lambda model, msgs: openrouter_post(model, msgs, key)
        halt, errors = threading.Event(), []

        def work(job):
            m, c = job
            if halt.is_set():
                return
            try:
                rec, how = Reviewer(m, ledger, a.cache_dir, post).review(c, messages(sysp, users[c]), len(gold[c]["labels"]), len(sysp) + len(users[c]))
                if how == "invalid":
                    errors.append(f"{m} {c}: invalid output ({rec['invalid']}); spend counted; a rerun re-asks")
            except Exception as e:
                halt.set()
                errors.append(f"HALT {m} {c}: {e}")
        with ThreadPoolExecutor(max_workers=max(1, a.workers)) as ex:
            list(ex.map(work, [(m, c) for c in wanted_ids for m in models]))
        print(json.dumps(ledger.summary(), indent=2))
        for e in errors:
            print(e)
    res = {m: load_results(a.cache_dir, m, hashes[m]) for m in models}
    rep = build_reports(audit_ids, calib_ids, res, n, adj, a.out_dir, a.anchor_strict_recovery, shots)
    print(json.dumps({k: v for k, v in rep.items() if k != "disagreement_list"}, indent=2)[:6000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
