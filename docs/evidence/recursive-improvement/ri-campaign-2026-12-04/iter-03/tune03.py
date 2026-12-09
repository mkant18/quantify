"""Iteration 03 offline tuning: replay the real DefectDetector on stored model answers under different settings.
No model calls. Raising a cut-off only asks a subset of the stored questions, so replays are exact, except the
rule-selection question: when its candidate list changes, the stored pick is reused if it is still offered
(probabilities renormalised over the new list), otherwise the replay keeps all (several_distinct).

Usage (repo root): PYTHONPATH=. python tune03.py <splits.json> <split>=<predictions.jsonl> [...]
"""
import copy, itertools, json, sys
from pathlib import Path
import pipeline.defects as D
from pipeline.defects import DefectDetector, DefectInput
from pipeline.eval import gate
from pipeline.eval.common import ROOT, digest, read_json, read_jsonl
from pipeline.eval.score import score

reg, auth = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
RULES = {"rule_version": reg["version"], "rule_hash": digest({"rules": reg, "authorities": auth})}
FIELDS = ("text", "client_side", "brief", "jurisdiction", "facts")


class Replay:
    name, served_by = "replay", "replay"

    def __init__(self, answers):
        self.answers = answers

    def ask(self, state, questions):
        out = {}
        for k, q in questions.items():
            if not k.startswith("select_"):
                # the same key (q12) is reused across stages, so route by question shape
                crit = q.get("criteria") or []
                stage = ("defects" if q.get("type") == "noul" else
                         "applicability" if "assessable" in crit else "evidence_and_reason")
                out[k] = self.answers[stage][k]  # KeyError means the replay asked something never asked live
                continue
            a = self.answers.get("rule_selection", {}).get(k)
            crit = q["criteria"]
            if a and a["choice"] in crit:
                probs = {c: a["probabilities"].get(c, 0.0) for c in crit}
                tot = sum(probs.values()) or 1.0
                out[k] = {"choice": a["choice"], "probabilities": {c: v / tot for c, v in probs.items()}}
            else:
                out[k] = {"choice": D.SEVERAL, "probabilities": {c: float(c == D.SEVERAL) for c in crit}}
        return out


def load(split_ids, preds):
    cases, gold = gate.select(ROOT, split_ids)
    by = {p["id"]: p for p in read_jsonl(Path(preds))}
    stored = {}
    for c in cases:
        stored[c["id"]] = {r["stage"]: r.get("answers", {}) for r in by[c["id"]]["raw"]}
    return cases, gold, stored


def run(cases, gold, stored, settings):
    D.CUTS = {**{k: .5 for k in ("gate", "not_applicable", "defect", "reason", "location", "support", "select")}, **settings.get("cuts", {})}
    D.DEDUPE = settings.get("dedupe", False)
    D.PRUNE_MARGIN = settings.get("prune_margin", .1)
    preds = []
    for c in cases:
        det = DefectDetector(Replay(stored[c["id"]]))
        preds.append({"id": c["id"], **det.analyze(DefectInput(**{k: c[k] for k in FIELDS}))})
    return score(cases, gold, preds, **RULES)["summary"], preds


GRID = {"gate": [.5, .6, .7], "defect": [.5, .6, .7, .8], "reason": [.5, .6, .7], "location": [.5, .6, .7],
        "prune_margin": [.05, .1, .2, 9], "dedupe": [False, True]}


def main():
    splits = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["ids"]
    data = {}
    for arg in sys.argv[2:]:
        split, path = arg.split("=", 1)
        data[split] = load(splits[split], path)
    base = {s: run(*d, {})[0] for s, d in data.items()}
    for s, b in base.items():
        print(f"base {s}: exact {b['exact_cases']} tp {b['tp']} fp {b['fp']} clean_fa {b['clean_false_alarms']} overreach {b['context_overreach']} grounded {b['grounded_recall']:.3f}")
    rows = []
    for g, d, r, l, m, dd in itertools.product(*GRID.values()):
        st = {"cuts": {"gate": g, "defect": d, "reason": r, "location": l}, "prune_margin": m, "dedupe": dd}
        res = {s: run(*dat, st)[0] for s, dat in data.items()}
        rows.append((st, res))
    key = lambda row: sum(v["exact_cases"] for v in row[1].values())
    rows.sort(key=key, reverse=True)
    out = []
    for st, res in rows[:25]:
        line = {"settings": st, **{s: {k: v[k] for k in ("exact_cases", "tp", "fp", "fn", "clean_false_alarms", "context_overreach", "grounded_recall")} for s, v in res.items()}}
        out.append(line); print(json.dumps(line))
    Path("tune03-top.json").write_text(json.dumps({"base": base, "top": out}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
