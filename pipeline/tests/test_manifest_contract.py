"""Deterministic tests enforcing the ingest source contract, MANIFEST.md sync, and zero banned comments."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from pipeline.ingest import load_all
from pipeline.ingest.base import (
    MANIFEST_PATH,
    SourceManifestSpec,
    discover_source_modules,
    load_source_spec,
    scan_banned_comments,
    validate_manifest_contract,
)
from pipeline.ingest.migrate import MIGRATIONS

EARLY_MIGRATIONS = (
    "0001_init.sql",
    "0002_dispute_text.sql",
    "0003_estimate_detail.sql",
    "0004_dispute_severity.sql",
    "0005_corpus_stats.sql",
    "0006_contract_litigation_research.sql",
    "0007_analogous_litigation.sql",
    "0008_spend_event.sql",
    "0009_run_trace.sql",
    "0010_litigation_evidence_rls.sql",
    "0011_spend_attempt.sql",
    "0012_defect_feedback.sql",
    "0012_graph_invariants.sql",
)


def test_source_manifest_spec_validation():
    spec = SourceManifestSpec(
        source_id="test_source",
        folder="test_source",
        licence_excerpt="CC BY 4.0",
        licence_url="https://creativecommons.org/licenses/by/4.0/",
        accessed_date="2026-12-11",
        commercial_status="pass",
        byte_budget_bytes=1024,
    )
    assert spec.source_id == "test_source"

    with pytest.raises(ValueError, match="source_id"):
        SourceManifestSpec(
            source_id="Bad-ID",
            folder="x",
            licence_excerpt="CC BY 4.0",
            licence_url="https://example.org",
            accessed_date="2026-12-11",
            commercial_status="pass",
            byte_budget_bytes=1024,
        )

    with pytest.raises(ValueError, match="licence_url"):
        SourceManifestSpec(
            source_id="ok_id",
            folder="x",
            licence_excerpt="CC BY 4.0",
            licence_url="ftp://example.org",
            accessed_date="2026-12-11",
            commercial_status="pass",
            byte_budget_bytes=1024,
        )

    with pytest.raises(ValueError, match="accessed_date"):
        SourceManifestSpec(
            source_id="ok_id",
            folder="x",
            licence_excerpt="CC BY 4.0",
            licence_url="https://example.org",
            accessed_date="2026/12/11",
            commercial_status="pass",
            byte_budget_bytes=1024,
        )


def test_every_source_module_documented_in_manifest():
    modules = discover_source_modules()
    assert len(modules) >= 10
    report = validate_manifest_contract(MANIFEST_PATH)
    assert report["missing_in_manifest"] == [], f"Undocumented source modules: {report['missing_in_manifest']}"
    assert report["banned_comments"] == [], f"Banned shortcut comments found: {report['banned_comments']}"
    assert report["ok"] is True


def test_banned_comment_scanner_catches_shortcuts(tmp_path: Path):
    bad = tmp_path / "bad_scraper.py"
    bad.write_text("# assume CC-BY\nx = 1\n# skip malformed rows silently\n", encoding="utf-8")
    hits = scan_banned_comments([tmp_path])
    assert len(hits) == 2

def test_migrations_through_0012_keep_their_exact_names():
    names = sorted(f.name for f in MIGRATIONS.glob("*.sql") if f.name.split("_", 1)[0] <= "0012")
    assert names == sorted(EARLY_MIGRATIONS)


def test_migrations_after_0012_have_unique_four_digit_prefixes():
    names = sorted(f.name for f in MIGRATIONS.glob("*.sql"))
    assert all(re.fullmatch(r"\d{4}_[a-z0-9_]+\.sql", n) for n in names)
    prefixes = [n.split("_", 1)[0] for n in names]
    later = [p for p in prefixes if p > "0012"]
    assert "0013" in later
    assert len(later) == len(set(later))
    assert sorted({p for p in prefixes if prefixes.count(p) > 1}) == ["0012"]


def test_every_source_module_declares_a_manifest_spec():
    modules = discover_source_modules()
    assert modules
    assert [m for m in modules if load_source_spec(m) is None] == []


def test_repo_manifest_contract_is_green():
    report = validate_manifest_contract()
    assert report["ok"] is True
    assert report["missing_spec"] == []
    assert report["missing_in_manifest"] == []


def test_uk_tna_spec_is_escalated():
    assert load_source_spec("uk_tna").commercial_status == "escalate"


def test_quarantined_sources_are_not_loaded_into_us():
    quarantined = []
    for module in discover_source_modules():
        spec = load_source_spec(module)
        if spec and spec.commercial_status == "noncommercial_quarantined" and (module in load_all.US_SOURCES or spec.source_id in load_all.US_SOURCES):
            quarantined.append(module)
    assert quarantined == []
