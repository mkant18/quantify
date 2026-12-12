"""Honest per-pattern denominators: full contracts at risk vs opinion excerpts vs unknown history, identity dedup, the verified
disputed set, imputed exposure and rate eligibility. Offline: the counting is a pure function over fetched rows."""
from datetime import date

import pytest

from pipeline.stats import denominators as d

FULL, EXCERPT = "full_contract", "opinion_excerpt"
WINDOW = (date(2020, 1, 1), date(2022, 1, 1))


def member(cid, origin=FULL, history="yes", window=WINDOW, term=None):
    return (cid, origin, history, *(window or (None, None)), term)


def test_opinion_excerpts_never_enter_the_denominator():
    rows = [member(1), member(2), member(3, EXCERPT), member(4, EXCERPT), member(5, EXCERPT)]
    t = d.tally(rows, disputed={1, 3, 4, 5}, fingerprints={})
    assert (t["n_full_contract"], t["n_opinion_excerpt"]) == (2, 3)
    assert (t["disputed_contracts"], t["undisputed_contracts"], t["total_observed_contracts"]) == (1, 1, 2)


def test_unknown_history_is_counted_separately_and_is_not_at_risk():
    rows = [member(1, history="no"), member(2, history="unknown"), member(3, history="partial"), member(4, history="unknown")]
    t = d.tally(rows, disputed={2}, fingerprints={})
    assert t["n_history_unknown"] == 2 and t["n_full_contract"] == 2 and t["total_observed_contracts"] == 2
    assert t["n_history_partial"] == 1 and t["rate_eligible"] is True  # partial is at risk and counted, and flagged
    assert t["disputed_contracts"] == 0 and t["rate_eligible"] is True


def test_membership_partitions_into_the_three_buckets():
    rows = [member(1), member(2, history="unknown"), member(3, EXCERPT), member(4), member(5, EXCERPT)]
    t = d.tally(rows, disputed=set(), fingerprints={})
    assert t["n_full_contract"] + t["n_history_unknown"] + t["n_opinion_excerpt"] == len(rows)
    assert t["total_observed_contracts"] == t["disputed_contracts"] + t["undisputed_contracts"] == t["n_full_contract"]


def test_distinct_contracts_sharing_a_clause_text_are_not_collapsed():
    # Same boilerplate clause, different whole contracts: the identity is the whole contract, not the clause hash.
    rows = [member(1), member(2), member(3)]
    fp = {1: "aaa", 2: "bbb", 3: "ccc"}
    t = d.tally(rows, disputed=set(), fingerprints=fp)
    assert t["n_full_contract"] == 3 and t["dedup_dropped_contracts"] == 0


def test_identical_whole_contracts_collapse_to_the_lowest_id_and_keep_disputed_status():
    rows = [member(7, window=None, term=12), member(3), member(5)]
    fp = {3: "same", 5: "same", 7: "other"}
    t = d.tally(rows, disputed={5}, fingerprints=fp)
    assert t["n_full_contract"] == 2 and t["dedup_dropped_contracts"] == 1 and t["disputed_contracts"] == 1
    assert t["contract_years_observed"] == pytest.approx(round(731 / 365.25 + 1.0, 3))


def test_duplicates_take_the_best_known_history_so_a_researched_dispute_counts():
    # Lowest id is unresearched ('unknown'); its researched duplicate is 'partial' and disputed: the group is at risk and disputed.
    rows = [member(1, history="unknown"), member(2, history="partial")]
    t = d.tally(rows, disputed={2}, fingerprints={1: "same", 2: "same"})
    assert (t["n_full_contract"], t["n_history_unknown"], t["n_history_partial"]) == (1, 0, 1)
    assert t["disputed_contracts"] == 1 and t["dedup_dropped_contracts"] == 1


def test_a_fully_known_duplicate_outranks_partial_history():
    rows = [member(1, history="partial"), member(2, history="no")]
    t = d.tally(rows, disputed=set(), fingerprints={1: "same", 2: "same"})
    assert (t["n_full_contract"], t["n_history_partial"], t["n_history_unknown"]) == (1, 0, 0)


def test_tally_is_independent_of_row_order():
    rows = [member(i, window=WINDOW if i % 2 else None, term=None if i % 2 else 6) for i in range(1, 9)]
    fp = {1: "x", 2: "x", 3: "y", 4: "y", 5: "z", 6: "w", 7: "w", 8: "v"}
    assert d.tally(rows, {2, 7}, fp) == d.tally(rows[::-1], {2, 7}, fp)


def test_exposure_is_measured_imputed_from_term_or_zero_never_a_silent_one_year():
    assert d.exposure_years(date(2020, 1, 1), date(2021, 1, 1), 60) == (pytest.approx(366 / 365.25), False)
    assert d.exposure_years(None, None, 24) == (2.0, True)
    assert d.exposure_years(None, None, None) == (0.0, True)
    assert d.exposure_years(date(2021, 1, 1), date(2020, 1, 1), None)[0] == 0.0
    measured = d.tally([member(1)], set(), {})
    assert measured["years_imputed"] is False
    for row in (member(1, window=None, term=18), member(1, window=None)):
        assert d.tally([row], set(), {})["years_imputed"] is True
    assert d.tally([member(1, window=None)], set(), {})["contract_years_observed"] == 0.0


def test_pattern_with_no_at_risk_full_contract_is_not_rate_eligible():
    only_excerpts = d.tally([member(1, EXCERPT), member(2, EXCERPT)], {1, 2}, {})
    assert only_excerpts["rate_eligible"] is False and only_excerpts["total_observed_contracts"] == 0
    only_unknown = d.tally([member(1, history="unknown")], set(), {})
    assert only_unknown["rate_eligible"] is False and only_unknown["n_history_unknown"] == 1
    assert d.tally([], set(), {})["rate_eligible"] is False


def test_full_contracts_with_zero_measured_exposure_are_not_rate_eligible():
    # Partial-history CUAD contracts: at risk and counted, but no observation window and no term, so zero years observed.
    undated = d.tally([member(1, window=None), member(2, window=None)], disputed={1}, fingerprints={})
    assert undated["n_full_contract"] == 2 and undated["disputed_contracts"] == 1
    assert undated["contract_years_observed"] == 0.0 and undated["rate_eligible"] is False


def test_rate_eligible_needs_at_risk_full_contracts_and_positive_years():
    measured = d.tally([member(1), member(2, window=None)], disputed={1}, fingerprints={})
    assert measured["contract_years_observed"] > 0 and measured["rate_eligible"] is True
    imputed = d.tally([member(1, window=None, term=12)], disputed=set(), fingerprints={})
    assert imputed["years_imputed"] is True and imputed["contract_years_observed"] == 1.0 and imputed["rate_eligible"] is True
    zero_term = d.tally([member(1, window=None, term=0)], disputed=set(), fingerprints={})
    assert zero_term["contract_years_observed"] == 0.0 and zero_term["rate_eligible"] is False


def test_zero_length_window_is_zero_exposure_and_not_rate_eligible():
    same_day = d.tally([member(1, window=(date(2021, 6, 1), date(2021, 6, 1)))], disputed=set(), fingerprints={})
    assert same_day["n_full_contract"] == 1 and same_day["contract_years_observed"] == 0.0
    assert same_day["rate_eligible"] is False


class Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


class FakeConn:
    def __init__(self, members):
        self.members, self.statements = members, []

    def execute(self, sql, params=()):
        self.statements.append((sql, params))
        if "FROM clause_pattern WHERE" in sql:
            return Result([(11, "Cap On Liability"), (12, "Exclusivity")])
        if sql == d.DISPUTED_SQL:
            return Result([(1,)])
        if sql == d.FINGERPRINT_SQL:
            return Result([(1, "a"), (2, "b")])
        if sql == d.MEMBER_SQL:
            return Result(self.members[params[0]])
        return Result([])


def test_compute_denominators_writes_the_new_columns_per_pattern():
    conn = FakeConn({11: [member(1), member(2), member(3, EXCERPT)], 12: [member(9, EXCERPT)]})
    rows = d.compute_denominators(conn, version=4)
    cap, excl = rows
    assert (cap["pattern_id"], cap["n_full_contract"], cap["n_opinion_excerpt"], cap["disputed_contracts"], cap["rate_eligible"]) == (11, 2, 1, 1, True)
    assert (excl["n_full_contract"], excl["n_opinion_excerpt"], excl["rate_eligible"]) == (0, 1, False)
    inserts = [p for sql, p in conn.statements if sql.lstrip().startswith("INSERT INTO pattern_denominator")]
    assert [p["pid"] for p in inserts] == [11, 12] and all(p["version"] == 4 for p in inserts)
    assert inserts[0]["n_opinion_excerpt"] == 1 and inserts[1]["rate_eligible"] is False


def test_disputed_set_is_verified_links_and_graded_reviewed_attributions_only():
    sql = " ".join(d.DISPUTED_SQL.split())
    assert "JOIN contract_litigation_evidence cle ON cle.dispute_id = dc.dispute_id AND cle.contract_id = dc.contract_id" in sql
    assert "a.status IN ('approved', 'edited')" in sql and "a.evidence_grade <> 'model_inferred'" in sql and "a.role <> 'none'" in sql


def test_member_query_excludes_corpus_and_orders_by_contract_id_without_text_hash_dedup():
    sql = " ".join(d.MEMBER_SQL.split())
    assert "NOT c.is_corpus" in sql and "ORDER BY c.id" in sql and "text_hash" not in sql
    assert "ORDER BY position" in " ".join(d.FINGERPRINT_SQL.split())
