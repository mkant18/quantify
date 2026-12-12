"""Offline tests for the Supabase export: dry-run default, explicit-go gating, size budget, migration coverage."""
from __future__ import annotations

import re

import pytest

from pipeline.db import export_supabase as ex


class SrcConn:
    """Fake source database: every copy select is 10 rows of 1000 bytes; tables are twice their heap size with indexes."""

    def __init__(self, row_bytes=1000, excluded=7):
        self.row_bytes, self.excluded = row_bytes, excluded

    def execute(self, sql, params=None):
        if "pg_total_relation_size" in sql:
            row = (2000, 1000)
        elif "sum(pg_column_size" in sql:
            row = (10, 10 * self.row_bytes)
        elif "count(*) FROM dispute d WHERE NOT" in sql:
            row = (self.excluded,)
        elif "FILTER (WHERE d.id IN" in sql:
            row = (3, 5)
        else:
            raise AssertionError(sql)
        return type("C", (), {"fetchone": lambda s: row})()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def connections(monkeypatch):
    urls = []

    def fake_connect(url, **kw):
        urls.append(url)
        return SrcConn()

    monkeypatch.setattr(ex.psycopg, "connect", fake_connect)
    monkeypatch.setattr(ex, "register_vector", lambda conn: None)
    return urls


def test_plan_export_sizes_every_table_and_excludes_fjc():
    plan = ex.plan_export(SrcConn())
    assert set(plan["tables"]) == {spec[0] for spec in ex.COPY_SPECS}
    assert plan["tables"]["dispute"] == {"rows": 10, "row_bytes": 10_000, "index_ratio": 2.0, "estimated_bytes": 20_000}
    assert plan["total_estimated_bytes"] == 20_000 * len(ex.COPY_SPECS)
    assert plan["excluded_fjc_disputes"] == 7
    assert plan["disputes_with_full_text"] == 3 and plan["disputes_metadata_and_url_only"] == 5
    assert plan["within_budget"] is True
    assert {"0001_init.sql", "0013_unified_graph_invariants.sql", "0014_denominator_partial_history.sql"} <= set(plan["migrations"])


def test_plan_export_flags_over_budget():
    huge = SrcConn(row_bytes=ex.MAX_EXPORT_BYTES)
    assert ex.plan_export(huge)["within_budget"] is False


def test_dispute_filter_excludes_fjc_rows_but_keeps_attributed_ones():
    assert "fjc_idb" in ex.DISPUTE_FILTER and "'D:%'" in ex.DISPUTE_FILTER
    assert "SELECT dispute_id FROM attribution" in ex.DISPUTE_FILTER
    assert ex.COPY_SPECS[[s[0] for s in ex.COPY_SPECS].index("dispute")][1].count(ex.DISPUTE_FILTER) == 1


def test_full_text_travels_only_for_disputes_graph_evidence_points_into():
    select = ex.COPY_SPECS[[s[0] for s in ex.COPY_SPECS].index("dispute")][1]
    assert f"CASE WHEN d.id IN ({ex.TEXT_KEPT_DISPUTE_IDS}) THEN d.decision_text END" in select
    exported = {s[0] for s in ex.COPY_SPECS}
    for table in ("attribution", "dispute_contract"):
        assert f"SELECT dispute_id FROM {table}" in ex.TEXT_KEPT_DISPUTE_IDS
    # Text is kept only for evidence that is itself exported: every table the rule reads must travel too.
    assert set(re.findall(r"FROM (\w+)", ex.TEXT_KEPT_DISPUTE_IDS)) <= exported
    assert "n_history_partial" in ex.COPY_SPECS[[s[0] for s in ex.COPY_SPECS].index("pattern_denominator")][1]
    assert {"embed_cache", "defect_feedback"} <= set(ex.RLS_TABLES)


def test_check_migrations_cover_requires_0001_through_0014():
    names = [f"{n:04d}_x.sql" for n in range(1, 15)]
    ex.check_migrations_cover(names)
    with pytest.raises(SystemExit, match="14"):
        ex.check_migrations_cover(names[:-1])


def test_default_is_dry_run_and_never_connects_to_the_destination(connections, capsys):
    ex.main(["--source", "postgresql://src", "--target", "postgresql://hosted"])
    assert connections == ["postgresql://src"]
    assert '"within_budget": true' in capsys.readouterr().out


def test_explicit_dry_run_flag_never_connects_to_the_destination(connections):
    ex.main(["--dry-run", "--source", "postgresql://src", "--target", "postgresql://hosted"])
    assert connections == ["postgresql://src"]


def test_execute_without_explicit_go_is_refused_before_any_connection(connections):
    with pytest.raises(SystemExit, match="explicit-go"):
        ex.main(["--execute", "--source", "postgresql://src", "--target", "postgresql://hosted"])
    assert connections == []


def test_go_flag_alone_stays_a_dry_run(connections):
    ex.main(["--i-have-explicit-go", "--source", "postgresql://src", "--target", "postgresql://hosted"])
    assert connections == ["postgresql://src"]


def test_dry_run_and_execute_are_mutually_exclusive(connections):
    with pytest.raises(SystemExit):
        ex.main(["--dry-run", "--execute", "--i-have-explicit-go"])
    assert connections == []
