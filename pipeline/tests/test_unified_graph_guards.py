"""Offline guards for the unified graph rebuild: WSL data-dir fallback, Swiss date parsing, record accounting, load_all
source selection, and the hosted embedder pin with the offline-embedder refusal in patterns.build."""
from datetime import date
from pathlib import Path

import pytest

from pipeline import config
from pipeline.ingest import load_all
from pipeline.ingest.loaders.common import LoadResult, record_audit
from pipeline.ingest.loaders.expansion import SWISS_PLACEHOLDER_DATE, parse_date
from pipeline.link import patterns
from pipeline.link.build_patterns_offline import HashedNgramEmbedder
from pipeline.models import embed_gateway

WINDOWS_PATHS = ["M:/Coding_Projects/quantify/data", "C:\\x\\data"]


@pytest.mark.parametrize("value", WINDOWS_PATHS)
def test_windows_path_on_posix_falls_back_to_repo_data_when_raw_exists(tmp_path, value):
    (tmp_path / "data" / "raw").mkdir(parents=True)
    assert config.resolve_data_dir(value, repo_root=tmp_path, is_posix=True) == tmp_path / "data"


@pytest.mark.parametrize("value", WINDOWS_PATHS)
def test_windows_path_on_posix_raises_without_raw(tmp_path, value):
    with pytest.raises(RuntimeError, match="QUANTIFY_DATA_DIR"):
        config.resolve_data_dir(value, repo_root=tmp_path, is_posix=True)
    (tmp_path / "data").mkdir()
    with pytest.raises(RuntimeError, match="QUANTIFY_DATA_DIR"):
        config.resolve_data_dir(value, repo_root=tmp_path, is_posix=True)


def test_posix_path_is_passed_through_unchanged(tmp_path):
    value = "/home/micha/dev/quantify/data"
    assert config.resolve_data_dir(value, repo_root=tmp_path, is_posix=True) == Path(value)


def test_swiss_epoch_milliseconds_parse_to_the_decision_date():
    assert parse_date("998611200000") == date(2001, 8, 24)
    assert parse_date(998611200000) == date(2001, 8, 24)


def test_swiss_iso_date_passes_through():
    assert parse_date("2019-05-06", placeholder=SWISS_PLACEHOLDER_DATE) == date(2019, 5, 6)


@pytest.mark.parametrize("value", ["2025-01-01", "1735689600000"])
def test_swiss_crawl_year_placeholder_is_dropped(value):
    assert parse_date(value, placeholder=SWISS_PLACEHOLDER_DATE) is None


@pytest.mark.parametrize("value", ["998611200000", "1735689600000", "4102444800000", "99999999999999", "2019-05-06", "2300-01-01", "9999-12-31", "garbage", "", None])
def test_parsed_dates_never_exceed_2100(value):
    parsed = parse_date(value)
    assert parsed is None or parsed.year <= 2100


class FakeConn:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((" ".join(sql.split()), params))
        return self


class ForbiddenConn:
    def __getattr__(self, name):
        raise AssertionError(f"database touched via {name}")


def test_rejected_count_is_the_sum_of_reason_counts():
    assert LoadResult("x", 9, 4, {"empty_text": 2, "exact_duplicate": 3}).rejected_count == 5
    assert LoadResult("x", 3, 3).rejected_count == 0


def test_check_raises_when_loaded_and_rejected_do_not_sum_to_raw():
    with pytest.raises(ValueError, match="raw 9 != loaded 4 \\+ rejected 4"):
        LoadResult("x", 9, 4, {"empty_text": 2, "exact_duplicate": 2}).check()


def test_zero_count_reason_is_rejected():
    with pytest.raises(ValueError, match="invalid rejection reasons"):
        LoadResult("x", 2, 2, {"empty_text": 0}).check()


def test_record_audit_issues_one_upsert_with_the_result_values():
    conn = FakeConn()
    record_audit(conn, "run-7", LoadResult("icat", 4, 3, {"not_contract_clause": 1}))
    assert len(conn.calls) == 1
    sql, params = conn.calls[0]
    assert sql.startswith("INSERT INTO ingest_audit ") and "ON CONFLICT (run_id, source_kind) DO UPDATE" in sql
    assert params == ("run-7", "icat", 4, 3, 1, '{"not_contract_clause": 1}')


def test_us_sources_exclude_uk_and_swiss_and_include_cold_cases():
    assert "uk_tna" not in load_all.US_SOURCES
    assert "swiss_entscheidsuche" not in load_all.US_SOURCES
    assert "cold_cases" in load_all.US_SOURCES


def test_non_us_sources_are_quarantined_and_have_no_raw_data():
    from pipeline import config
    assert set(load_all.QUARANTINED_SOURCES) == {"uk_tna", "swiss_entscheidsuche", "icat"}
    assert not set(load_all.QUARANTINED_SOURCES) & (set(load_all.LOADERS) | set(load_all.US_SOURCES))
    assert all(not (config.RAW_DIR / kind).exists() for kind in load_all.QUARANTINED_SOURCES)


def test_hosted_embedder_is_pinned_to_qwen3_0_6b_at_1024_dims():
    assert embed_gateway.EMBED_MODEL == "alibaba/qwen3-embedding-0.6b"
    assert embed_gateway.EMBED_DIM == 1024
    assert embed_gateway.GatewayEmbedder(conn=None).name == embed_gateway.EMBED_MODEL


def test_patterns_build_refuses_an_offline_embedder_before_touching_the_database():
    with pytest.raises(ValueError, match="offline test tool"):
        patterns.build(ForbiddenConn(), HashedNgramEmbedder(), ["Governing Law"], 0.5, 1)
