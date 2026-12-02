"""Segmentation check on CUAD test contracts: does the rules splitter keep expert-labelled clauses whole, at a useful grain?

No gold segmentation exists, so two proxies (higher is better on the first, the second must stay small):
- integrity: share of CUAD gold spans that sit inside a single segment (a split through a clause breaks matching);
- locality: gold span length / length of the segment holding it (1.0 = the segment is the clause; tiny = a whole-document blob).
Kanon 2 Enricher would be the comparison; it needs ISAACUS_API_KEY and skips without one.
CLI: .venv/Scripts/python -I -m pipeline.models.bakeoff_segment
"""
from __future__ import annotations

import bisect
import json

import numpy as np

from pipeline import config
from pipeline.extract.parse import split_clauses
from pipeline.models import encoder_cls


def score(text: str, spans: list[tuple[int, int]], segs: list[dict]) -> tuple[list[bool], list[float]]:
    starts = [s["start"] for s in segs]
    whole, loc = [], []
    for s, e in spans:
        i = max(bisect.bisect_right(starts, s) - 1, 0)
        seg = segs[i] if segs else {"start": 0, "end": len(text)}
        ok = seg["start"] <= s and e <= seg["end"]
        whole.append(ok)
        if ok:
            loc.append((e - s) / max(seg["end"] - seg["start"], 1))
    return whole, loc


def main():
    split = set(json.loads(encoder_cls.cuad_split_file().read_text("utf-8"))["test"])
    whole, loc, nseg, single = [], [], [], 0
    for d in encoder_cls._cuad_data():
        if d["title"] not in split:
            continue
        p = d["paragraphs"][0]
        text = p["context"]
        spans = sorted({(a["answer_start"], a["answer_start"] + len(a["text"])) for q in p["qas"] for a in q["answers"]})
        segs = split_clauses(text)
        single += len(segs) <= 1
        nseg.append(len(segs))
        w, l = score(text, spans, segs)
        whole += w
        loc += l
    res = {"backend": "rules (pipeline.extract.parse.split_clauses)", "contracts": len(nseg), "gold_spans": len(whole),
           "integrity": float(np.mean(whole)), "locality_median": float(np.median(loc)),
           "segments_per_contract_median": float(np.median(nseg)), "contracts_with_one_segment": single,
           "kanon-2-enricher": "skipped: ISAACUS_API_KEY not set" if not config.key("ISAACUS_API_KEY") else "not implemented"}
    out = config.DATA_DIR / "derived" / "bakeoff" / "segment-cuad.json"
    out.write_text(json.dumps(res, indent=1), "utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
