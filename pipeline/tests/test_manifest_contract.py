"""Deterministic tests enforcing the ingest source contract, MANIFEST.md sync, and zero banned comments."""
from __future__ import annotations

from pathlib import Path

import pytest

from pipeline.ingest.base import (
    MANIFEST_PATH,
    SourceManifestSpec,
    discover_source_modules,
    scan_banned_comments,
    validate_manifest_contract,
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
