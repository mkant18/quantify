"""Per-pattern estimate rows: the stats job writes them, /score reads them.

No public data links a contract clause to a dispute and its outcome (doc 15), so the outcomes fitted here are SYNTHETIC,
generated per real wording-family pattern by pipeline.stats.synthetic. Every such row says so in model_run, caveats and
detail.is_synthetic; placeholder rows (build_patterns_offline.seed_synthetic_estimates) also carry None counts. Demo claims stay
descriptive: no dollar figure or rate from these rows is real data (Overview §7).
CLI: uv run python -m pipeline.stats.estimates --version 1
"""
from __future__ import annotations

import argparse
import datetime as dt
import json

RATE, SEV = "dispute_rate_per_contract_year", "severity_median"


def to_rows(f: dict, run: str) -> list[dict]:
    detail = {k: f[k] for k in ("clause_type", "n_contracts", "n_disputes", "exposure_years", "n_amounts_disclosed",
                                "n_amounts_missing", "caveats", "sources")}
    detail["is_synthetic"] = bool(f.get("is_synthetic", False))
    base = {"pattern_id": f["pattern_id"], "model_run": run, "covariates_adjusted": list(f["covariates_adjusted"]), "detail": detail}
    rows = [{**base, "metric": RATE, "mean": f["rate_per_contract_year"], "lo": lo, "hi": hi, "interval_level": lvl}
            for lvl, (lo, hi) in ((0.9, f["rate_interval_90"]), (0.95, f["rate_interval_95"]))]
    if f.get("severity_median") is not None:
        lo, hi = f["severity_interval_90"]
        rows.append({**base, "metric": SEV, "mean": f["severity_median"], "lo": lo, "hi": hi, "interval_level": 0.9})
    return rows


def from_rows(rows: list[dict]) -> dict:
    by = {(r["metric"], round(r["interval_level"], 2)): r for r in rows}
    r90, r95, sev = by[(RATE, 0.9)], by[(RATE, 0.95)], by.get((SEV, 0.9))
    return {"pattern_id": r90["pattern_id"], **r90["detail"], "model_run": r90["model_run"],
            "rate_per_contract_year": r90["mean"], "rate_interval_90": (r90["lo"], r90["hi"]), "rate_interval_95": (r95["lo"], r95["hi"]),
            "severity_median": sev["mean"] if sev else None, "severity_interval_90": (sev["lo"], sev["hi"]) if sev else None,
            "covariates_adjusted": list(r90["covariates_adjusted"])}


def write(conn, flags: list[dict], version: int, run: str) -> int:
    rows = [r for f in flags for r in to_rows(f, run)]
    with conn.cursor() as cur:
        cur.executemany("""INSERT INTO estimate (pattern_id, pattern_version, model_run, metric, mean, lo, hi, interval_level,
                           covariates_adjusted, detail) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                        [(r["pattern_id"], version, r["model_run"], r["metric"], r["mean"], r["lo"], r["hi"], r["interval_level"],
                          r["covariates_adjusted"], json.dumps(r["detail"])) for r in rows])
    return len(rows)


def read(conn, version: int) -> dict[int, dict]:
    """pattern_id -> flag dict from the newest model_run of each pattern."""
    q = conn.execute("""SELECT pattern_id, model_run, metric, mean, lo, hi, interval_level, covariates_adjusted, detail FROM estimate e
                        WHERE pattern_version = %s AND model_run = (SELECT model_run FROM estimate x
                          WHERE x.pattern_id = e.pattern_id AND x.pattern_version = e.pattern_version ORDER BY id DESC LIMIT 1)
                        ORDER BY id""", (version,)).fetchall()
    keys = ("pattern_id", "model_run", "metric", "mean", "lo", "hi", "interval_level", "covariates_adjusted", "detail")
    groups: dict[int, list[dict]] = {}
    for r in q:
        groups.setdefault(r[0], []).append(dict(zip(keys, r)))
    return {p: from_rows(rs) for p, rs in groups.items()}


def fit_synthetic(conn, version: int, seed: int = 0, **fit_kw) -> list[dict]:
    """SYNTHETIC outcomes for each real pattern (contract count ~ member count), then the PyMC frequency + severity fit."""
    from pipeline.stats.report import flags_for
    from pipeline.stats.synthetic import REFERENCE, generate
    pats = conn.execute("""SELECT p.pattern_id, p.clause_type, count(m.*) FROM clause_pattern p
                           JOIN clause_pattern_member m ON m.pattern_id = p.pattern_id AND m.pattern_version = p.version
                           WHERE p.version = %s GROUP BY 1, 2 ORDER BY 1""", (version,)).fetchall()
    c, d, _ = generate(n_contracts=sum(max(n, 20) * 10 for *_, n in pats), seed=seed,
                       patterns=[(str(p), t) for p, t, _ in pats])
    flags = flags_for(c, d, reference=REFERENCE, **fit_kw)
    for f in flags:
        f["pattern_id"] = int(f["pattern_id"])
        f["is_synthetic"] = True
        f["caveats"] = ["SYNTHETIC outcomes: no public data links these clauses to disputes yet. The wording family is real (CUAD).",
                        *f["caveats"]]
    return flags


if __name__ == "__main__":
    from pipeline.db import connect
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, default=1)
    a = ap.parse_args()
    with connect() as conn:
        run = f"SYNTHETIC-outcomes:{dt.date.today().isoformat()}"
        n = write(conn, fit_synthetic(conn, a.version), a.version, run)
        print(f"wrote {n} estimate rows ({run})")
