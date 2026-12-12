"""Offline tests for the Supabase export: dry-run default, explicit-go gating, size budget, migration coverage,
same-database guard, no .env fallback, destination preflight, and (postgres tier) the real copy against two scratch DBs."""
from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict, make_conninfo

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


@pytest.fixture
def migrate_calls(monkeypatch):
    """Record what main() would hand to migrate_data, without connecting anywhere."""
    calls = []
    monkeypatch.setattr(ex, "migrate_data", lambda src, dst: calls.append((src, dst)) or {})
    return calls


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
    for table in ("attribution", "dispute_contract", "contract_litigation_evidence", "analogous_litigation_evidence"):
        assert f"SELECT dispute_id FROM {table}" in ex.TEXT_KEPT_DISPUTE_IDS
    # Text is kept only for evidence that is itself exported: every table the rule reads must travel too.
    assert set(re.findall(r"FROM (\w+)", ex.TEXT_KEPT_DISPUTE_IDS)) <= exported
    assert "n_history_partial" in ex.COPY_SPECS[[s[0] for s in ex.COPY_SPECS].index("pattern_denominator")][1]
    assert {"embed_cache", "defect_feedback"} <= set(ex.RLS_TABLES)


def test_litigation_disputes_are_copied_even_outside_the_fjc_filter():
    # A dispute that contract_litigation_evidence points into must exist on the destination for its FK to hold.
    assert "SELECT dispute_id FROM contract_litigation_evidence" in ex.DISPUTE_FILTER
    assert "SELECT dispute_id FROM analogous_litigation_evidence" in ex.DISPUTE_FILTER


def test_litigation_research_and_evidence_tables_travel_in_fk_order():
    order = [spec[0] for spec in ex.COPY_SPECS]
    parents = {
        "contract_relation": {"contract"},
        "contract_litigation_research": {"contract"},
        "flag": {"estimate", "clause_pattern"},
        "clause_instance": {"contract"},
        "contract_litigation_evidence": {"contract", "dispute"},
        "analogous_litigation_evidence": {"dispute", "clause_instance"},
        "dispute_contract": {"dispute", "contract"},
    }
    for table, required in parents.items():
        assert table in order, table
        assert all(order.index(p) < order.index(table) for p in required), table
    for table in ("contract_litigation_research", "contract_litigation_evidence", "analogous_litigation_evidence", "contract_relation", "flag"):
        assert table in ex.RESTORED_TABLES and table in ex.RLS_TABLES
    assert "flag" in ex.SEQUENCE_TABLES


def test_research_record_column_is_serialised_as_json():
    spec = dict((s[0], s) for s in ex.COPY_SPECS)
    assert spec["contract_litigation_research"][3] == (3,)
    assert spec["contract_litigation_evidence"][3] == (3, 4)
    assert spec["analogous_litigation_evidence"][3] == (2, 3)


def test_clause_instance_copy_includes_clauses_analogous_evidence_points_at():
    select = dict((s[0], s[1]) for s in ex.COPY_SPECS)["clause_instance"]
    assert "SELECT clause_id FROM analogous_litigation_evidence" in select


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


# ---- same-database guard (no connection is ever opened) ----

@pytest.mark.parametrize(
    "a, b",
    [
        ("postgresql://quantify:quantify@127.0.0.1:5432/quantify", "postgresql://quantify:quantify@127.0.0.1:5432/quantify"),
        ("postgresql://quantify:quantify@localhost/quantify", "postgresql://quantify:quantify@127.0.0.1:5432/quantify"),
        ("postgresql://quantify@LOCALHOST:5432/quantify?sslmode=disable", "host=127.0.0.1 port=5432 dbname=quantify"),
    ],
)
def test_same_database_is_detected_across_spellings(a, b):
    assert ex.same_database(a, b) is True


def test_different_databases_are_not_the_same():
    base = "postgresql://quantify:quantify@127.0.0.1:5432/"
    assert ex.same_database(base + "quantify", base + "quantify_acct_test") is False
    assert ex.same_database(base + "quantify", "postgresql://quantify:quantify@db.example.com:5432/quantify") is False
    assert ex.same_database(base + "quantify", "postgresql://quantify:quantify@127.0.0.1:6543/quantify") is False


def test_export_refuses_source_equal_to_target_before_connecting(connections):
    same = "postgresql://quantify:quantify@127.0.0.1:5432/quantify"
    with pytest.raises(SystemExit, match="same database"):
        ex.main(["--execute", "--i-have-explicit-go", "--source", same, "--target", same])
    with pytest.raises(SystemExit, match="same database"):
        ex.migrate_data(same, "postgresql://localhost:5432/quantify")
    assert connections == []


# ---- no .env fallback: the destination is --target or SUPABASE_POOLER_URL only ----

def test_no_env_file_fallback_for_the_target(monkeypatch, connections, migrate_calls):
    monkeypatch.delenv("SUPABASE_POOLER_URL", raising=False)
    with tempfile.TemporaryDirectory() as d:
        Path(d, ".env.supabase").write_text("SUPABASE_POOLER_URL=postgresql://hosted.example:5432/postgres\n", encoding="utf-8")
        monkeypatch.chdir(d)
        with pytest.raises(SystemExit, match="SUPABASE_POOLER_URL via Doppler"):
            ex.main(["--execute", "--i-have-explicit-go", "--source", "postgresql://src/quantify"])
    assert migrate_calls == [] and connections == []


def test_target_comes_from_supabase_pooler_url_env_and_moves_to_session_port(monkeypatch, migrate_calls):
    monkeypatch.setenv("SUPABASE_POOLER_URL", "postgresql://hosted.example:6543/postgres")
    ex.main(["--execute", "--i-have-explicit-go", "--source", "postgresql://src/quantify"])
    assert migrate_calls == [("postgresql://src/quantify", "postgresql://hosted.example:5432/postgres")]


def test_explicit_target_overrides_env(monkeypatch, migrate_calls):
    monkeypatch.setenv("SUPABASE_POOLER_URL", "postgresql://from-env.example:5432/postgres")
    ex.main(["--execute", "--i-have-explicit-go", "--source", "postgresql://src/quantify", "--target", "postgresql://flag.example:5432/postgres"])
    assert migrate_calls == [("postgresql://src/quantify", "postgresql://flag.example:5432/postgres")]


# ---- destination preflight (pure: a fake destination reporting FK edges and row counts) ----

class _Rows:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0]


class FakeDst:
    def __init__(self, edges, counts=None):
        self.edges, self.counts = edges, counts or {}

    def execute(self, sql, params=None):
        if "pg_constraint" in sql:
            return _Rows(self.edges)
        table = re.search(r'FROM "(.+?)"', sql).group(1)
        return _Rows([(self.counts.get(table, 0),)])


def test_preflight_refuses_when_defect_feedback_has_rows():
    dst = FakeDst(edges=[("clause_instance", "defect_feedback")], counts={"defect_feedback": 4})
    with pytest.raises(SystemExit, match=r"defect_feedback \(4 rows\)") as err:
        ex.preflight_destination(dst)
    assert "refuses to destroy" in str(err.value)


def test_preflight_passes_when_defect_feedback_is_empty():
    dst = FakeDst(edges=[("clause_instance", "defect_feedback")], counts={"defect_feedback": 0})
    assert ex.preflight_destination(dst) == ["defect_feedback"]


def test_preflight_follows_foreign_keys_transitively():
    dst = FakeDst(
        edges=[("clause_instance", "defect_feedback"), ("defect_feedback", "audit_note")],
        counts={"audit_note": 1},
    )
    with pytest.raises(SystemExit, match="audit_note"):
        ex.preflight_destination(dst)


def test_preflight_never_refuses_for_tables_the_export_restores_or_unrelated_tables():
    dst = FakeDst(
        edges=[("contract", "contract_litigation_research"), ("unrelated_parent", "unrelated_child")],
        counts={"contract_litigation_research": 509, "unrelated_child": 9},
    )
    assert ex.preflight_destination(dst) == []


def test_reachable_from_is_the_cascade_closure():
    edges = [("a", "b"), ("b", "c"), ("x", "y")]
    assert ex.reachable_from(edges, ("a",)) == {"a", "b", "c"}


# ---- postgres tier: two scratch databases named by env, created and reset by the fixture ----

SRC_DSN_ENV = "QUANTIFY_TEST_EXPORT_SRC_DSN"
DST_DSN_ENV = "QUANTIFY_TEST_EXPORT_DST_DSN"


def _assert_scratch_loopback(dsn: str) -> None:
    host, _port, dbname = ex._db_identity(dsn)
    if host != "localhost" or "scratch" not in dbname:
        pytest.fail(f"export tests only run against loopback scratch databases (name contains 'scratch'); got {dbname!r} on {host!r}")


@pytest.fixture
def export_dbs():
    src_dsn, dst_dsn = os.getenv(SRC_DSN_ENV), os.getenv(DST_DSN_ENV)
    if not (src_dsn and dst_dsn):
        pytest.skip(f"set {SRC_DSN_ENV} and {DST_DSN_ENV} to two scratch loopback databases")
    for dsn in (src_dsn, dst_dsn):
        _assert_scratch_loopback(dsn)
    assert not ex.same_database(src_dsn, dst_dsn)
    for dsn in (src_dsn, dst_dsn):
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
            conn.execute("CREATE SCHEMA public")
    yield src_dsn, dst_dsn


def _seed_source(src_dsn: str) -> None:
    with psycopg.connect(src_dsn) as src:
        ex.apply_migrations(src)
        sid = src.execute("INSERT INTO source (kind, ref) VALUES ('cuad', 'test://export/1') RETURNING id").fetchone()[0]
        c1 = src.execute(
            "INSERT INTO contract (source_id, external_id, title) VALUES (%s, 'c-1', 'C1') RETURNING id", (sid,)
        ).fetchone()[0]
        c2 = src.execute(
            "INSERT INTO contract (source_id, external_id, title) VALUES (%s, 'c-2', 'C2') RETURNING id", (sid,)
        ).fetchone()[0]
        k1 = src.execute(
            "INSERT INTO clause_instance (contract_id, position, text, text_hash) VALUES (%s, 0, 'Cap.', 'h1') RETURNING id",
            (c1,),
        ).fetchone()[0]
        d1 = src.execute(
            "INSERT INTO dispute (source_id, forum, docket, decision_text) VALUES (%s, 'ASBCA', 'T-1', 'FULL TEXT ONE') RETURNING id",
            (sid,),
        ).fetchone()[0]
        src.execute(
            "INSERT INTO dispute (source_id, forum, docket, decision_text) VALUES (%s, 'ASBCA', 'T-2', 'UNLINKED TEXT')",
            (sid,),
        )
        src.execute(
            "INSERT INTO contract_litigation_evidence (contract_id, dispute_id, run_id, record, verification) VALUES (%s, %s, 'run-1', '{}', '{}')",
            (c1, d1),
        )
        src.execute(
            "INSERT INTO analogous_litigation_evidence (dispute_id, clause_id, record, verification) VALUES (%s, %s, '{}', '{}')",
            (d1, k1),
        )
        src.execute(
            "INSERT INTO contract_litigation_research (run_id, contract_id, status, record) VALUES ('run-1', %s, 'verified_match', '{}')",
            (c1,),
        )
        src.execute(
            "INSERT INTO contract_litigation_research (run_id, contract_id, status, record) VALUES ('run-1', %s, 'no_public_match_found', '{}')",
            (c2,),
        )
        src.execute("INSERT INTO contract_relation (from_contract_id, to_contract_id, relation) VALUES (%s, %s, 'amends')", (c1, c2))


WATCHED = ("contract_litigation_research", "contract_litigation_evidence", "analogous_litigation_evidence", "contract_relation", "dispute", "flag")


def _destination_counts(dst_dsn: str) -> dict[str, int]:
    with psycopg.connect(dst_dsn) as dst:
        return {t: dst.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in WATCHED}


@pytest.mark.postgres
def test_litigation_tables_are_copied_and_survive_a_second_run(export_dbs):
    src_dsn, dst_dsn = export_dbs
    _seed_source(src_dsn)
    ex.migrate_data(src_dsn, dst_dsn)
    first = _destination_counts(dst_dsn)
    assert first["contract_litigation_research"] == 2
    assert first["contract_litigation_evidence"] == 1
    assert first["analogous_litigation_evidence"] == 1
    assert first["contract_relation"] == 1
    assert first["dispute"] == 2  # both are non-FJC, so both are copied as metadata

    with psycopg.connect(dst_dsn) as dst:
        text = dict(dst.execute("SELECT docket, decision_text FROM dispute").fetchall())
    # The litigation-linked dispute keeps its decision text; the unlinked one keeps metadata and URL only.
    assert text == {"T-1": "FULL TEXT ONE", "T-2": None}

    ex.migrate_data(src_dsn, dst_dsn)
    assert _destination_counts(dst_dsn) == first


@pytest.mark.postgres
def test_preflight_refuses_defect_feedback_rows_and_leaves_destination_untouched(export_dbs):
    src_dsn, dst_dsn = export_dbs
    _seed_source(src_dsn)
    ex.migrate_data(src_dsn, dst_dsn)
    before = _destination_counts(dst_dsn)
    with psycopg.connect(dst_dsn) as dst:
        dst.execute(
            "INSERT INTO defect_feedback (rule_id, verdict_before, verdict_after, reviewer) VALUES ('r1', 'accepted', 'accepted', 'tester')"
        )
        dst.commit()

    with pytest.raises(SystemExit, match=r"defect_feedback \(1 rows\)"):
        ex.migrate_data(src_dsn, dst_dsn)

    assert _destination_counts(dst_dsn) == before
    with psycopg.connect(dst_dsn) as dst:
        assert dst.execute("SELECT count(*) FROM defect_feedback").fetchone()[0] == 1


@pytest.mark.postgres
def test_preflight_passes_on_empty_defect_feedback(export_dbs):
    src_dsn, dst_dsn = export_dbs
    _seed_source(src_dsn)
    ex.migrate_data(src_dsn, dst_dsn)
    with psycopg.connect(dst_dsn) as dst:
        assert ex.preflight_destination(dst) == ["defect_feedback"]


@pytest.mark.postgres
def test_setval_on_empty_table_gives_next_id_one(export_dbs):
    src_dsn, dst_dsn = export_dbs
    _seed_source(src_dsn)  # flag is empty in the source
    ex.migrate_data(src_dsn, dst_dsn)
    with psycopg.connect(dst_dsn) as dst:
        assert dst.execute("SELECT nextval(pg_get_serial_sequence('flag', 'id'))").fetchone()[0] == 1
        max_contract = dst.execute("SELECT max(id) FROM contract").fetchone()[0]
        assert dst.execute("SELECT nextval(pg_get_serial_sequence('contract', 'id'))").fetchone()[0] == max_contract + 1


# ---- a non-owner login (the hosted migration login) can load data once the owner has run the DDL ----

SCRATCH_ROLE = "quantify_scratch_migrator"


def _as_role(dsn: str, role: str, password: str) -> str:
    info = conninfo_to_dict(dsn)
    info.update(user=role, password=password)
    return make_conninfo(**info)


@pytest.fixture
def non_owner_dst(export_dbs):
    """The destination as a login with the hosted migration grants: data privileges and BYPASSRLS, no ownership."""
    src_dsn, dst_dsn = export_dbs
    _seed_source(src_dsn)
    ex.migrate_data(src_dsn, dst_dsn)  # the owner runs migrations and enables RLS
    with psycopg.connect(dst_dsn, autocommit=True) as dst:
        if dst.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (SCRATCH_ROLE,)).fetchone():
            dst.execute(f"DROP OWNED BY {SCRATCH_ROLE}")
            dst.execute(f"DROP ROLE {SCRATCH_ROLE}")
        dst.execute(f"CREATE ROLE {SCRATCH_ROLE} LOGIN BYPASSRLS NOINHERIT PASSWORD 'scratch'")
        dbname = dst.execute("SELECT current_database()").fetchone()[0]
        dst.execute(f'GRANT CONNECT ON DATABASE "{dbname}" TO {SCRATCH_ROLE}')
        dst.execute(f"GRANT USAGE ON SCHEMA public TO {SCRATCH_ROLE}")
        dst.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA public TO {SCRATCH_ROLE}")
        dst.execute(f"GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO {SCRATCH_ROLE}")
    yield src_dsn, dst_dsn, _as_role(dst_dsn, SCRATCH_ROLE, "scratch")
    with psycopg.connect(dst_dsn, autocommit=True) as dst:
        dst.execute(f"DROP OWNED BY {SCRATCH_ROLE}")
        dst.execute(f"DROP ROLE {SCRATCH_ROLE}")


@pytest.mark.postgres
def test_non_owner_login_reloads_data_once_owner_ran_the_ddl(non_owner_dst):
    src_dsn, dst_dsn, login_dsn = non_owner_dst
    before = _destination_counts(dst_dsn)
    ex.migrate_data(src_dsn, login_dsn)
    assert _destination_counts(dst_dsn) == before
    with psycopg.connect(dst_dsn) as dst:
        exposed = dst.execute(
            "SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r' AND NOT relrowsecurity"
        ).fetchall()
    assert exposed == []


@pytest.mark.postgres
def test_non_owner_login_fails_closed_when_a_table_still_lacks_rls(non_owner_dst):
    src_dsn, dst_dsn, login_dsn = non_owner_dst
    before = _destination_counts(dst_dsn)
    with psycopg.connect(dst_dsn, autocommit=True) as dst:
        dst.execute("ALTER TABLE flag DISABLE ROW LEVEL SECURITY")
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="must be owner of table flag"):
        ex.migrate_data(src_dsn, login_dsn)
    # The whole load is one transaction: nothing was truncated or half-copied.
    assert _destination_counts(dst_dsn) == before


@pytest.mark.postgres
def test_every_restored_table_with_a_sequence_is_reset_by_setval(export_dbs):
    _src_dsn, dst_dsn = export_dbs
    with psycopg.connect(dst_dsn) as dst:
        ex.apply_migrations(dst)
        owners = {
            r[0]
            for r in dst.execute(
                """SELECT t.relname FROM pg_depend d
                   JOIN pg_class s ON s.oid = d.objid AND s.relkind = 'S'
                   JOIN pg_class t ON t.oid = d.refobjid
                   WHERE t.relnamespace = 'public'::regnamespace AND d.deptype IN ('a', 'i')"""
            ).fetchall()
        }
    # TRUNCATE runs without RESTART IDENTITY (a non-owner cannot restart sequences), so setval must cover them all.
    assert owners & set(ex.RESTORED_TABLES) <= set(ex.SEQUENCE_TABLES)
