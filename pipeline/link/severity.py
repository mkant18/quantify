"""Severity bands for disputes (doc 10): how much money is at stake, judged by a System One Score (Jev or Laya) on the decision text.

Silver label for measuring it: the largest dollar figure that appears verbatim in the same excerpt. That is a proxy (a decision can
quote unrelated figures), so agreement with it is reported as agreement, not accuracy.
CLI: doppler run -p quantify -c dev -- .venv/Scripts/python -I -m pipeline.link.severity --backend jev --proposed
"""
from __future__ import annotations

import argparse
import re

from pipeline.models.extract import _AMT

LEVELS = [
    "No money is at stake, or the amount in dispute is under $100,000 (for example a claim for a few thousand dollars of costs).",
    "The amount in dispute is between $100,000 and $1 million.",
    "The amount in dispute is between $1 million and $10 million.",
    "The amount in dispute is $10 million or more.",
]
LABELS = ["under $100k", "$100k to $1M", "$1M to $10M", "$10M or more"]
_EDGES = (1e5, 1e6, 1e7)
# Jev bake-off (163 ASBCA decisions): confidence >= 0.5 agreed exactly with the silver band 61.7% of the time, below it 9.1%.
MIN_CONF = 0.5
_MULT = {"thousand": 1e3, "million": 1e6, "billion": 1e9}
INSTRUCTIONS = ("How much money is in dispute in the case described in `decision`? Use the amount claimed or awarded in this "
                "dispute, not unrelated figures quoted from other cases.")


def dollars(s: str) -> float:
    """'$1.2 million' -> 1200000.0. Expects one _AMT match."""
    num = float(re.search(r"\d[\d,]*(?:\.\d+)?", s).group(0).replace(",", ""))
    word = re.search(r"(thousand|million|billion)", s, re.I)
    return num * (_MULT[word.group(1).lower()] if word else 1)


def band_of(amount: float | None) -> int | None:
    return None if amount is None else sum(amount >= e for e in _EDGES)


def excerpt(text: str, head: int = 8000, tail: int = 4000) -> str:
    """Verbatim start and end of a decision: claims are usually stated early, the disposition late."""
    return text if len(text) <= head + tail else text[:head] + "\n[...]\n" + text[-tail:]


def silver_band(text: str) -> int | None:
    amts = [dollars(m.group(0)) for m in _AMT.finditer(text)]
    return band_of(max(amts)) if amts else None


def judge(client, text: str) -> dict:
    a = client.ask({"decision": text}, {"stakes": {"type": "score", "instructions": INSTRUCTIONS, "criteria": LEVELS}})["stakes"]
    s = float(a["score"])
    return {"band": min(round(s), len(LEVELS) - 1), "score": s, "confidence": float(a["confidence"]),
            "probabilities": a.get("probabilities"), "model": client.name}


def run(conn, client, dispute_ids: list[int]) -> int:
    """Judge each dispute's excerpt and append a dispute_severity row (never overwrites; the newest row is current)."""
    n = 0
    for did in dispute_ids:
        text = conn.execute("SELECT decision_text FROM dispute WHERE id = %s", (did,)).fetchone()[0]
        if not (text or "").strip():
            continue
        r = judge(client, excerpt(text))
        conn.execute("INSERT INTO dispute_severity (dispute_id, band, score, confidence, model) VALUES (%s,%s,%s,%s,%s)",
                     (did, r["band"], r["score"], r["confidence"], r["model"]))
        n += 1
    return n


if __name__ == "__main__":
    import json
    import time

    from pipeline import config
    from pipeline.db import connect
    from pipeline.models.interfaces import BackendUnavailable
    from pipeline.models.systemone import get_client

    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="jev", help="jev | laya | scaledown-classify")
    ap.add_argument("--proposed", action="store_true", help="judge the disputes in the review queue and store the bands")
    ap.add_argument("--bakeoff", type=int, default=0, help="measure on N ASBCA decisions against the silver label (stores nothing)")
    a = ap.parse_args()
    try:
        client = get_client(a.backend)
    except BackendUnavailable as e:
        raise SystemExit(f"{a.backend}: skipped: {type(e).__name__}")
    with connect() as conn:
        if a.proposed:
            ids = [r[0] for r in conn.execute("SELECT DISTINCT dispute_id FROM attribution WHERE status = 'proposed'").fetchall()]
            print(f"stored {run(conn, client, ids)} severity bands; usage {client.usage}")
        if a.bakeoff:
            rows = conn.execute("""SELECT id, decision_text FROM dispute WHERE forum = 'ASBCA' AND decision_text IS NOT NULL
                                   ORDER BY md5(id::text) LIMIT %s""", (a.bakeoff,)).fetchall()  # seeded-by-hash sample
            res, t0 = [], time.time()
            for did, text in rows:
                ex = excerpt(text)
                g = silver_band(ex)
                if g is None:
                    continue
                r = judge(client, ex)
                res.append({"dispute_id": did, "silver": g, "band": r["band"], "score": r["score"], "confidence": r["confidence"]})
            n = len(res)
            exact = sum(r["band"] == r["silver"] for r in res) / n if n else float("nan")
            within1 = sum(abs(r["band"] - r["silver"]) <= 1 for r in res) / n if n else float("nan")
            mae = sum(abs(r["score"] - r["silver"]) for r in res) / n if n else float("nan")
            summ = {"backend": a.backend, "n_scored": n, "n_drawn": len(rows), "exact": exact, "within_one_band": within1,
                    "mean_abs_error_levels": mae, "seconds_per_item": (time.time() - t0) / max(n, 1), "usage": client.usage}
            out = config.DATA_DIR / "derived" / "bakeoff" / f"severity-{a.backend}.json"
            out.write_text(json.dumps({"summary": summ, "items": res}, indent=1), "utf-8")
            print(summ)
