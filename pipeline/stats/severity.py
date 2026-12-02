"""Severity: hierarchical log-normal on disclosed amounts + disclosure-probability layer."""
import numpy as np
import pandas as pd
import pymc as pm

from .frequency import _codes

OBSERVED, MISSING = {"disclosed", "estimated"}, {"undisclosed", "unknown"}
COVARIATES = ["deal_size_band"]


def fit_severity(disputes: pd.DataFrame, bases=("awarded", "paid"), reference=None, draws=500, tune=500, chains=2, seed=0) -> pd.DataFrame:
    """disputes needs pattern_id, clause_type, deal_size_band, amount, amount_status, basis.

    Non-monetary disputes are out of scope (no amount exists). Observed amounts are used only for the
    chosen `bases` (claimed and legal-cost amounts are different quantities). Missing-amount disputes
    stay in the disclosure layer and are counted, not dropped.
    """
    d = disputes[~disputes.amount_status.eq("non_monetary")].copy()
    d["obs"] = d.amount_status.isin(OBSERVED) & d.basis.isin(bases) & d.amount.gt(0)
    d["miss"] = d.amount_status.isin(MISSING)
    d = d[d.obs | d.miss].reset_index(drop=True)
    pat = d.drop_duplicates("pattern_id")[["pattern_id", "clause_type"]].sort_values("pattern_id").reset_index(drop=True)
    pj = pd.Categorical(d.pattern_id, categories=pat.pattern_id).codes
    types = sorted(pat.clause_type.unique())
    tj = pd.Categorical(pat.clause_type, categories=types).codes
    sc, levels = _codes(d.deal_size_band, (reference or {}).get("deal_size_band"))
    o = d.obs.values
    with pm.Model():
        mu_t = pm.Normal("mu_type", np.log(1e5), 3, shape=len(types))
        tau = pm.HalfNormal("tau", 1.0)
        z = pm.Normal("z", 0, 1, shape=len(pat))
        sig = pm.HalfNormal("sigma", 2.0)
        lm = mu_t[tj] + tau * z  # pattern log-median at reference size band
        mean = lm[pj]
        p_logit = pm.Normal("disc_icpt", 0, 2)
        if len(levels) > 1:
            b = pm.math.concatenate([[0.0], pm.Normal("b_size", 0, 2, shape=len(levels) - 1)])
            mean = mean + b[sc]
            bd = pm.math.concatenate([[0.0], pm.Normal("disc_size", 0, 2, shape=len(levels) - 1)])
            p_logit = p_logit + bd[sc]
        pm.Normal("loga", mean[o], sig, observed=np.log(d.amount.values[o]))
        pm.Bernoulli("disclosed", logit_p=p_logit, observed=o.astype(int))
        pm.Deterministic("log_median", lm)
        idata = pm.sample(draws=draws, tune=tune, chains=chains, random_seed=seed, progressbar=False, cores=1,
                          target_accept=0.9)
    s = np.exp(idata.posterior["log_median"].stack(s=("chain", "draw")).values)
    out = pat.copy()
    out["median_loss"] = np.median(s, 1)
    out["loss_lo90"], out["loss_hi90"] = np.quantile(s, [0.05, 0.95], axis=1)
    out["loss_lo95"], out["loss_hi95"] = np.quantile(s, [0.025, 0.975], axis=1)
    cnt = d.groupby("pattern_id").agg(n_disclosed=("obs", "sum"), n_missing=("miss", "sum"))
    out = out.join(cnt, on="pattern_id")
    out["n_disclosed"] = out.n_disclosed.fillna(0).astype(int)
    out["n_missing"] = out.n_missing.fillna(0).astype(int)
    out["covariates_adjusted"] = [list(COVARIATES)] * len(out)
    out["caveats"] = [[
        "Median loss is at the reference deal-size band, for amounts on basis " + "/".join(bases) + ".",
        "Undisclosed/unknown amounts are assumed missing at random given deal size (disclosure is modelled on "
        "size); if undisclosed settlements differ in size, the median is biased in an unknown direction.",
        "Non-monetary outcomes and other amount bases (claimed, legal costs) are excluded from severity.",
        "'estimated' amounts are treated like disclosed ones.",
    ]] * len(out)
    return out
