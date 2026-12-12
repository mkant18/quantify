"""Environment guard (contract C0) and the 0013 migration's shape (contract C1); offline."""
import re
from pathlib import Path

import pytest

from pipeline.config import resolve_data_dir
from pipeline.ingest.migrate import MIGRATIONS

WIN = "M:/Quantify/data"


def test_windows_path_on_posix_falls_back_when_repo_has_raw(tmp_path, caplog):
    (tmp_path / "data" / "raw").mkdir(parents=True)
    with caplog.at_level("WARNING"):
        assert resolve_data_dir(WIN, repo_root=tmp_path, is_posix=True) == tmp_path / "data"
    assert "QUANTIFY_DATA_DIR" in caplog.text


@pytest.mark.parametrize("value", [WIN, "C:\\data", "d:/x"])
def test_windows_path_on_posix_without_raw_raises(tmp_path, value):
    with pytest.raises(RuntimeError, match="QUANTIFY_DATA_DIR"):
        resolve_data_dir(value, repo_root=tmp_path, is_posix=True)


def test_posix_absolute_path_is_unchanged(tmp_path):
    assert resolve_data_dir("/srv/quantify", repo_root=tmp_path, is_posix=True) == Path("/srv/quantify")


@pytest.mark.parametrize("value", [None, ""])
def test_unset_defaults_to_repo_data(tmp_path, value):
    assert resolve_data_dir(value, repo_root=tmp_path, is_posix=True) == tmp_path / "data"


def test_windows_path_is_left_alone_off_posix(tmp_path):
    assert resolve_data_dir(WIN, repo_root=tmp_path, is_posix=False) == Path(WIN)


def test_new_migration_prefixes_are_unique_four_digit_numbers():
    prefixes = [f.name.split("_", 1)[0] for f in MIGRATIONS.glob("*.sql") if f.name.split("_", 1)[0] > "0012"]
    assert "0013" in prefixes
    assert all(re.fullmatch(r"\d{4}", p) for p in prefixes)
    assert len(prefixes) == len(set(prefixes))


def test_0013_declares_every_contract_object():
    sql = (MIGRATIONS / "0013_unified_graph_invariants.sql").read_text(encoding="utf-8")
    names = [
        "attribution_idempotent_idx", "embed_model", "clause_instance_embed_model_idx", "clause_pattern_embed_model_idx",
        "contract_corpus_origin_check", "ingest_audit", "rejection_reasons", "n_full_contract", "n_opinion_excerpt",
        "n_history_unknown", "years_imputed", "rate_eligible", "docket_aliases", "embed_cache", "text_hash", "n_tokens",
    ]
    assert [n for n in names if n not in sql] == []
