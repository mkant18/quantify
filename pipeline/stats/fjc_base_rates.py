"""Base rates by nature of suit from the FJC IDB contract subset (descriptive, not a model).

Run: .venv/Scripts/python -I -m pipeline.stats.fjc_base_rates
"""
import json
import sys

import pandas as pd

from pipeline import config

CAVEATS = [
    "FJC IDB amounts (JUDGMENT, DEMANDED) are in THOUSANDS of dollars and have known reliability problems "
    "(missing, rounded, and sometimes miscoded); treat as order-of-magnitude.",
    "Federal district-court cases only; filed disputes, not all disputes. Settled cases often carry no amount.",
    "Rates here are shares of filed cases, not per-contract rates; there is no contract denominator.",
]
# Candidate column names (IDB uses upper case); matched case-insensitively at runtime.
NOS, DISP, JUDG, AMT = "nos", "disp", "judgment", "amtrec"


def _col(df, *names):
    low = {c.lower(): c for c in df.columns}
    return next((low[n] for n in names if n in low), None)


def base_rates(df: pd.DataFrame) -> dict:
    nos, disp = _col(df, NOS, "nature_of_suit"), _col(df, DISP, "disposition")
    judg, amt = _col(df, JUDG, "judgment_code"), _col(df, AMT, "amount_received")
    if nos is None:
        raise SystemExit(f"No nature-of-suit column found; columns are {list(df.columns)}")
    out = {}
    for k, g in df.groupby(nos):
        r = {"n_cases": int(len(g))}
        if disp:
            r["disposition_mix"] = g[disp].value_counts(normalize=True, dropna=False).round(4).astype(float).to_dict()
        if judg:
            # IDB JUDGMENT: 1 plaintiff, 2 defendant, 3 both, 4 unknown; 0/blank = none. Check in the codebook.
            r["share_with_judgment_code"] = float(pd.to_numeric(g[judg], errors="coerce").isin([1, 2, 3, 4]).mean())
        if amt:
            a = pd.to_numeric(g[amt], errors="coerce")
            a = a[a > 0]
            r["n_with_amount"] = int(len(a))
            r["share_with_amount"] = float(len(a) / len(g))
            if len(a):
                r["amount_thousands_quantiles"] = a.quantile([.1, .25, .5, .75, .9]).to_dict()
        out[str(k)] = r
    return {"by_nature_of_suit": out, "columns_used": {"nos": nos, "disp": disp, "judgment": judg, "amount": amt},
            "caveats": CAVEATS}


def main():
    src = config.raw_dir("fjc_idb") / "contract_cases.parquet"
    if not src.exists():
        print("no FJC data yet. Once the download finishes, rerun:\n"
              "  .venv/Scripts/python -I -m pipeline.stats.fjc_base_rates")
        return 0
    res = base_rates(pd.read_parquet(src))
    dst = config.DATA_DIR / "derived" / "stats"
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "fjc_base_rates.json").write_text(json.dumps(res, indent=1, default=str))
    print(f"wrote {dst / 'fjc_base_rates.json'}; columns used: {res['columns_used']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
