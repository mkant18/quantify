"""SYNTHETIC data with known true parameters. Never real; every row has is_synthetic=True.

Run: .venv/Scripts/python -I -m pipeline.stats.synthetic
"""
import numpy as np
import pandas as pd

from pipeline import config

OUT_DIR = config.DATA_DIR / "derived" / "stats"
TYPES = ["efforts", "termination", "indemnity"]
SIZES = ["lt1M", "1-10M", "gt10M"]
INDUSTRIES = ["software", "manufacturing", "energy"]
LAWS = ["NY", "DE", "CA"]
# True effects on log dispute rate / log amount (reference level = first, effect 0).
TRUE = {
    "size": {"lt1M": 0.0, "1-10M": 0.3, "gt10M": 0.7},
    "industry": {"software": 0.0, "manufacturing": 0.2, "energy": 0.4},
    "law": {"NY": 0.0, "DE": -0.2, "CA": 0.1},
    "log_amount_size": {"lt1M": 0.0, "1-10M": 0.8, "gt10M": 1.6},
}
REFERENCE = {"deal_size_band": "lt1M", "industry": "software", "governing_law": "NY"}  # true effect 0
MODES = ["settled", "judgment", "award", "withdrawn"]


def generate(n_contracts=4000, patterns_per_type=4, seed=0, patterns=None):
    """Return (contracts, disputes, truth). truth has per-pattern baseline rate and median amount.
    patterns: optional [(pattern_id, clause_type)] to generate outcomes for (e.g. real wording families); default 3 x 4 toy ones."""
    rng = np.random.default_rng(seed)
    pats = list(patterns) if patterns else [(f"{t}_{k}", t) for t in TYPES for k in range(patterns_per_type)]
    types = list(dict.fromkeys([*TYPES, *(t for _, t in pats)]))
    type_mu = {t: np.log(0.04) for t in types} | dict(zip(TYPES, np.log([0.04, 0.02, 0.06])))
    truth = pd.DataFrame(pats, columns=["pattern_id", "clause_type"])
    truth["true_log_rate"] = [type_mu[t] + rng.normal(0, 0.4) for _, t in pats]
    truth["true_rate"] = np.exp(truth.true_log_rate)
    truth["true_log_amount"] = [np.log(250_000) + 0.3 * (types.index(t) % 3) + rng.normal(0, 0.4) for _, t in pats]
    truth["true_median_amount"] = np.exp(truth.true_log_amount)  # at reference size band, paid/awarded basis
    sigma_amt = 1.0

    pi = rng.integers(0, len(pats), n_contracts)
    c = pd.DataFrame({
        "contract_id": [f"SYNTHETIC-C{i:05d}" for i in range(n_contracts)],
        "pattern_id": truth.pattern_id.values[pi],
        "clause_type": truth.clause_type.values[pi],
        "deal_size_band": rng.choice(SIZES, n_contracts),
        "industry": rng.choice(INDUSTRIES, n_contracts),
        "governing_law": rng.choice(LAWS, n_contracts),
        "exposure_years": rng.uniform(0.25, 8, n_contracts).round(2),  # observation window
    })
    c["censored"] = rng.random(n_contracts) < 0.6  # observation ended before contract term did
    lr = (truth.true_log_rate.values[pi] + c.deal_size_band.map(TRUE["size"]).values
          + c.industry.map(TRUE["industry"]).values + c.governing_law.map(TRUE["law"]).values)
    c["dispute_count"] = rng.poisson(np.exp(lr) * c.exposure_years)

    d = c.loc[c.index.repeat(c.dispute_count), ["contract_id", "pattern_id", "clause_type", "deal_size_band"]].reset_index(drop=True)
    n = len(d)
    d["dispute_id"] = [f"SYNTHETIC-D{i:05d}" for i in range(n)]
    d["outcome_mode"] = rng.choice(MODES, n, p=[0.6, 0.15, 0.1, 0.15])
    nonmon = rng.random(n) < 0.15
    p_disc = np.where(d.deal_size_band == "gt10M", 0.15, 0.4)  # bigger deals disclose less: MAR given size
    disclosed = rng.random(n) < p_disc
    status = np.where(nonmon, "non_monetary", np.where(disclosed, np.where(rng.random(n) < 0.2, "estimated", "disclosed"),
                      np.where(rng.random(n) < 0.7, "undisclosed", "unknown")))
    d["amount_status"] = status
    d["basis"] = rng.choice(["paid", "awarded", "claimed", "legal_costs"], n, p=[0.5, 0.2, 0.2, 0.1])
    pj = pd.Series(truth.index, index=truth.pattern_id)[d.pattern_id].values
    amt = np.exp(truth.true_log_amount.values[pj] + d.deal_size_band.map(TRUE["log_amount_size"]).values
                 + rng.normal(0, sigma_amt, n))
    amt = np.where(d.basis == "claimed", amt * 2, np.where(d.basis == "legal_costs", amt * 0.2, amt))
    d["amount"] = np.where(np.isin(status, ["disclosed", "estimated"]), amt.round(0), np.nan)
    for df in (c, d, truth):
        df["is_synthetic"] = True
    return c, d, truth


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    c, d, t = generate()
    for name, df in [("contracts", c), ("disputes", d), ("truth", t)]:
        df.to_parquet(OUT_DIR / f"SYNTHETIC_{name}.parquet", index=False)
    print(f"SYNTHETIC: {len(c)} contracts, {len(d)} disputes -> {OUT_DIR}")


if __name__ == "__main__":
    main()
