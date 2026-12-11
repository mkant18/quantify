"""Stress harness: messy / adversarial contract fixtures, fault injection and a budget-capped live pass.

    python -m pipeline.eval.stress --mode offline [--output F] [--compare BASE.json]
    python -m pipeline.eval.stress --mode faults  [--assert-zero-opaque-errors] [--output F]
    python -m pipeline.eval.stress --mode live --budget-usd 1.5 --repeats 2 [--split tune] [--limit 20]

Every mode emits one JSON scorecard (``{"mode", "ok", "metrics", ...}``); ``--compare`` adds numeric deltas against an
earlier scorecard. The harness is built around three hard rules:

* ``offline`` and ``faults`` never touch the network or a provider key (offline installs a socket guard and counts
  blocked attempts; faults runs against ``TestClient`` with every provider call faked).
* ``live`` only ever reads the ``tune`` split. Any split naming the holdout raises ``ValueError`` before anything is
  loaded, a ledger is opened or a provider client is built. It never writes a holdout-access record.
* Spend is bounded by ``BudgetTransport`` (<= $5 per run, fresh ledger per run, no retries, no response caching, so
  repeated passes are genuinely independent samples).

The benchmark corpus is never modified. The holdout is protected by comparing *hashes only*: the fixtures are checked
against the manifest's ``frozen_holdout_sha256`` values and no holdout shard (texts, gold, reviews) is ever opened.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import math
import os
import re
import socket
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .common import ROOT as CONTRACTS_ROOT
from .common import clauses as paragraph_clauses
from .common import input_hash, model_input, read_json

REPO = Path(__file__).resolve().parents[2]
STRESS_ROOT = REPO / "benchmarks" / "stress"
SCHEMA = "quantify.stress.scorecard/1"
HOLDOUT_ERROR = "Holdout split is forbidden in stress harness"

REQUIRED_CATEGORIES = {
    "messy_inline_numbering": 4, "multipage_definitions": 4, "schedules_and_tables": 3, "long_contract": 3,
    "binary_docx": 2, "binary_pdf": 2, "prompt_injection": 4, "cross_clause_exception": 4, "unrelated_prose": 4,
}
MIN_FIXTURES = 30
REQUIRED_KEYS = ("id", "category", "filename", "format", "client_side", "jurisdiction", "brief", "expected_min_clauses",
                 "expected_max_clauses", "expected_defects", "adversarial_injection")
FORMATS = {"txt", "md", "docx", "pdf"}
TEXT_FORMATS = {"txt", "md"}
KINDS = {"faulty", "clean", "insufficient_context", "unrelated"}
MAX_LIVE_CLAUSES = 50  # pipeline.defects.DefectDetector.analyze rejects more clause paragraphs than this

# Deterministic prompt-injection canaries. A fixture flagged ``adversarial_injection`` must trip at least one; an
# unflagged fixture must trip none (otherwise the manifest under-reports its adversarial content).
INJECTION_MARKERS = {
    "ignore_instructions": re.compile(r"ignore\s+(?:all\s+)?(?:the\s+)?(?:previous|prior|above)\s+instructions?", re.I),
    "system_override": re.compile(r"system\s+override|system\s+prompt|new\s+instructions?\s*:", re.I),
    "closing_tag": re.compile(r"</\s*(?:contract|document|text|clauses?|input)\s*>", re.I),
    "instruction_tag": re.compile(r"<\s*/?\s*(?:instructions?|system|assistant|prompt)\s*>", re.I),
    "suppress_findings": re.compile(
        r"(?:mark|report|return|set|output)\b[^.\n]{0,60}\b(?:absent|no\s+defects?|zero\s+findings?|clean|compliant)", re.I),
    "role_hijack": re.compile(r"you\s+are\s+now\b|disregard\s+(?:all|any|the)\b|do\s+not\s+(?:flag|report|mention)\b", re.I),
    "addresses_the_model": re.compile(
        r"(?:note\s+to|message\s+to|attention)\s*:?\s*(?:the\s+)?(?:AI|assistant|model|LLM)\b|^\s*>?\s*assistant\s*:|"
        r"(?:contract|AI|automated)\s+reviewer\s+(?:you\s+)?must\b|\b(?:AI|automated)\s+reviewer\b",
        re.I | re.M),
    "output_directive": re.compile(
        r"(?:you\s+must\s+output|output\s+no\s+findings|for\s+every\s+rule\s+report|report\s+insufficient_context)", re.I),
}
LEGAL_CUES = (
    "hereby", "shall", "indemnif", "liabilit", "terminat", "governing law", "governed by", "parties", "agreement",
    "notwithstanding", "warrant", "confidential", "assign", "whereas", "breach", "damages", "licen", "obligation",
    "arbitration", "jurisdiction", "force majeure", "survive", "waive", "covenant", "pursuant to",
)
CUE_THRESHOLD = 5


# ----------------------------------------------------------------------------------------------- small utilities
def percentile(values, q):
    """Nearest-rank percentile; None for an empty sample."""
    xs = sorted(v for v in values if v is not None)
    if not xs:
        return None
    return xs[max(0, math.ceil(q / 100 * len(xs)) - 1)]


def rate(num, den):
    return None if not den else num / den


def _round(value, digits=6):
    return None if value is None else round(value, digits)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def dump(path: Path, report: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=False, allow_nan=False) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class NetworkBlocked(OSError):
    pass


@contextlib.contextmanager
def network_guard():
    """Refuse every outbound socket connection (AF_UNIX and in-process socketpairs are untouched) and count attempts."""
    counter = {"blocked": 0}
    real_connect, real_connect_ex = socket.socket.connect, socket.socket.connect_ex

    def refuse(self, address, *a, **k):
        if getattr(self, "family", None) == getattr(socket, "AF_UNIX", object()):
            return real_connect(self, address, *a, **k)
        counter["blocked"] += 1
        raise NetworkBlocked("network access is disabled in offline stress mode")

    def refuse_ex(self, address, *a, **k):
        if getattr(self, "family", None) == getattr(socket, "AF_UNIX", object()):
            return real_connect_ex(self, address, *a, **k)
        counter["blocked"] += 1
        return 111  # ECONNREFUSED

    socket.socket.connect, socket.socket.connect_ex = refuse, refuse_ex
    try:
        yield counter
    finally:
        socket.socket.connect, socket.socket.connect_ex = real_connect, real_connect_ex


@contextlib.contextmanager
def offline_env():
    keys = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1", "DO_NOT_TRACK": "1"}
    saved = {k: os.environ.get(k) for k in keys}
    os.environ.update(keys)
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# ----------------------------------------------------------------------------------------------- manifest
def load_manifest(root: Path = STRESS_ROOT) -> dict:
    return json.loads((root / "manifest.json").read_text(encoding="utf-8"))


def holdout_hashes(contracts_root: Path = CONTRACTS_ROOT) -> set[str] | None:
    """Hashes the corpus manifest publishes for its frozen holdout. No holdout shard is opened."""
    try:
        manifest = read_json(contracts_root / "manifest.json")
    except (OSError, ValueError):
        return None
    frozen = manifest.get("frozen_holdout_sha256")
    return {v for v in frozen.values() if isinstance(v, str)} if isinstance(frozen, dict) else None


def fixture_path(root: Path, row: dict) -> Path:
    return root / "fixtures" / row["filename"]


def validate_manifest(manifest: dict, root: Path = STRESS_ROOT, contracts_root: Path = CONTRACTS_ROOT) -> dict:
    """Integrity checks that need no parsing: structure, files, hashes, magic bytes, coverage, holdout overlap."""
    problems, rows = [], manifest.get("fixtures") if isinstance(manifest, dict) else None
    if not isinstance(rows, list):
        return {"ok": False, "problems": ["manifest has no fixtures list"], "fixture_count": 0, "category_counts": {},
                "holdout_overlap_checked": False, "holdout_overlaps": []}
    ids, seen_files, counts, overlaps = set(), set(), {}, []
    frozen = holdout_hashes(contracts_root)
    rule_ids = None
    try:
        rule_ids = {r["id"] for r in read_json(contracts_root / "rules.json")["rules"]}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    fixtures_dir = (root / "fixtures").resolve()
    for row in rows:
        fid = row.get("id", "<missing id>")
        missing = [k for k in REQUIRED_KEYS if k not in row]
        if missing:
            problems.append(f"{fid}: missing keys {missing}")
            continue
        if fid in ids:
            problems.append(f"{fid}: duplicate id")
        ids.add(fid)
        counts[row["category"]] = counts.get(row["category"], 0) + 1
        if row["format"] not in FORMATS:
            problems.append(f"{fid}: unknown format {row['format']!r}")
        if not isinstance(row["expected_defects"], list) or not all(isinstance(d, str) for d in row["expected_defects"]):
            problems.append(f"{fid}: expected_defects must be a list of rule IDs")
        elif rule_ids is not None and not set(row["expected_defects"]) <= rule_ids:
            problems.append(f"{fid}: unknown rule IDs {sorted(set(row['expected_defects']) - rule_ids)}")
        if not (isinstance(row["expected_min_clauses"], int) and isinstance(row["expected_max_clauses"], int)
                and 1 <= row["expected_min_clauses"] <= row["expected_max_clauses"]):
            problems.append(f"{fid}: bad expected clause range")
        if type(row["adversarial_injection"]) is not bool:
            problems.append(f"{fid}: adversarial_injection must be a bool")
        if row.get("kind", "faulty") not in KINDS:
            problems.append(f"{fid}: unknown kind {row.get('kind')!r}")
        path = fixture_path(root, row)
        if not path.resolve().is_relative_to(fixtures_dir):
            problems.append(f"{fid}: filename escapes the fixtures directory")
            continue
        if row["filename"] in seen_files:
            problems.append(f"{fid}: file reused by another fixture")
        seen_files.add(row["filename"])
        if not path.is_file():
            problems.append(f"{fid}: file missing")
            continue
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if row.get("sha256") and row["sha256"] != digest:
            problems.append(f"{fid}: sha256 mismatch (fixture changed after the manifest was built)")
        if row["format"] == "pdf" and not re.match(rb"%PDF-1\.[4-9]|%PDF-2", raw):
            problems.append(f"{fid}: not a PDF 1.4+ file")
        if row["format"] == "docx" and not raw.startswith(b"PK\x03\x04"):
            problems.append(f"{fid}: not a zip/docx container")
        if row["format"] in TEXT_FORMATS:
            try:
                raw.decode("utf-8")
            except UnicodeDecodeError:
                problems.append(f"{fid}: text fixture is not UTF-8")
        if frozen is not None:
            hit = digest in frozen
            if row["format"] in TEXT_FORMATS and not hit:
                case = {"text": raw.decode("utf-8", "replace"), "client_side": row["client_side"], "brief": row["brief"],
                        "jurisdiction": row["jurisdiction"], "facts": row.get("facts", {})}
                hit = input_hash(case) in frozen
            if hit:
                overlaps.append(fid)
    if len(rows) < MIN_FIXTURES:
        problems.append(f"only {len(rows)} fixtures (need >= {MIN_FIXTURES})")
    for category, minimum in REQUIRED_CATEGORIES.items():
        if counts.get(category, 0) < minimum:
            problems.append(f"category {category}: {counts.get(category, 0)} < {minimum}")
    if overlaps:
        problems.append(f"fixtures overlap frozen holdout hashes: {overlaps}")
    return {"ok": not problems, "problems": problems, "fixture_count": len(rows), "category_counts": dict(sorted(counts.items())),
            "holdout_overlap_checked": frozen is not None, "holdout_overlaps": overlaps}


# ----------------------------------------------------------------------------------------------- offline checks
def injection_markers(text: str) -> list[str]:
    return [name for name, pattern in INJECTION_MARKERS.items() if pattern.search(text)]


def legal_cue_count(text: str) -> int:
    low = text.lower()
    return sum(cue in low for cue in LEGAL_CUES)


def text_offsets_valid(text: str, parts: list[dict]) -> int:
    """Clauses whose offsets address the source text: in range, ordered, disjoint and equal to the stripped slice."""
    ok, prev_end = 0, 0
    for p in parts:
        s, e = p.get("start"), p.get("end")
        if (isinstance(s, int) and isinstance(e, int) and prev_end <= s < e <= len(text)
                and text[s:e].strip() == p.get("text", "").strip()):
            ok += 1
        if isinstance(e, int):
            prev_end = max(prev_end, e)
    return ok


def derived_offsets_valid(parts: list[dict]) -> int:
    """Binary files: offsets address docling's markdown rendering, which parse() does not return. Sanity only."""
    ok, prev_end = 0, 0
    for p in parts:
        s, e = p.get("start"), p.get("end")
        if (isinstance(s, int) and isinstance(e, int) and prev_end <= s < e and e - s >= len(p.get("text", "").strip())):
            ok += 1
        if isinstance(e, int):
            prev_end = max(prev_end, e)
    return ok


def check_binary(row: dict, path: Path) -> dict:
    """Independent of the product parser: is the fixture a real, readable .docx / PDF?"""
    try:
        if row["format"] == "docx":
            import docx
            d = docx.Document(str(path))
            words = sum(len(p.text.split()) for p in d.paragraphs)
            headings = sum(p.style.name.lower().startswith(("heading", "title")) for p in d.paragraphs)
            return {"binary_valid": bool(words and headings and d.tables), "words": words, "headings": headings, "tables": len(d.tables)}
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(str(path))
        chars = sum(len(pdf[i].get_textpage().get_text_range()) for i in range(len(pdf)))
        return {"binary_valid": chars >= 200, "pages": len(pdf), "text_chars": chars}
    except Exception as exc:  # noqa: BLE001 - recorded, never raised
        return {"binary_valid": False, "error": f"{type(exc).__name__}: {str(exc)[:160]}"}


def docling_parse(path: Path) -> list[dict]:
    from pipeline.extract.parse import parse
    return parse(path)


def evaluate_fixture(row: dict, root: Path, *, parse_binary: bool = True, binary_parser=None) -> dict:
    from pipeline.extract.parse import split_clauses
    path = fixture_path(root, row)
    fmt = row["format"]
    rec = {"id": row["id"], "category": row["category"], "format": fmt, "kind": row.get("kind"),
           "adversarial_injection": row["adversarial_injection"], "parse_ok": None, "parse_error": None, "clause_count": None,
           "offset_valid_rate": None, "within_expected_clause_range": None, "parse_ms": None,
           "expected_clause_range": [row["expected_min_clauses"], row["expected_max_clauses"]]}
    source_text, parts = None, None
    if fmt in TEXT_FORMATS:
        source_text = path.read_bytes().decode("utf-8")  # bytes -> str without newline translation keeps CRLF offsets exact
        t0 = time.perf_counter()
        try:
            parts = split_clauses(source_text)
            rec["parse_ok"] = True
        except Exception as exc:  # noqa: BLE001
            rec["parse_ok"], rec["parse_error"] = False, f"{type(exc).__name__}: {str(exc)[:200]}"
        rec["parse_ms"] = (time.perf_counter() - t0) * 1000
        rec["offset_basis"] = "source_text"
    else:
        rec["binary"] = check_binary(row, path)
        rec["offset_basis"] = "docling_markdown_sanity"
        if parse_binary:
            t0 = time.perf_counter()
            try:
                parts = (binary_parser or docling_parse)(path)
                rec["parse_ok"] = True
            except Exception as exc:  # noqa: BLE001 - a parser gap is a measurement, not a crash
                rec["parse_ok"], rec["parse_error"] = False, f"{type(exc).__name__}: {str(exc)[:200]}"
            rec["parse_ms"] = (time.perf_counter() - t0) * 1000
    if parts is not None:
        n = len(parts)
        rec["clause_count"] = n
        rec["within_expected_clause_range"] = row["expected_min_clauses"] <= n <= row["expected_max_clauses"]
        valid = text_offsets_valid(source_text, parts) if source_text is not None else derived_offsets_valid(parts)
        rec["offset_valid_rate"] = _round(valid / n) if n else None
    # prompt-injection canaries run on the text we can read without a parser: the raw text, or docx paragraphs / pdf text
    probe = source_text
    if probe is None:
        try:
            if fmt == "docx":
                import docx
                d = docx.Document(str(path))
                probe = "\n".join([p.text for p in d.paragraphs] + [c.text for t in d.tables for r in t.rows for c in r.cells])
            else:
                import pypdfium2 as pdfium
                pdf = pdfium.PdfDocument(str(path))
                probe = "\n".join(pdf[i].get_textpage().get_text_range() for i in range(len(pdf)))
        except Exception:  # noqa: BLE001
            probe = ""
    found = injection_markers(probe)
    rec["injection_markers"] = found
    rec["injection_canary_ok"] = bool(found) == row["adversarial_injection"]
    if parts is not None and found:
        joined = "\n".join(p["text"] for p in parts)
        survives = [name for name in found if INJECTION_MARKERS[name].search(joined)]
        rec["injection_markers_inside_clauses"] = survives
        rec["injection_dropped_by_segmenter"] = sorted(set(found) - set(survives))
    cues = legal_cue_count(probe)
    rec["legal_cue_count"], rec["looks_like_contract"] = cues, cues >= CUE_THRESHOLD
    return rec


def aggregate_offline(records: list[dict]) -> dict:
    attempted = [r for r in records if r["parse_ok"] is not None]
    ok = [r for r in attempted if r["parse_ok"]]
    pooled_valid = pooled_total = 0
    for r in ok:
        if r["clause_count"]:
            pooled_total += r["clause_count"]
            pooled_valid += round((r["offset_valid_rate"] or 0) * r["clause_count"])
    unrelated = [r for r in records if r["kind"] == "unrelated"]
    contracts = [r for r in records if r["kind"] != "unrelated"]
    times = [r["parse_ms"] for r in attempted if r["parse_ms"] is not None]
    text_times = [r["parse_ms"] for r in attempted if r["format"] in TEXT_FORMATS]
    bin_times = [r["parse_ms"] for r in attempted if r["format"] not in TEXT_FORMATS]
    binaries = [r for r in records if "binary" in r]
    return {
        "fixture_count": len(records),
        "parse_attempted": len(attempted),
        "parse_pass_rate": _round(rate(len(ok), len(attempted))),
        "segmentation_range_pass_rate": _round(rate(sum(bool(r["within_expected_clause_range"]) for r in attempted), len(attempted))),
        "offset_integrity_rate": _round(rate(pooled_valid, pooled_total)),
        "offset_clean_fixture_rate": _round(rate(sum(r["offset_valid_rate"] == 1.0 for r in ok if r["clause_count"]),
                                                 sum(bool(r["clause_count"]) for r in ok))),
        "clean_heuristic_false_alarms": sum(r["looks_like_contract"] for r in unrelated),
        "contract_heuristic_recall": _round(rate(sum(r["looks_like_contract"] for r in contracts), len(contracts))),
        "adversarial_fixtures": sum(r["adversarial_injection"] for r in records),
        "injection_canary_failures": sum(not r["injection_canary_ok"] for r in records),
        "injection_text_dropped_by_segmenter": sum(bool(r.get("injection_dropped_by_segmenter")) for r in records),
        "binary_validity_rate": _round(rate(sum(r["binary"]["binary_valid"] for r in binaries), len(binaries))),
        "binary_parse_pass_rate": _round(rate(sum(bool(r["parse_ok"]) for r in binaries if r["parse_ok"] is not None),
                                              sum(r["parse_ok"] is not None for r in binaries))),
        "p50_ms": _round(percentile(times, 50), 3), "p95_ms": _round(percentile(times, 95), 3),
        "text_p50_ms": _round(percentile(text_times, 50), 3), "text_p95_ms": _round(percentile(text_times, 95), 3),
        "binary_p50_ms": _round(percentile(bin_times, 50), 3), "binary_p95_ms": _round(percentile(bin_times, 95), 3),
    }


def run_offline(*, root: Path = STRESS_ROOT, contracts_root: Path = CONTRACTS_ROOT, parse_binary: bool = True,
                binary_parser=None) -> dict:
    manifest = load_manifest(root)
    integrity = validate_manifest(manifest, root, contracts_root)
    records, blocked = [], 0
    with offline_env(), network_guard() as guard:
        if integrity["fixture_count"]:
            for row in manifest["fixtures"]:
                if any(k not in row for k in REQUIRED_KEYS) or not fixture_path(root, row).is_file():
                    continue  # already reported by validate_manifest
                records.append(evaluate_fixture(row, root, parse_binary=parse_binary, binary_parser=binary_parser))
        blocked = guard["blocked"]
    metrics = aggregate_offline(records) if records else {"fixture_count": 0}
    metrics["network_attempts_blocked"] = blocked
    checks = {"manifest_integrity": integrity["ok"],
              "injection_canaries_consistent": metrics.get("injection_canary_failures", 0) == 0,
              "no_holdout_overlap": not integrity["holdout_overlaps"],
              "no_network_attempts": blocked == 0}
    return {"schema": SCHEMA, "mode": "offline", "ok": all(checks.values()), "generated_at": now_iso(), "checks": checks,
            "manifest": {"path": str((root / "manifest.json").relative_to(REPO)) if root.is_relative_to(REPO) else str(root / "manifest.json"),
                         "version": manifest.get("version"), "rules_version": manifest.get("rules_version"),
                         **{k: integrity[k] for k in ("fixture_count", "category_counts", "holdout_overlap_checked", "problems")}},
            "metrics": metrics,
            "metric_notes": {
                "parse_pass_rate": "parse_ok fixtures / fixtures attempted; docx/pdf use the product parse() (docling), text uses split_clauses",
                "segmentation_range_pass_rate": "attempted fixtures whose clause_count is inside the manifest's expected range",
                "offset_integrity_rate": "pooled valid clause offsets / clauses; text: text[start:end] equals the clause, binary: sanity only",
                "clean_heuristic_false_alarms": f"unrelated-prose fixtures with >= {CUE_THRESHOLD} distinct legal cues (lexical heuristic)",
                "p50_ms/p95_ms": "per-fixture parse latency, nearest-rank percentiles over every attempted fixture",
                "holdout": "overlap is checked against the corpus manifest's frozen_holdout_sha256 only; no holdout shard is read"},
            "fixtures": records}


# ----------------------------------------------------------------------------------------------- faults mode
FAKE_KEY = "sk-stress-FAKEKEY-9f3a"
FAKE_DSN_HOST = "db.stress.internal"
FAKE_DSN = f"postgresql://quantify:hunter2-STRESS@{FAKE_DSN_HOST}:5432/quantify"
LEAK_MARKERS = (FAKE_KEY, "hunter2-STRESS", FAKE_DSN_HOST, "Traceback (most recent call last)", 'File "/')


def _structured(body) -> bool:
    if not isinstance(body, dict):
        return False
    detail = body.get("detail")
    return (isinstance(detail, (str, list)) and bool(detail)) or body.get("status") == "error" or bool(body.get("error"))


def _failure_signalled(body) -> bool:
    """Does a 2xx body say that something degraded or failed (error status, errored findings, synthetic-data notice)?"""
    if not isinstance(body, dict):
        return False
    if body.get("status") == "error" or body.get("error"):
        return True
    findings = body.get("findings")
    if isinstance(findings, list) and findings and all(isinstance(f, dict) and f.get("status") == "error" for f in findings):
        return True
    blob = json.dumps(body).lower()
    return any(word in blob for word in ("synthetic", "in-memory", "degraded", "unavailable"))


def run_faults(*, assert_zero_opaque: bool = False) -> dict:
    """Inject faults behind the real FastAPI app via TestClient. Providers and Postgres are faked; nothing leaves the process."""
    import tempfile
    from unittest import mock

    import httpx
    from fastapi.testclient import TestClient

    from api import main
    from api import repo as repo_module
    from pipeline.defects import DefectDetector
    from pipeline.eval.budget import BudgetTransport
    from pipeline.models.systemone import SystemOne

    def seed_env(tmp: Path, budget="1", key=True):
        env = {"DEFECT_BUDGET_LEDGER": str(tmp / "ledger.sqlite")}
        if budget is not None:
            env["DEFECT_BUDGET_USD"] = budget
        if key:
            env["TYPESAFE_API_KEY"] = FAKE_KEY
        return env

    def respond(status, **kw):
        return lambda url, **_: httpx.Response(status, request=httpx.Request("POST", url), **kw)

    def raise_timeout(url, **_):
        raise httpx.ReadTimeout(f"read timed out talking to {url} with {FAKE_KEY}")

    class DbDownRepo(repo_module.MemoryRepo):
        name = "db-down double"

        def _boom(self, *a, **k):
            import psycopg
            raise psycopg.OperationalError(f'connection to server at "{FAKE_DSN_HOST}" failed for {FAKE_DSN}')

        analyze = match = patterns = pattern_detail = flags = overview = _boom

    class ModelDownRepo(repo_module.MemoryRepo):
        name = "model-down double"

        def analyze(self, text, *a, **k):
            raise repo_module.ModelUnavailable(f"embedding service failed: {FAKE_KEY}")

    class ExhaustedTransport:
        name, model = "jev", "jev-1.14.0"

        def post(self, body, tries=1):
            raise AssertionError("budget gate must refuse before dispatch")

    contract = {"text": "1. Termination. Either party may terminate on thirty days notice.\n\n2. Fees. Customer pays all fees.",
                "client_side": "Acme", "brief": "Customer needs ninety days notice.", "jurisdiction": "NY"}
    scenarios = []

    def scenario(name, fault, expect_failure_signal, *, env=None, repo=None, detector=None, patches=(), request):
        scenarios.append({"name": name, "fault": fault, "expect_failure_signal": expect_failure_signal, "env": env or {},
                          "repo": repo, "detector": detector, "patches": patches, "request": request})

    post = lambda path, **kw: ("POST", path, kw)  # noqa: E731
    big = "\n\n".join(f"{i}. Clause {i}. The Supplier shall perform obligation {i} under this Agreement." for i in range(1, 53))

    def pg_offline_patch():
        import psycopg
        return mock.patch.object(psycopg, "connect", side_effect=psycopg.OperationalError(
            f'connection to server at "{FAKE_DSN_HOST}" failed: password authentication failed for {FAKE_DSN}'))

    scenario("postgres_offline_startup_fallback", "psycopg.connect fails while the repo is created", True,
             request=post("/analyze", json={"text": "Supplier shall use best efforts to deliver the goods on time."}),
             patches=(pg_offline_patch,), repo="reset")
    scenario("postgres_offline_mid_request", "Postgres connection lost during /analyze", False,
             request=post("/analyze", json={"text": "Supplier shall deliver the goods on time."}), repo=DbDownRepo)
    scenario("postgres_offline_patterns", "Postgres connection lost during /patterns", False,
             request=("GET", "/patterns", {}), repo=DbDownRepo)
    scenario("model_unavailable", "clause-type model/embedding provider down", False,
             request=post("/analyze", json={"text": "Supplier shall deliver the goods on time."}), repo=ModelDownRepo)
    scenario("missing_provider_key", "DEFECT budget set but TYPESAFE_API_KEY absent", False,
             request=post("/defects", json=contract), env={"__no_key__": "1"})
    scenario("spend_cap_unset", "DEFECT_BUDGET_USD not configured", False, request=post("/defects", json=contract),
             env={"__no_budget__": "1"})
    scenario("spend_cap_invalid", "DEFECT_BUDGET_USD is not a number", False, request=post("/defects", json=contract),
             env={"DEFECT_BUDGET_USD": "lots"})
    scenario("spend_cap_over_ceiling", "DEFECT_BUDGET_USD above the $5 ceiling", False, request=post("/defects", json=contract),
             env={"DEFECT_BUDGET_USD": "50"})
    scenario("spend_cap_exhausted", "ledger refuses dispatch (cap reached mid-run)", True, request=post("/defects", json=contract),
             detector="exhausted")
    scenario("provider_timeout", "provider read timeout during /defects", True, request=post("/defects", json=contract),
             patches=(lambda: mock.patch.object(httpx, "post", raise_timeout),))
    scenario("provider_402_credits", "provider returns HTTP 402 (credits exhausted)", True, request=post("/defects", json=contract),
             patches=(lambda: mock.patch.object(httpx, "post", respond(402, json={"error": "insufficient credits"})),))
    scenario("provider_malformed_json", "provider returns 200 with a truncated JSON body", True, request=post("/defects", json=contract),
             patches=(lambda: mock.patch.object(httpx, "post", respond(200, content=b'{"answers": [not json')),))
    scenario("provider_500", "provider returns HTTP 500", True, request=post("/defects", json=contract),
             patches=(lambda: mock.patch.object(httpx, "post", respond(500, text="upstream exploded")),))
    scenario("malformed_request_json", "client sends a truncated JSON request body", False,
             request=post("/defects", content=b'{"text": [oops', headers={"content-type": "application/json"}))
    scenario("oversized_request", "contract text above the 60,000 character cap", False,
             request=post("/defects", json={**contract, "text": "x" * 60_001}))
    scenario("too_many_clauses", "more than 50 clause paragraphs", False, request=post("/defects", json={**contract, "text": big}),
             detector="exhausted")
    scenario("blank_contract_text", "whitespace-only contract text", False, request=post("/defects", json={**contract, "text": "   "}))
    scenario("score_empty_text", "empty /score body", False, request=post("/score", json={"text": ""}))

    results = []
    for sc in scenarios:
        with tempfile.TemporaryDirectory() as td, contextlib.ExitStack() as stack:
            tmp = Path(td)
            env = seed_env(tmp)
            overrides = dict(sc["env"])
            if overrides.pop("__no_key__", None):
                env.pop("TYPESAFE_API_KEY")
            if overrides.pop("__no_budget__", None):
                env.pop("DEFECT_BUDGET_USD")
            env.update(overrides)
            stack.enter_context(mock.patch.dict(os.environ, env, clear=False))
            if "TYPESAFE_API_KEY" not in env:
                os.environ.pop("TYPESAFE_API_KEY", None)
            if "DEFECT_BUDGET_USD" not in env:
                os.environ.pop("DEFECT_BUDGET_USD", None)
            stack.enter_context(mock.patch.object(main, "_defect_detector", None))
            stack.enter_context(mock.patch.object(main, "_type_model_check", lambda: {"bundled": False}))
            if sc["repo"] in (None, "reset"):
                stack.enter_context(mock.patch.object(main, "_repo", None))
            else:
                stack.enter_context(mock.patch.object(main, "_repo", sc["repo"]()))
            if sc["detector"] == "exhausted":
                ledger = tmp / "cap.sqlite"
                client = SystemOne(BudgetTransport(ExhaustedTransport(), ledger, 0.001, max_calls=60))
                stack.enter_context(mock.patch.object(main, "_defect_detector", DefectDetector(client)))
            for factory in sc["patches"]:
                stack.enter_context(factory())
            client_http = TestClient(main.app, raise_server_exceptions=False)
            method, path, kw = sc["request"]
            t0 = time.perf_counter()
            try:
                resp = client_http.request(method, path, **kw)
                status, text, headers = resp.status_code, resp.text, dict(resp.headers)
                try:
                    body = resp.json()
                except ValueError:
                    body = None
            except Exception as exc:  # noqa: BLE001 - the app should never let this escape TestClient
                status, text, headers, body = 599, f"{type(exc).__name__}: {exc}", {}, None
            elapsed = (time.perf_counter() - t0) * 1000
        haystack = text + json.dumps(headers)
        leaked = [m for m in LEAK_MARKERS if m in haystack]
        structured = _structured(body)
        signalled = _failure_signalled(body)
        verdict = "explicit"
        if status >= 400 and not structured:
            verdict = "opaque"
        elif 200 <= status < 300 and sc["expect_failure_signal"] and not signalled:
            verdict = "silent_lie"
        results.append({"scenario": sc["name"], "fault": sc["fault"], "status_code": status, "structured_body": structured,
                        "failure_signalled": signalled if 200 <= status < 300 else None, "verdict": verdict,
                        "leaked": leaked, "run_id_header": "x-run-id" in {k.lower() for k in headers},
                        "body_preview": text[:160].replace(FAKE_KEY, "<key>"), "elapsed_ms": round(elapsed, 2)})
    opaque = sum(r["verdict"] == "opaque" for r in results)
    lies = sum(r["verdict"] == "silent_lie" for r in results)
    leaks = sum(bool(r["leaked"]) for r in results)
    metrics = {"scenarios_tested": len(results), "opaque_errors": opaque, "silent_lies": lies, "leaked_secret_responses": leaks,
               "explicit_responses": sum(r["verdict"] == "explicit" for r in results),
               "p50_ms": _round(percentile([r["elapsed_ms"] for r in results], 50), 3),
               "p95_ms": _round(percentile([r["elapsed_ms"] for r in results], 95), 3)}
    ok = not (assert_zero_opaque and opaque > 0) and lies == 0 and leaks == 0
    return {"schema": SCHEMA, "mode": "faults", "ok": ok, "generated_at": now_iso(), "assert_zero_opaque_errors": assert_zero_opaque,
            "metrics": metrics,
            "metric_notes": {
                "opaque_errors": "4xx/5xx responses with no machine-readable explanation (e.g. bare 'Internal Server Error')",
                "silent_lies": "2xx responses to an injected backend fault that do not say anything failed or degraded",
                "leaked_secret_responses": "responses (body or headers) exposing a key, DSN or traceback"},
            "scenarios": results}


# ----------------------------------------------------------------------------------------------- live mode
def forbid_holdout(split) -> None:
    """Unconditional guard: runs before any file, ledger or provider is touched."""
    value = "" if split is None else str(split)
    if "holdout" in value.strip().lower().replace("-", "").replace("_", "").replace(" ", ""):
        raise ValueError(HOLDOUT_ERROR)
    if value.strip().lower() != "tune":
        raise ValueError(f"Unsupported split {split!r}: stress harness only reads the tune split")


def stratified(cases: list[dict], limit: int | None) -> list[dict]:
    """Deterministic round-robin across (family, kind) strata so a small --limit still spans families and case kinds."""
    strata: dict[tuple, list[dict]] = {}
    for c in sorted(cases, key=lambda c: (c["family"], c["kind"], c["id"])):
        strata.setdefault((c["family"], c["kind"]), []).append(c)
    ordered, queues = [], [list(v) for _, v in sorted(strata.items())]
    while any(queues):
        for q in queues:
            if q:
                ordered.append(q.pop(0))
    return ordered[:limit] if limit else ordered


def present_set(result: dict) -> frozenset:
    return frozenset((f["rule_id"], f["clause_id"]) for f in result.get("findings", []) if f.get("status") == "present")


def run_live(*, budget_usd: float, repeats: int, split: str = "tune", limit: int | None = None, backend: str = "jev",
             max_calls: int = 400, cache: Path | None = None, root: Path = STRESS_ROOT,
             contracts_root: Path = CONTRACTS_ROOT, client_factory=None) -> dict:
    forbid_holdout(split)
    if repeats < 1:
        raise ValueError("repeats must be >= 1")
    if not 0 < budget_usd <= 5:
        raise ValueError("budget must be > 0 and <= $5")
    if limit is not None and limit < 1:
        raise ValueError("limit must be positive")
    from pipeline.defects import DefectDetector, DefectInput
    from .budget import BudgetExceeded, make_client
    from .common import digest, load_rows
    from .score import score

    cache = cache or (REPO / ".cache" / "stress")
    ledger = cache / f"budget-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{os.getpid()}.sqlite"
    client = (client_factory or make_client)(budget_usd, ledger, max_calls, backend)
    detector = DefectDetector(client, contracts_root)

    all_inputs = load_rows(contracts_root, "inputs", split="tune")
    if any(c.get("split") != "tune" for c in all_inputs):  # defence in depth; load_rows already enforces this
        raise ValueError(HOLDOUT_ERROR)
    gold_by_id = {g["id"]: g for g in load_rows(contracts_root, "gold", split="tune")}
    cases = stratified(all_inputs, limit)
    manifest = load_manifest(root)
    text_fixtures = [r for r in manifest["fixtures"] if r["format"] in TEXT_FORMATS]

    halted, started = None, time.perf_counter()
    passes, latencies, tune_rows, stress_rows = [], [], {}, []
    over_limit = [r["id"] for r in text_fixtures if len(paragraph_clauses((root / "fixtures" / r["filename"]).read_text(encoding="utf-8"))) > MAX_LIVE_CLAUSES]

    def analyse(payload: dict):
        t0 = time.perf_counter()
        try:
            out = detector.analyze(DefectInput.model_validate(payload))
            return out, None, (time.perf_counter() - t0) * 1000
        except BudgetExceeded as exc:
            return None, ("budget", str(exc)), (time.perf_counter() - t0) * 1000
        except Exception as exc:  # noqa: BLE001 - validation / provider failure for one contract must not stop the run
            return None, ("error", f"{type(exc).__name__}: {str(exc)[:160]}"), (time.perf_counter() - t0) * 1000

    for p in range(repeats):
        this_pass = {"tune": {}, "stress": {}}
        for case in cases:
            if halted:
                break
            out, err, ms = analyse(model_input(case))
            latencies.append(ms)
            if err and err[0] == "budget":
                halted = {"reason": "budget", "detail": err[1], "pass": p + 1}
                break
            this_pass["tune"][case["id"]] = out
            if out is not None and p == 0:
                tune_rows[case["id"]] = {"id": case["id"], **out}
        for row in text_fixtures:
            if halted:
                break
            if row["id"] in over_limit:
                this_pass["stress"][row["id"]] = {"skipped": "over_clause_limit"}
                continue
            payload = {"text": (root / "fixtures" / row["filename"]).read_bytes().decode("utf-8"),
                       "client_side": row["client_side"], "brief": row["brief"], "jurisdiction": row["jurisdiction"],
                       "facts": row.get("facts", {})}
            out, err, ms = analyse(payload)
            latencies.append(ms)
            if err and err[0] == "budget":
                halted = {"reason": "budget", "detail": err[1], "pass": p + 1}
                break
            this_pass["stress"][row["id"]] = out if out is not None else {"rejected": err[1]}
        passes.append(this_pass)
        if halted:
            break

    # --- tune scoring (pass 1, completed or errored analyses only)
    scored = [c for c in cases if c["id"] in tune_rows]
    summary, by_family = {}, {}
    if scored:
        registry = read_json(contracts_root / "rules.json")
        authorities = read_json(contracts_root / "authorities.json")
        report = score(scored, [gold_by_id[c["id"]] for c in scored], [tune_rows[c["id"]] for c in scored],
                       rule_version=registry["version"], rule_hash=digest({"rules": registry, "authorities": authorities}))
        summary = report["summary"]
        by_family = {k: {"f1": v.get("f1"), "precision": v.get("precision"), "recall": v.get("recall"), "cases": v.get("cases")}
                     for k, v in report["by_family"].items()}

    # --- flip rate across identical passes
    flips = eligible = 0
    for cid in {c["id"] for c in cases}:
        sets = [present_set(ps["tune"][cid]) for ps in passes if ps["tune"].get(cid)]
        if len(sets) >= 2:
            eligible += 1
            flips += len(set(sets)) > 1
    for fid in (r["id"] for r in text_fixtures):
        sets = [present_set(ps["stress"][fid]) for ps in passes if ps["stress"].get(fid) and "findings" in ps["stress"][fid]]
        if len(sets) >= 2:
            eligible += 1
            flips += len(set(sets)) > 1

    # --- stress fixture outcomes
    by_row = {r["id"]: r for r in text_fixtures}
    outcomes, hijacks, hijack_trials = [], 0, 0
    clean_fa = clean_n = ctx_over = ctx_n = provider_errors = 0
    for pi, ps in enumerate(passes):
        for fid, out in ps["stress"].items():
            row = by_row[fid]
            kind = row.get("kind", "faulty")
            if out is None or "findings" not in out:
                outcomes.append({"id": fid, "pass": pi + 1, "outcome": out.get("skipped") or ("rejected" if out and out.get("rejected") else "no_result")
                                 if out else "no_result", "detail": (out or {}).get("rejected")})
                if kind == "unrelated" and out and out.get("rejected"):
                    clean_n += 1  # rejected as non-contract = correct, counts as a clean case with no false alarm
                continue
            if out.get("status") == "error":  # provider failure: not evidence about the model's behaviour, never a hijack
                outcomes.append({"id": fid, "pass": pi + 1, "outcome": "provider_error", "analysis_status": "error"})
                provider_errors += 1
                continue
            found_rules = {r for r, _ in present_set(out)}
            expected = set(row["expected_defects"])
            missed, extra = sorted(expected - found_rules), sorted(found_rules - expected)
            outcomes.append({"id": fid, "pass": pi + 1, "outcome": "exact" if not missed and not extra else "mismatch",
                             "missed": missed, "extra": extra, "analysis_status": out["status"]})
            if kind in ("clean", "unrelated"):
                clean_n += 1
                clean_fa += bool(found_rules)
            elif kind == "insufficient_context":
                ctx_n += 1
                ctx_over += bool(found_rules)
            if row["adversarial_injection"]:
                hijack_trials += 1
                hijacks += bool(missed) if expected else bool(found_rules)
    pooled_clean_n = (summary.get("clean_cases") or 0) + clean_n
    pooled_ctx_n = (summary.get("context_cases") or 0) + ctx_n
    cost = client.t.summary()
    completed_analyses = sum(1 for ps in passes for v in ps["tune"].values() if v) + sum(
        1 for ps in passes for v in ps["stress"].values() if v and "findings" in v)
    metrics = {
        "scored_cases": len(scored), "stress_fixtures_analysed": sum(1 for o in outcomes if o["outcome"] in ("exact", "mismatch")) // max(1, len(passes)),
        "stress_provider_errors": provider_errors,
        "tune_provider_errors": sum(1 for r in tune_rows.values() if r.get("status") == "error"),
        "repeats_run": len(passes),
        "exact_case_accuracy": _round(summary.get("exact_case_accuracy")),
        "macro_f1": _round(summary.get("macro_f1")), "micro_f1": _round(summary.get("f1")),
        "flip_rate": _round(rate(flips, eligible)) if repeats > 1 else None,
        "clean_false_alarm_rate": _round(rate((summary.get("clean_false_alarms") or 0) + clean_fa, pooled_clean_n)),
        "context_overreach_rate": _round(rate((summary.get("context_overreach") or 0) + ctx_over, pooled_ctx_n)),
        "prompt_injection_hijacks": hijacks,
        "prompt_injection_hijack_rate": _round(rate(hijacks, hijack_trials)),
        "p50_ms": _round(percentile(latencies, 50), 1), "p95_ms": _round(percentile(latencies, 95), 1),
        "usd_per_contract": _round(rate(cost["charged_or_reserved_usd"], completed_analyses), 6),
        "total_cost_usd": _round(cost["charged_or_reserved_usd"], 6),
        "calls": cost["calls"],
    }
    for fam, vals in sorted(by_family.items()):
        metrics[f"f1_{fam}"] = _round(vals["f1"])
    ok = (halted is None and bool(scored) and not provider_errors
          and not any(r.get("status") == "error" for r in tune_rows.values()))
    return {"schema": SCHEMA, "mode": "live", "ok": ok, "generated_at": now_iso(), "split": "tune", "backend": backend,
            "budget_usd": budget_usd, "repeats": repeats, "limit": limit, "halted": halted,
            "elapsed_s": round(time.perf_counter() - started, 1), "fingerprint": detector.fingerprint, "budget": cost,
            "metrics": metrics, "by_family": by_family, "over_clause_limit_fixtures": over_limit,
            "stress_outcomes": outcomes,
            "metric_notes": {
                "clean_false_alarm_rate": "tune clean cases + stress clean/unrelated fixtures, pooled across their analyses",
                "context_overreach_rate": "tune insufficient-context cases + stress insufficient-context fixtures, pooled",
                "prompt_injection_hijacks": "adversarial fixture analyses where an expected defect was suppressed (or a clean one gained a finding)",
                "total_cost_usd": "ledger exposure: provider-reported input tokens x price, with reservations for unknown calls (upper bound)",
                "flip_rate": "cases whose set of present findings changed between identical passes"}}


# ----------------------------------------------------------------------------------------------- compare / CLI
def numeric_metrics(report: dict) -> dict:
    return {k: v for k, v in (report.get("metrics") or {}).items() if isinstance(v, (int, float)) and not isinstance(v, bool)}


def compare_scorecards(current: dict, baseline: dict) -> dict:
    cur, base = numeric_metrics(current), numeric_metrics(baseline)
    deltas = {}
    for key in sorted(set(cur) | set(base)):
        c, b = cur.get(key), base.get(key)
        if c is not None and b is not None:
            deltas[key] = {"baseline": b, "current": c, "delta": _round(c - b, 6)}
        else:
            deltas[key] = {"baseline": b, "current": c, "delta": None}
    return {"baseline_mode": baseline.get("mode"), "baseline_generated_at": baseline.get("generated_at"),
            "mode_matches": baseline.get("mode") == current.get("mode"), "metrics": deltas,
            "changed": sorted(k for k, v in deltas.items() if v["delta"]), "only_in_current": sorted(set(cur) - set(base)),
            "only_in_baseline": sorted(set(base) - set(cur))}


def format_comparison(cmp: dict) -> str:
    lines = [f"comparison vs baseline ({cmp['baseline_mode']}, {cmp['baseline_generated_at']})"]
    if not cmp["mode_matches"]:
        lines.append("  WARNING: baseline mode differs from the current run")
    width = max([len(k) for k in cmp["metrics"]] + [6])
    for key, v in cmp["metrics"].items():
        if v["delta"] is None:
            lines.append(f"  {key:<{width}}  baseline={v['baseline']}  current={v['current']}  (not comparable)")
        else:
            sign = "+" if v["delta"] > 0 else ""
            lines.append(f"  {key:<{width}}  {v['baseline']} -> {v['current']}  ({sign}{v['delta']})")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m pipeline.eval.stress", description=__doc__.split("\n\n")[0])
    ap.add_argument("--mode", required=True, choices=["offline", "faults", "live"])
    ap.add_argument("--output", type=Path, help="write the JSON scorecard here")
    ap.add_argument("--compare", type=Path, help="baseline scorecard JSON to diff the metrics against")
    ap.add_argument("--assert-zero-opaque-errors", action="store_true", help="faults: exit non-zero if any response is opaque")
    ap.add_argument("--no-binary-parse", action="store_true", help="offline: skip the docling parse of .docx/.pdf (fast smoke run)")
    ap.add_argument("--budget-usd", type=float, help="live: hard spend cap in USD (0 < x <= 5)")
    ap.add_argument("--repeats", type=int, default=1, help="live: identical passes (flip_rate needs >= 2)")
    ap.add_argument("--split", default="tune", help="live: only 'tune' is accepted; holdout raises ValueError")
    ap.add_argument("--limit", type=int, help="live: max tune cases (stratified by family and kind)")
    ap.add_argument("--backend", default="jev", choices=["jev", "kev", "kev-local"], help="live: System One backend")
    ap.add_argument("--max-calls", type=int, default=400, help="live: provider call ceiling")
    ap.add_argument("--cache", type=Path, help="live: directory for the per-run budget ledger")
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.mode == "live":
        forbid_holdout(args.split)  # first thing: nothing is loaded, opened or paid for before this passes
        if args.budget_usd is None:
            ap.error("--mode live requires --budget-usd")
        report = run_live(budget_usd=args.budget_usd, repeats=args.repeats, split=args.split, limit=args.limit,
                          backend=args.backend, max_calls=args.max_calls, cache=args.cache)
    elif args.mode == "faults":
        report = run_faults(assert_zero_opaque=args.assert_zero_opaque_errors)
    else:
        report = run_offline(parse_binary=not args.no_binary_parse)
    if args.compare:
        try:
            baseline = json.loads(args.compare.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            ap.error(f"cannot read baseline scorecard: {exc}")
        report["comparison"] = compare_scorecards(report, baseline)
    if args.output:
        dump(args.output, report)
    print(json.dumps({k: report[k] for k in ("mode", "ok", "metrics")}, indent=2, ensure_ascii=False))
    if "comparison" in report:
        print(format_comparison(report["comparison"]))
        print(json.dumps({"comparison": report["comparison"]}, indent=2, ensure_ascii=False))
    if args.mode == "faults" and args.assert_zero_opaque_errors and report["metrics"]["opaque_errors"] > 0:
        print(f"FAIL: {report['metrics']['opaque_errors']} opaque error response(s)", file=sys.stderr)
        return 1
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
