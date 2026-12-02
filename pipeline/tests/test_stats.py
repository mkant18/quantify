"""Stats layer on SYNTHETIC data (~10 s)."""
import numpy as np
import pandas as pd
import pytest

from pipeline.stats.fjc_base_rates import base_rates
from pipeline.stats.report import flags_for
from pipeline.stats.synthetic import REFERENCE, generate


@pytest.fixture(scope="module")
def run():
    c, d, t = generate()
    assert c.is_synthetic.all() and d.is_synthetic.all()
    return flags_for(c, d, reference=REFERENCE), t


def test_recovery_and_keys(run):
    flags, t = run
    need = {"n_contracts", "n_disputes", "rate_per_contract_year", "rate_interval_90", "rate_interval_95",
            "severity_median", "severity_interval_90", "caveats", "covariates_adjusted", "sources"}
    assert len(flags) == len(t)
    for f in flags:
        assert need <= f.keys() and f["covariates_adjusted"] and f["caveats"]
    f = pd.DataFrame(flags).merge(t, on="pattern_id")
    lo, hi = np.array(list(zip(*f.rate_interval_90)))
    assert ((lo <= f.true_rate) & (f.true_rate <= hi)).mean() >= 0.75
    lo, hi = np.array(list(zip(*f.severity_interval_90)))
    assert ((lo <= f.true_median_amount) & (f.true_median_amount <= hi)).mean() >= 0.6


def test_fjc_base_rates_reads_columns_at_runtime():
    df = pd.DataFrame({"NOS": [190, 190, 110], "DISP": [13, 4, 13], "JUDGMENT": [1, 0, 0], "AMTREC": [50, 0, 0]})
    r = base_rates(df)["by_nature_of_suit"]
    assert r["190"]["n_cases"] == 2 and r["190"]["share_with_judgment_code"] == 0.5
