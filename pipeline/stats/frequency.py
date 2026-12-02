"""Hierarchical Poisson dispute-rate model with log(exposure) offset (piecewise-exponential, one piece)."""
import numpy as np
import pandas as pd
import pymc as pm

COVARIATES = ["deal_size_band", "industry", "governing_law"]


def _codes(s, ref=None):
    """Integer codes with the reference level first (default: first sorted level)."""
    levels = sorted(s.unique())
    if ref in levels:
        levels.remove(ref)
        levels.insert(0, ref)
    return pd.Categorical(s, categories=levels).codes, levels


def fit_frequency(contracts: pd.DataFrame, covariates=COVARIATES, reference=None, draws=500, tune=500, chains=2, seed=0) -> pd.DataFrame:
    """contracts needs pattern_id, clause_type, exposure_years, dispute_count + covariate columns.

    Rate is per contract-year at each covariate's reference level (`reference` dict, default first sorted).
    Pattern effects are partially pooled within clause type: log-rate_j = mu_type + tau * z_j.
    """
    covariates, reference = list(covariates), reference or {}
    g = (contracts.groupby(["pattern_id", "clause_type", *covariates], as_index=False)
         .agg(n=("pattern_id", "size"), exposure=("exposure_years", "sum"), y=("dispute_count", "sum")))
    pat = g.drop_duplicates("pattern_id")[["pattern_id", "clause_type"]].sort_values("pattern_id").reset_index(drop=True)
    pj = pd.Categorical(g.pattern_id, categories=pat.pattern_id).codes
    types = sorted(pat.clause_type.unique())
    tj = pd.Categorical(pat.clause_type, categories=types).codes
    with pm.Model():
        mu_t = pm.Normal("mu_type", np.log(0.05), 1.5, shape=len(types))
        tau = pm.HalfNormal("tau", 0.5)
        z = pm.Normal("z", 0, 1, shape=len(pat))
        lr = mu_t[tj] + tau * z
        eta = lr[pj] + np.log(g.exposure.values)
        for cov in covariates:
            codes, levels = _codes(g[cov], reference.get(cov))
            if len(levels) > 1:
                b = pm.Normal(f"b_{cov}", 0, 1, shape=len(levels) - 1)
                eta = eta + pm.math.concatenate([[0.0], b])[codes]
        pm.Poisson("y", pm.math.exp(eta), observed=g.y.values)
        pm.Deterministic("log_rate", lr)
        idata = pm.sample(draws=draws, tune=tune, chains=chains, random_seed=seed, progressbar=False, cores=1,
                          target_accept=0.9)
    s = np.exp(idata.posterior["log_rate"].stack(s=("chain", "draw")).values)  # (pattern, sample)
    cnt = contracts.groupby("pattern_id").agg(n_contracts=("pattern_id", "size"), n_disputes=("dispute_count", "sum"),
                                              exposure_years=("exposure_years", "sum"))
    out = pat.copy()
    out["rate_mean"] = s.mean(1)
    out["rate_lo90"], out["rate_hi90"] = np.quantile(s, [0.05, 0.95], axis=1)
    out["rate_lo95"], out["rate_hi95"] = np.quantile(s, [0.025, 0.975], axis=1)
    out = out.join(cnt, on="pattern_id")
    out["covariates_adjusted"] = [covariates] * len(out)
    return out
