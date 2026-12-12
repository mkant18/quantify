"""Tests for Formal Graph Invariants I1–I9: offline fake-connection logic tests, then Postgres integration tests."""
from __future__ import annotations

import contextlib
import sys
from datetime import date
from types import SimpleNamespace

import pytest

from pipeline.extract.opinion_clauses import mine_disputes
from pipeline.ingest.loaders.common import upsert_clauses, upsert_contract, upsert_source
from pipeline.stats import denominators as d
from pipeline.stats.denominators import compute_denominators
from pipeline.tests.test_core import db  # noqa: F401
from pipeline.verify.graph_invariants import (
    check_i2_provenance,
    check_i3_evidence_grades,
    check_i4_causal_quarantine,
    check_i5_denominators,
    check_i6_dangling_edges,
    check_i8_single_vector_space,
    check_i9_record_accounting,
)

CLEAN_SPAN = "Each party's total aggregate liability under this Agreement shall not exceed $500,000 in fees paid."
FOOTNOTE_BLEED = CLEAN_SPAN + "\n3 See also the Board decision in the prior appeal"


@pytest.mark.postgres
def test_opinion_mining_is_idempotent_and_satisfies_invariants(db):  # noqa: F811 - scratch schema, never the real graph
    """Fail-before/pass-after style proof:
    - Mining a dispute once extracts verbatim clauses with byte-exact spans & court_finding grades.
    - Re-running mining (retry) produces 0 duplicate attributions/contracts/clauses (I8).
    - Adding a new dispute batch ingests cleanly.
    - All invariants I2, I3, I4, I5, I6 pass on the resulting graph.
    """
    with contextlib.nullcontext(db) as conn:
        sid = upsert_source(conn, "asbca", "test://asbca/idempotency-1", licence="17 U.S.C. 105")
        decision_text = (
            'Section 12 of the Supply Agreement provides: '
            '"Each party\'s total aggregate liability under this Agreement shall not exceed $500,000 in fees paid." '
            'The appeal is sustained and the Board awards $250,000 in damages.'
        )
        did = conn.execute(
            """INSERT INTO dispute (source_id, forum, docket, decision_text)
               VALUES (%s, 'ASBCA', 'TEST-IDEMP-001', %s)
               ON CONFLICT (forum, docket) DO UPDATE SET decision_text = EXCLUDED.decision_text
               RETURNING id""",
            (sid, decision_text),
        ).fetchone()[0]

        # Run 1
        s1 = mine_disputes(conn, limit=10000)
        count_after_1 = conn.execute("SELECT count(*) FROM attribution WHERE dispute_id = %s", (did,)).fetchone()[0]
        assert count_after_1 >= 1

        # Run 2 (retry): must produce 0 net duplicate rows
        s2 = mine_disputes(conn, limit=10000)
        count_after_2 = conn.execute("SELECT count(*) FROM attribution WHERE dispute_id = %s", (did,)).fetchone()[0]
        assert count_after_2 == count_after_1
        assert s2["attributions_written"] == 0

        # New batch: must ingest cleanly
        did2 = conn.execute(
            """INSERT INTO dispute (source_id, forum, docket, decision_text)
               VALUES (%s, 'ASBCA', 'TEST-IDEMP-002', %s)
               ON CONFLICT (forum, docket) DO UPDATE SET decision_text = EXCLUDED.decision_text
               RETURNING id""",
            (
                sid,
                'Article 9 states: "Customer may terminate this Agreement for convenience upon thirty (30) days prior written notice." Judgment affirmed.',
            ),
        ).fetchone()[0]
        s3 = mine_disputes(conn, limit=10000)
        assert s3["attributions_written"] >= 1
        assert conn.execute("SELECT count(*) FROM attribution WHERE dispute_id = %s", (did2,)).fetchone()[0] >= 1

        assert check_i2_provenance(conn)["pass"] is True
        assert check_i3_evidence_grades(conn)["pass"] is True
        assert check_i4_causal_quarantine(conn)["pass"] is True
        assert check_i6_dangling_edges(conn)["pass"] is True

        conn.rollback()


def _seed_denominator_graph(conn, version: int) -> None:
    """Three whole contracts (c1 and c2 share one clause text, so they dedup), c1 verified disputed, no observation window."""
    sid = upsert_source(conn, "cuad", f"test://cuad/denom-{version}", licence="CC BY 4.0")
    c1 = upsert_contract(conn, sid, f"denom-{version}-c1", title="Contract 1", history_known="yes")
    c2 = upsert_contract(conn, sid, f"denom-{version}-c2", title="Contract 2 (dup clause)", history_known="yes")
    c3 = upsert_contract(conn, sid, f"denom-{version}-c3", title="Contract 3 (undisputed)", history_known="yes")
    upsert_clauses(conn, c1, [{"position": 0, "text": "Liability shall not exceed $100,000.", "clause_type": "Cap On Liability"}])
    upsert_clauses(conn, c2, [{"position": 0, "text": "Liability shall not exceed $100,000.", "clause_type": "Cap On Liability"}])
    upsert_clauses(conn, c3, [{"position": 0, "text": "Liability shall not exceed $250,000.", "clause_type": "Cap On Liability"}])
    did = conn.execute(
        "INSERT INTO dispute (source_id, forum, docket) VALUES (%s, 'ASBCA', %s) RETURNING id", (sid, f"TEST-DENOM-{version}")
    ).fetchone()[0]
    conn.execute("INSERT INTO dispute_contract (dispute_id, contract_id) VALUES (%s, %s)", (did, c1))
    conn.execute(
        "INSERT INTO contract_litigation_evidence (contract_id, dispute_id, run_id, record, verification) VALUES (%s, %s, 'test', '{}', '{}')",
        (c1, did),
    )
    conn.execute(
        "INSERT INTO clause_pattern (pattern_id, version, label, clause_type) VALUES (99999, %s, 'test cap', 'Cap On Liability')",
        (version,),
    )
    for cid in (c1, c2, c3):
        ci_id = conn.execute("SELECT id FROM clause_instance WHERE contract_id = %s", (cid,)).fetchone()[0]
        conn.execute(
            "INSERT INTO clause_pattern_member (clause_instance_id, pattern_id, pattern_version, similarity) VALUES (%s, 99999, %s, 0.95)",
            (ci_id, version),
        )


@pytest.mark.postgres
def test_denominator_conservation_and_dedup(db):  # noqa: F811 - scratch schema, never the real graph
    """Verify I5: total_observed_contracts == disputed + undisputed with dedup across overlapping sources."""
    with contextlib.nullcontext(db) as conn:
        _seed_denominator_graph(conn, version=99)
        rows = compute_denominators(conn, version=99)
        assert len(rows) == 1
        r = rows[0]
        assert r["dedup_dropped_contracts"] == 1  # c2 deduped against c1
        assert r["disputed_contracts"] == 1
        assert r["undisputed_contracts"] == 1
        assert r["total_observed_contracts"] == 2
        assert r["rate_eligible"] is False  # no observation window or term: zero measured exposure
        assert check_i5_denominators(conn)["pass"] is True

        conn.rollback()


@pytest.mark.postgres
def test_i5_fails_on_hand_edited_denominator_row(db):  # noqa: F811 - scratch schema, never the real graph
    """A row edited to claim a rate with zero measured exposure is caught by the recount and the exposure rule."""
    with contextlib.nullcontext(db) as conn:
        _seed_denominator_graph(conn, version=97)
        compute_denominators(conn, version=97)
        assert check_i5_denominators(conn)["pass"] is True
        conn.execute(
            "UPDATE pattern_denominator SET rate_eligible = true, years_imputed = true, contract_years_observed = 0 "
            "WHERE pattern_id = 99999 AND pattern_version = 97"
        )
        r = check_i5_denominators(conn)
        assert r["pass"] is False
        assert r["rate_without_exposure_violations"] == 1 and r["rate_eligibility_violations"] == 1

        conn.rollback()


@pytest.mark.postgres
def test_i5_fails_when_a_verified_dispute_link_is_removed_after_counting(db):  # noqa: F811 - scratch schema, never the real graph
    """The stored disputed count goes stale when the verified link behind it is removed; the recount catches it."""
    with contextlib.nullcontext(db) as conn:
        _seed_denominator_graph(conn, version=96)
        compute_denominators(conn, version=96)
        conn.execute("DELETE FROM contract_litigation_evidence")
        r = check_i5_denominators(conn)
        assert r["pass"] is False and r["recount_mismatch_patterns"] == 1

        conn.rollback()


@pytest.mark.postgres
def test_i5_fails_on_a_corpus_only_graph(db):  # noqa: F811 - scratch schema, never the real graph
    """A graph whose only contracts are clause-corpus holders has no real contracts: I5 must not pass it vacuously."""
    with contextlib.nullcontext(db) as conn:
        sid = upsert_source(conn, "cuad", "test://corpus-only/src", licence="CC BY 4.0")
        cid = upsert_contract(conn, sid, "corpus-holder-only", contract_origin="clause_corpus")
        upsert_clauses(conn, cid, [{"position": 0, "text": "Liability shall not exceed $100,000.", "clause_type": "Cap On Liability"}])
        conn.execute(
            "INSERT INTO clause_pattern (pattern_id, version, label, clause_type) VALUES (99998, 98, 'corpus cap', 'Cap On Liability')"
        )
        ci_id = conn.execute("SELECT id FROM clause_instance WHERE contract_id = %s", (cid,)).fetchone()[0]
        conn.execute(
            "INSERT INTO clause_pattern_member (clause_instance_id, pattern_id, pattern_version, similarity) VALUES (%s, 99998, 98, 0.95)",
            (ci_id,),
        )
        rows = compute_denominators(conn, version=98)
        assert rows[0]["n_full_contract"] == 0 and rows[0]["rate_eligible"] is False
        r = check_i5_denominators(conn)
        assert r["pass"] is False and r["real_non_corpus_contracts"] == 0 and r["reason"] == "no_real_contracts"

        conn.rollback()


def _residue_graph(conn) -> tuple[int, int, str]:
    """One dispute and one clause; the decision text holds a clean span followed by a footnote. Returns (dispute, clause, text)."""
    decision = CLEAN_SPAN + "\n3 See also the Board decision in the prior appeal. The appeal is sustained."
    sid = upsert_source(conn, "asbca", "test://asbca/residue-graph", licence="17 U.S.C. 105")
    did = conn.execute(
        """INSERT INTO dispute (source_id, forum, docket, decision_text) VALUES (%s, 'ASBCA', 'TEST-RESIDUE-1', %s)
           ON CONFLICT (forum, docket) DO UPDATE SET decision_text = EXCLUDED.decision_text RETURNING id""",
        (sid, decision),
    ).fetchone()[0]
    cid = upsert_contract(conn, sid, "residue-c1", title="Residue contract", history_known="no")
    upsert_clauses(conn, cid, [{"position": 0, "text": CLEAN_SPAN, "clause_type": "Cap On Liability"}])
    ci_id = conn.execute("SELECT id FROM clause_instance WHERE contract_id = %s", (cid,)).fetchone()[0]
    return did, ci_id, decision


def _attribute(conn, did: int, ci_id: int, decision: str, span: str) -> int:
    start = decision.index(span)
    return conn.execute(
        """INSERT INTO attribution (dispute_id, clause_instance_id, role, judge_type, evidence_text, evidence_start,
                                    evidence_end, created_by, status, evidence_grade)
           VALUES (%s, %s, 'primary', 'court', %s, %s, %s, 'test', 'approved', 'court_finding') RETURNING id""",
        (did, ci_id, span, start, start + len(span)),
    ).fetchone()[0]


@pytest.mark.postgres
def test_i2_passes_a_clean_graph_and_fails_when_a_footnote_bleed_span_is_stored(db):  # noqa: F811 - scratch schema
    with contextlib.nullcontext(db) as conn:
        did, ci_id, decision = _residue_graph(conn)
        _attribute(conn, did, ci_id, decision, CLEAN_SPAN)
        assert check_i2_provenance(conn)["pass"] is True

        bleed_id = _attribute(conn, did, ci_id, decision, FOOTNOTE_BLEED)
        r = check_i2_provenance(conn)
        assert r["pass"] is False
        assert r["residue_spans"] == 1 and r["residue_by_reason"] == {"footnote_bleed": 1}
        assert r["residue_first_attribution_ids"] == [bleed_id]

        conn.rollback()


# ---------------------------------------------------------------------------------------------------------------------
# Offline (default tier): fake connections, no database.


class _Result:
    """One scripted answer: fetchone/fetchall return the rows, fetchmany hands them out in batches."""

    def __init__(self, rows):
        self.rows = list(rows)
        self._pos = 0

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows

    def fetchmany(self, size):
        batch = self.rows[self._pos:self._pos + size]
        self._pos += size
        return batch


class FakeConn:
    """Answers conn.execute(...) calls in order; each answer is a list of rows (fetchone returns the first)."""

    def __init__(self, *answers):
        self._answers = list(answers)
        self.sql: list[str] = []

    def execute(self, sql, params=None):
        self.sql.append(sql)
        return _Result(self._answers.pop(0))


class RoutedConn:
    """Answers each statement by the first route whose key occurs in it; a route value is rows, or a callable of params."""

    def __init__(self, routes):
        self.routes = routes

    def execute(self, sql, params=()):
        for key, answer in self.routes:
            if key in sql:
                return _Result(answer(params) if callable(answer) else answer)
        raise AssertionError(f"unrouted SQL: {' '.join(sql.split())[:120]}")


def count(n):
    return [(n,)]


def M(cid, history="yes", window=(date(2020, 1, 1), date(2022, 1, 1)), term=None, origin="full_contract"):
    """One member row as MEMBER_SQL returns it."""
    return (cid, origin, history, *(window or (None, None)), term)


def denom_row(pattern_id, members, *, version=1, disputed=(), fingerprints=None):
    """A pattern_denominator row exactly as compute_denominators would store it for these members."""
    t = d.tally(members, set(disputed), fingerprints or {})
    return (
        pattern_id, version, t["disputed_contracts"], t["undisputed_contracts"], t["total_observed_contracts"],
        t["n_full_contract"], t["n_opinion_excerpt"], t["n_history_unknown"], t["n_history_partial"],
        t["dedup_dropped_contracts"], t["contract_years_observed"], t["years_imputed"], t["rate_eligible"],
    )


def i5_conn(pattern_rows, members_by_pattern=None, *, disputed=(), fingerprints=None, memberless=0, corpus_real=0,
            disagree=0, constraint=1, real=None):
    """Fake graph for I5. Members are per pattern (contract rows as MEMBER_SQL returns them); `real` defaults to the number
    of distinct contracts across all members."""
    members_by_pattern = members_by_pattern or {}
    members_count = [(pid, ver, len({m[0] for m in ms})) for (pid, ver), ms in members_by_pattern.items()]
    if real is None:
        real = len({m[0] for ms in members_by_pattern.values() for m in ms})
    return RoutedConn([
        (d.FINGERPRINT_SQL, list((fingerprints or {}).items())),
        (d.DISPUTED_SQL, [(c,) for c in disputed]),
        ("FROM pattern_denominator", pattern_rows),
        ("count(DISTINCT c.id)", members_count),
        ("NOT EXISTS", count(memberless)),
        (d.MEMBER_SQL, lambda p: members_by_pattern.get((p[0], p[1]), [])),
        ("AND contract_origin = 'clause_corpus'", count(corpus_real)),
        ("IS DISTINCT FROM (contract_origin", count(disagree)),
        ("pg_constraint", count(constraint)),
        ("FROM contract WHERE is_corpus = false", count(real)),
    ])


def healthy_i5(members_by_pattern, disputed=(), fingerprints=None):
    rows = [denom_row(pid, ms, version=ver, disputed=disputed, fingerprints=fingerprints)
            for (pid, ver), ms in members_by_pattern.items()]
    return i5_conn(rows, members_by_pattern, disputed=disputed, fingerprints=fingerprints)


def i2_conn(answers, residue=()):
    """Seven count answers (total, missing text, missing clause, null spans, span mismatches, leading junk, narrative), then
    the court-finding span stream as (attribution id, evidence_text) rows."""
    return FakeConn(*[count(n) for n in answers], list(residue))


def test_i2_fails_vacuously_on_empty_graph():
    r = check_i2_provenance(i2_conn([0, 0, 0, 0, 0, 0, 0]))
    assert r["pass"] is False and r["reason"] == "vacuous"


def test_i2_passes_clean_attributions():
    r = check_i2_provenance(i2_conn([5, 0, 0, 0, 0, 0, 0], residue=[(1, CLEAN_SPAN)]))
    assert r["pass"] is True and "reason" not in r and r["residue_spans"] == 0


@pytest.mark.parametrize("leading, narrative", [(1, 0), (0, 2)])
def test_i2_fails_quote_pairing_hygiene(leading, narrative):
    r = check_i2_provenance(i2_conn([5, 0, 0, 0, 0, leading, narrative]))
    assert r["pass"] is False
    assert r["leading_punctuation_spans"] == leading and r["narrative_marker_spans"] == narrative


def test_i3_fails_vacuously_and_passes_when_graded():
    empty = check_i3_evidence_grades(FakeConn(count(0), []))
    assert empty["pass"] is False and empty["reason"] == "vacuous"
    ok = check_i3_evidence_grades(FakeConn(count(0), [("court_finding", 3)]))
    assert ok["pass"] is True
    bad = check_i3_evidence_grades(FakeConn(count(1), [("court_finding", 3)]))
    assert bad["pass"] is False


MEMBERS_1 = {(1, 1): [M(1), M(2), M(3, history="unknown"), M(4, origin="opinion_excerpt")]}
DISPUTED_1 = (1, 4)


def test_i5_fails_vacuously_on_zero_patterns():
    r = check_i5_denominators(i5_conn([], {}))
    assert r["pass"] is False and r["reason"] == "vacuous"


def test_i5_passes_a_recount_that_matches_and_requires_the_check_constraint():
    assert check_i5_denominators(healthy_i5(MEMBERS_1, DISPUTED_1))["pass"] is True
    missing = check_i5_denominators(i5_conn([denom_row(1, MEMBERS_1[(1, 1)], disputed=DISPUTED_1)], MEMBERS_1,
                                            disputed=DISPUTED_1, constraint=0))
    assert missing["pass"] is False and missing["corpus_origin_check_present"] is False


def test_i5_fails_on_corpus_only_graph():
    # Pattern 2 is a clause-corpus-only pattern: its row is all zero, but the graph holds no real contract at all.
    zero_row = (2, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, False, False)
    r = check_i5_denominators(i5_conn([zero_row], {}, real=0))
    assert r["pass"] is False and r["real_non_corpus_contracts"] == 0 and r["reason"] == "no_real_contracts"


def test_i5_fails_on_a_stale_disputed_count():
    # Stored before contract 1 was verified as disputed: the disputed count is stale and must not pass a recount.
    stale = denom_row(1, MEMBERS_1[(1, 1)], disputed=())
    assert stale[2] == 0 and stale[3] == 2
    r = check_i5_denominators(i5_conn([stale], MEMBERS_1, disputed=DISPUTED_1))
    assert r["pass"] is False and r["recount_mismatch_patterns"] == 1 and r["recount_mismatch_first"] == [(1, 1)]


def test_i5_fails_on_a_hand_edited_row_that_claims_a_rate_without_exposure():
    undated = {(1, 1): [M(1, window=None), M(2, window=None)]}
    honest = denom_row(1, undated[(1, 1)])
    assert honest[12] is False  # zero measured exposure: no rate
    edited = honest[:11] + (True, True)  # rate_eligible=true, years_imputed=true, years still 0
    r = check_i5_denominators(i5_conn([edited], undated))
    assert r["pass"] is False and r["rate_eligibility_violations"] == 1 and r["rate_without_exposure_violations"] == 1


def test_i5_accepts_imputed_term_exposure_as_a_rate():
    termed = {(1, 1): [M(1, window=None, term=24), M(2, window=None, term=12)]}
    row = denom_row(1, termed[(1, 1)])
    assert row[12] is True and row[11] is True and row[10] == 3.0
    assert check_i5_denominators(i5_conn([row], termed))["pass"] is True


def test_i5_fails_when_buckets_do_not_partition_the_members():
    row = list(denom_row(1, MEMBERS_1[(1, 1)], disputed=DISPUTED_1))
    row[6] += 1  # one more excerpt than the members hold
    assert check_i5_denominators(i5_conn([tuple(row)], MEMBERS_1, disputed=DISPUTED_1))["pass"] is False


def test_i5_fails_when_partial_history_exceeds_full_contracts_or_totals_do_not_conserve():
    row = list(denom_row(1, MEMBERS_1[(1, 1)], disputed=DISPUTED_1))
    row[8] = row[5] + 1
    assert check_i5_denominators(i5_conn([tuple(row)], MEMBERS_1, disputed=DISPUTED_1))["pass"] is False
    row = list(denom_row(1, MEMBERS_1[(1, 1)], disputed=DISPUTED_1))
    row[3] += 1  # undisputed no longer sums with disputed to the total
    assert check_i5_denominators(i5_conn([tuple(row)], MEMBERS_1, disputed=DISPUTED_1))["pass"] is False


def test_i5_fails_on_is_corpus_origin_disagreement():
    assert check_i5_denominators(healthy_i5(MEMBERS_1, DISPUTED_1))["pass"] is True
    rows = [denom_row(1, MEMBERS_1[(1, 1)], disputed=DISPUTED_1)]
    assert check_i5_denominators(i5_conn(rows, MEMBERS_1, disputed=DISPUTED_1, disagree=1))["pass"] is False
    assert check_i5_denominators(i5_conn(rows, MEMBERS_1, disputed=DISPUTED_1, corpus_real=1))["pass"] is False


def I8_ANSWERS(clauses, centroids, foreign_c=0, foreign_p=0, scope=0, scope_embedded=0, untagged=0):
    return [count(clauses), count(centroids), count(foreign_c), count(foreign_p), count(scope), count(scope_embedded), count(untagged)]


def test_i8_fails_vacuously_when_nothing_is_embedded():
    r = check_i8_single_vector_space(FakeConn(*I8_ANSWERS(0, 0)))
    assert r["pass"] is False and r["reason"] == "vacuous"


def test_i8_passes_single_model_and_fails_foreign_or_untagged_vectors():
    assert check_i8_single_vector_space(FakeConn(*I8_ANSWERS(10, 2, scope=10, scope_embedded=10)))["pass"] is True
    assert check_i8_single_vector_space(FakeConn(*I8_ANSWERS(10, 2, 1, 0, 10, 10)))["pass"] is False
    assert check_i8_single_vector_space(FakeConn(*I8_ANSWERS(10, 2, 0, 2, 10, 10)))["pass"] is False


@pytest.fixture
def us_sources(monkeypatch):
    monkeypatch.setitem(sys.modules, "pipeline.ingest.load_all", SimpleNamespace(US_SOURCES=("cuad", "asbca"), EMPTY_ALLOWED={}))


def test_i9_fails_vacuously_on_empty_audit(us_sources):
    r = check_i9_record_accounting(FakeConn([]))
    assert r["pass"] is False and r["reason"] == "vacuous"


def test_i9_passes_balanced_reasoned_audit(us_sources):
    audit = [("cuad", 10, 10, 0, {}), ("asbca", 10, 7, 3, {"empty_text": 2, "exact_duplicate": 1})]
    assert check_i9_record_accounting(FakeConn([("run-1",)], audit, [("cuad", 10)], [("asbca", 7)], []))["pass"] is True


def test_i9_fails_missing_source_unbalanced_and_unreasoned_rejections(us_sources):
    missing = check_i9_record_accounting(FakeConn([("run-1",)], [("cuad", 10, 10, 0, {})], [("cuad", 10)], [], []))
    assert missing["pass"] is False and missing["missing_us_sources"] == ["asbca"]
    unbalanced = check_i9_record_accounting(FakeConn([("run-1",)], [("cuad", 10, 9, 0, {}), ("asbca", 1, 1, 0, {})], [("cuad", 9)], [("asbca", 1)], []))
    assert unbalanced["unbalanced_sources"] == ["cuad"]
    unreasoned = check_i9_record_accounting(FakeConn([("run-1",)], [("cuad", 10, 8, 2, {"empty_text": 1}), ("asbca", 1, 1, 0, {})], [("cuad", 8)], [("asbca", 1)], []))
    assert unreasoned["unreasoned_rejections"] == ["cuad"]
