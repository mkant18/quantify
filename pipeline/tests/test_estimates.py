"""Estimate rows: flag dict <-> estimate rows round trip, and the DB write/read used by /score."""
from pipeline.stats import estimates
from pipeline.tests.test_core import db  # noqa: F401

FLAG = {"pattern_id": 7, "clause_type": "Cap On Liability", "n_contracts": 40, "n_disputes": 6, "exposure_years": 120.5,
        "rate_per_contract_year": 0.05, "rate_interval_90": (0.03, 0.08), "rate_interval_95": (0.02, 0.09),
        "severity_median": 250000.0, "severity_interval_90": (150000.0, 400000.0), "n_amounts_disclosed": 3, "n_amounts_missing": 3,
        "caveats": ["SYNTHETIC outcomes."], "covariates_adjusted": ["deal_size_band"], "sources": {"disputes": 6, "contracts": 40}}


def test_rows_round_trip():
    rows = estimates.to_rows(FLAG, run="SYNTHETIC-test")
    assert {r["metric"] for r in rows} == {"dispute_rate_per_contract_year", "severity_median"}
    assert [r["interval_level"] for r in rows if r["metric"] == "dispute_rate_per_contract_year"] == [0.9, 0.95]
    back = estimates.from_rows(rows)
    assert back["rate_interval_95"] == (0.02, 0.09) and back["severity_median"] == 250000.0 and back["caveats"] == FLAG["caveats"]


def test_rows_without_severity():
    f = {**FLAG, "severity_median": None, "severity_interval_90": None}
    back = estimates.from_rows(estimates.to_rows(f, run="r"))
    assert back["severity_median"] is None and back["severity_interval_90"] is None


def test_write_then_read_latest(db):  # noqa: F811
    db.execute("INSERT INTO clause_pattern (pattern_id, version, label, clause_type) VALUES (7, 1, 'x', 'Cap On Liability')")
    estimates.write(db, [FLAG], version=1, run="SYNTHETIC-old")
    estimates.write(db, [{**FLAG, "rate_per_contract_year": 0.06}], version=1, run="SYNTHETIC-new")
    got = estimates.read(db, version=1)
    assert list(got) == [7] and got[7]["rate_per_contract_year"] == 0.06 and got[7]["model_run"] == "SYNTHETIC-new"
