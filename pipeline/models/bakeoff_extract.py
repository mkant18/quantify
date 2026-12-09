"""Extraction bake-off. python -m pipeline.models.bakeoff_extract --backend gliner2|nuextract2|qwen3-1.7b-json|regex [--limit N]
Writes data/derived/bakeoff/extract-<backend>.json and refreshes extract-handcheck.md (NOT gold: for a human to eyeball)."""
from __future__ import annotations

import argparse
import gc
import json
import random
import time
import zipfile

from pipeline import config
from pipeline.models import extract_local as xl
from pipeline.models.extract import RegexExtractor

OUT = config.DATA_DIR / "derived" / "bakeoff"
CUAD_WINDOW, ASBCA_TAIL, SEED = 4000, 6000, 0


def cuad_contracts() -> tuple[list[dict], str]:
    data = json.loads(zipfile.ZipFile(config.raw_dir("cuad") / "data.zip").read("CUADv1.json"))["data"]
    split = config.DATA_DIR / "derived" / "cls" / "cuad_split.json"
    if split.exists():
        s = json.loads(split.read_text(encoding="utf-8"))
        titles = set(s["test"] if isinstance(s, dict) and "test" in s else s)
        return [d for d in data if d["title"] in titles], f"CUAD test split ({len(titles)} titles from cuad_split.json)"
    return random.Random(SEED).sample(data, 100), "NO cuad_split.json found: seeded (0) random 100-contract sample"


def gold_for(par: dict) -> dict:
    """Per label: list of (text, in_window). Window = answer fully inside the first CUAD_WINDOW characters."""
    g = {}
    for q in par["qas"]:
        label = q["id"].rsplit("__", 1)[1]
        if label in ("Parties", "Agreement Date", "Effective Date"):
            g.setdefault(label, []).extend((a["text"], a["answer_start"] + len(a["text"]) <= CUAD_WINDOW) for a in q["answers"])
    return g


def run_cuad(ex, contracts) -> dict:
    tp = npred = cov = ngold = 0
    dtp = dpred = dcov = dgold = 0
    window = {k: [0, 0] for k in ("Parties", "Agreement Date", "Effective Date")}
    n_valid = n = 0
    per_doc = []
    for d in contracts:
        par = d["paragraphs"][0]
        g = gold_for(par)
        for k, v in g.items():
            window[k][0] += sum(w for _, w in v)
            window[k][1] += len(v)
        gp = [t for t, w in g.get("Parties", []) if w]
        gd = {xl.iso_date(t) for k in ("Agreement Date", "Effective Date") for t, w in g.get(k, []) if w} - {None}
        r = ex.extract(par["context"][:CUAD_WINDOW])
        n += 1
        n_valid += r["valid_json"]
        pd_ = {xl.iso_date(x["value"]) for x in r["dates"]} - {None}
        if gp:
            a, b, c = xl.prf(r["parties"], gp)
            tp, npred, cov, ngold = tp + a, npred + b, cov + c, ngold + len(gp)
        if gd:
            dtp, dpred, dcov, dgold = dtp + len(pd_ & gd), dpred + len(pd_), dcov + len(pd_ & gd), dgold + len(gd)
        per_doc.append({"title": d["title"], "gold_parties": gp, "gold_dates": sorted(gd), "pred": r})
    p, rc = tp / npred if npred else 0.0, cov / ngold if ngold else 0.0
    dp, dr = dtp / dpred if dpred else 0.0, dcov / dgold if dgold else 0.0
    f = lambda p, r: 2 * p * r / (p + r) if p + r else 0.0  # noqa: E731
    return {"contracts": n, "invalid_json_rate": 1 - n_valid / n if n else 0.0,
            "gold_in_window_share": {k: (v[0] / v[1] if v[1] else None, v[0], v[1]) for k, v in window.items()},
            "party": {"precision": p, "recall": rc, "f1": f(p, rc), "n_pred": npred, "n_gold_scored": ngold},
            "date": {"precision": dp, "recall": dr, "f1": f(dp, dr), "n_pred_iso": dpred, "n_gold_iso_scored": dgold}, "per_doc": per_doc}


def asbca_sample(n=50) -> list[dict]:
    rows = [json.loads(line) for f in sorted(config.raw_dir("asbca").glob("*.jsonl")) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [r for r in rows if isinstance(r.get("text"), str) and r["text"].strip()]
    return random.Random(SEED).sample(rows, min(n, len(rows)))


def run_asbca(ex, rows) -> dict:
    outs = []
    for r in rows:
        src = r["text"][-ASBCA_TAIL:]
        outs.append({"docket": r.get("docket_number"), "excerpt": src[-1500:], "pred": ex.extract(src)})
    am = [a for o in outs for a in o["pred"]["amounts"]]
    n = len(outs)
    return {"docs": n, "amounts_returned": len(am), "amounts_in_source_share": sum(a["in_source"] for a in am) / len(am) if am else None,
            "outcome_share": sum(bool(o["pred"]["outcome"]) for o in outs) / n if n else 0.0,
            "invalid_json_rate": sum(not o["pred"].get("valid_json", True) for o in outs) / n if n else 0.0, "per_doc": outs}


class _Regex(RegexExtractor):
    def extract(self, text):
        return {**super().extract(text), "parties": [], "dates": [], "valid_json": True}


def write_handcheck() -> None:
    files = sorted(OUT.glob("extract-*.json"))
    runs = {f.stem[8:]: json.loads(f.read_text(encoding="utf-8")) for f in files if f.name != "extract-handcheck.json"}
    runs = {k: v for k, v in runs.items() if v.get("asbca")}
    if not runs:
        return
    lines = ["# Extraction hand-check (NOT gold)", "", "Side-by-side model outputs on ASBCA decisions (last 6,000 chars fed; last 1,500 shown). "
             "There is no gold for these: a human must judge them. in_source only means the digits occur in the text, not that the amount is the right one.", ""]
    first = next(iter(runs.values()))["asbca"]["per_doc"]
    for i in range(min(10, len(first))):
        lines += [f"## {i + 1}. {first[i]['docket']}", "", "```text", first[i]["excerpt"], "```", ""]
        for b, v in runs.items():
            if i < len(v["asbca"]["per_doc"]):
                p = v["asbca"]["per_doc"][i]["pred"]
                lines += [f"**{b}** valid_json={p['valid_json']} outcome={p['outcome']!r}", "",
                          "amounts: " + ("; ".join(f"{a['value']} [{'ok' if a['in_source'] else 'NOT IN SOURCE'}] ({a['context'][-40:]})" for a in p["amounts"][:12]) or "none"), ""]
    (OUT / "extract-handcheck.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", required=True, choices=[*xl.BACKENDS, "regex"])
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    res = {"backend": a.backend, "seed": SEED}
    try:  # a missing key, or one rejected mid-run (e.g. HTTP 401 "expired"), skips the backend instead of scoring it
        ex = _Regex() if a.backend == "regex" else xl.get(a.backend)
        t0 = time.time()
        if a.backend != "regex":  # regex returns no parties/dates, so scoring it on CUAD would be a row of zeros
            contracts, how = cuad_contracts()
            contracts = contracts[:a.limit] if a.limit else contracts
            res["cuad_sample"] = how
            res["cuad"] = run_cuad(ex, contracts)
            res["cuad_sec_per_doc"] = (time.time() - t0) / max(1, len(contracts))
        t1 = time.time()
        rows = asbca_sample(a.limit or 50)
        res["asbca"] = run_asbca(ex, rows)
        res["asbca"]["sec_per_doc"] = (time.time() - t1) / max(1, len(rows))
    except xl.BackendUnavailable as e:
        print(f"UNAVAILABLE {a.backend}: {type(e).__name__}")
        raise SystemExit(2)
    (OUT / f"extract-{a.backend}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    write_handcheck()
    s = {k: v for k, v in res["asbca"].items() if k != "per_doc"}
    print(json.dumps({"backend": a.backend, "cuad_sample": res.get("cuad_sample"),
                      "cuad": {k: v for k, v in res.get("cuad", {}).items() if k != "per_doc"}, "cuad_sec_per_doc": res.get("cuad_sec_per_doc"), "asbca": s}, indent=1, default=str))
    del ex
    gc.collect()
    try:
        import torch
        torch.cuda.empty_cache()
    except Exception:
        pass


if __name__ == "__main__":
    main()
