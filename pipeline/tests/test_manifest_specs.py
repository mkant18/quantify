"""Manifest specs for the owned ingest sources, and the missing-spec gate of the source contract."""
from __future__ import annotations

import dataclasses
import importlib

import pytest

from pipeline.ingest import base
from pipeline.ingest.base import SourceManifestSpec, validate_manifest_contract

OWNED_MODULES = (
    "acord",
    "alea",
    "asbca",
    "cuad",
    "fjc_idb",
    "icat",
    "mleb",
    "uk_tna",
    "swiss_entscheidsuche",
)


def _module_spec(module_name: str) -> SourceManifestSpec:
    return importlib.import_module(f"pipeline.ingest.sources.{module_name}").MANIFEST_SPEC


@pytest.mark.parametrize("module_name", OWNED_MODULES)
def test_owned_source_declares_frozen_spec(module_name: str):
    spec = _module_spec(module_name)
    assert isinstance(spec, SourceManifestSpec)
    assert base.load_source_spec(module_name) == spec
    with pytest.raises(dataclasses.FrozenInstanceError):
        spec.commercial_status = "pass"  # type: ignore[misc]


def test_uk_tna_is_escalated_with_licence_contact():
    spec = _module_spec("uk_tna")
    assert spec.commercial_status == "escalate"
    assert "caselawlicence@nationalarchives.gov.uk" in spec.licence_excerpt


def test_missing_spec_is_reported_and_fails_the_contract(tmp_path, monkeypatch):
    manifest = tmp_path / "MANIFEST.md"
    manifest.write_text("| synthetic_module.py |\n", encoding="utf-8")
    monkeypatch.setattr(base, "discover_source_modules", lambda: ["synthetic_module"])
    monkeypatch.setattr(base, "load_source_spec", lambda name: None)
    report = validate_manifest_contract(manifest)
    assert report["missing_spec"] == ["synthetic_module"]
    assert report["missing_in_manifest"] == []
    assert report["ok"] is False
