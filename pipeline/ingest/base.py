"""Strict ingest source contract and manifest-enforcement primitives.

Every module in `pipeline/ingest/sources/*.py` must expose a frozen `SourceManifestSpec`
and match an explicit entry in `data/MANIFEST.md`. Illegal or undocumented ingest states
are rejected deterministically.
"""
from __future__ import annotations

import importlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pipeline import config

CommercialStatus = Literal["pass", "share_alike", "noncommercial_quarantined", "escalate"]

SOURCES_DIR = Path(__file__).resolve().parent / "sources"
MANIFEST_PATH = config.REPO_ROOT / "data" / "MANIFEST.md"

# Shortcut-justifying comments banned in pipeline/ingest/ and pipeline/link/
BANNED_COMMENT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"#\s*assume\s+(?:cc-by|public\s+domain|commercial|mit|apache|licence|license)", re.I),
    re.compile(r"#\s*skip\s+(?:malformed|bad|broken)\s+\w+\s+silently", re.I),
    re.compile(r"#\s*todo\s*:?\s*(?:check\s+)?(?:licen[cs]e|provenance)", re.I),
)


@dataclass(frozen=True, slots=True)
class SourceManifestSpec:
    """Machine-verifiable provenance and budget contract for one ingest source."""

    source_id: str
    folder: str
    licence_excerpt: str
    licence_url: str
    accessed_date: str
    commercial_status: CommercialStatus
    byte_budget_bytes: int
    streamable: bool = True
    has_verbatim_clauses: bool = False

    def __post_init__(self) -> None:
        if not self.source_id or not re.fullmatch(r"[a-z0-9_]+", self.source_id):
            raise ValueError(f"invalid source_id: {self.source_id!r}")
        if not self.folder or ".." in self.folder:
            raise ValueError(f"invalid folder: {self.folder!r}")
        if not self.licence_excerpt.strip():
            raise ValueError(f"{self.source_id}: empty licence_excerpt")
        if not self.licence_url.startswith(("http://", "https://")):
            raise ValueError(f"{self.source_id}: licence_url must be http(s): {self.licence_url!r}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.accessed_date):
            raise ValueError(f"{self.source_id}: accessed_date must be YYYY-MM-DD: {self.accessed_date!r}")
        if self.byte_budget_bytes <= 0:
            raise ValueError(f"{self.source_id}: byte_budget_bytes must be > 0")


def discover_source_modules() -> list[str]:
    """Return sorted module names under pipeline/ingest/sources/ (excluding __init__)."""
    return sorted(
        p.stem for p in SOURCES_DIR.glob("*.py")
        if p.stem != "__init__" and not p.stem.startswith("_")
    )


def load_source_spec(module_name: str) -> SourceManifestSpec | None:
    """Import pipeline.ingest.sources.<module_name> and return its MANIFEST_SPEC if declared."""
    mod = importlib.import_module(f"pipeline.ingest.sources.{module_name}")
    spec = getattr(mod, "MANIFEST_SPEC", None)
    if spec is not None and not isinstance(spec, SourceManifestSpec):
        raise TypeError(f"{module_name}.MANIFEST_SPEC must be SourceManifestSpec, got {type(spec).__name__}")
    return spec


def manifest_mentions(text: str, module_name: str, folder: str | None = None) -> bool:
    """True iff MANIFEST.md references the module script name, module path, or its raw folder."""
    tokens = [f"{module_name}.py", f"{module_name}/", f"pipeline.ingest.sources.{module_name}"]
    if folder:
        tokens.append(folder.rstrip("/") + "/")
    return any(tok in text for tok in tokens)


def scan_banned_comments(roots: list[Path] | None = None) -> list[dict]:
    """Scan Python files under pipeline/ingest/ and pipeline/link/ for banned shortcut comments."""
    targets = roots or [
        config.REPO_ROOT / "pipeline" / "ingest",
        config.REPO_ROOT / "pipeline" / "link",
    ]
    hits: list[dict] = []
    for root in targets:
        if not root.exists():
            continue
        for py in sorted(root.rglob("*.py")):
            if py.name == "base.py" and py.parent.name == "ingest":
                continue
            for lineno, line in enumerate(py.read_text(encoding="utf-8").splitlines(), 1):
                for pat in BANNED_COMMENT_PATTERNS:
                    if pat.search(line):
                        rel = str(py.relative_to(config.REPO_ROOT)) if py.is_relative_to(config.REPO_ROOT) else str(py)
                        hits.append({"file": rel, "line": lineno, "text": line.strip()})
    return hits


def validate_manifest_contract(manifest_path: Path = MANIFEST_PATH) -> dict:
    """Verify every source module has a valid MANIFEST_SPEC (when declared) and MANIFEST.md coverage."""
    manifest_text = manifest_path.read_text(encoding="utf-8") if manifest_path.exists() else ""
    modules = discover_source_modules()
    missing_in_manifest: list[str] = []
    specs: dict[str, dict] = {}
    missing_spec: list[str] = []
    for name in modules:
        spec = load_source_spec(name)
        if spec is None:
            missing_spec.append(name)
            if not manifest_mentions(manifest_text, name):
                missing_in_manifest.append(name)
        else:
            specs[name] = {
                "source_id": spec.source_id,
                "folder": spec.folder,
                "commercial_status": spec.commercial_status,
                "licence_url": spec.licence_url,
                "byte_budget_bytes": spec.byte_budget_bytes,
            }
            if not manifest_mentions(manifest_text, name, spec.folder):
                missing_in_manifest.append(name)
    banned = scan_banned_comments()
    return {
        "ok": not missing_in_manifest and not missing_spec and not banned,
        "modules_checked": len(modules),
        "specs_declared": len(specs),
        "missing_spec": missing_spec,
        "missing_in_manifest": missing_in_manifest,
        "banned_comments": banned,
    }
