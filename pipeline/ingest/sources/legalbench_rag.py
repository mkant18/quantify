"""LegalBench-RAG (zeroentropy-ai/legalbenchrag via HF Apache-2.0 mirror + MAUD) — component-level licence-segregated ingester.

Resolution of prior block:
- LegalBench-RAG bundles sub-corpora with distinct licences:
    1. CUAD        -> CC BY 4.0 (commercial-clean -> INGESTED)
    2. MAUD        -> CC BY 4.0 (commercial-clean -> INGESTED)
    3. PrivacyQA   -> research/mixed (quarantined unless --allow-noncommercial)
    4. ContractNLI -> CC BY-NC-SA 4.0 (non-commercial -> quarantined unless --allow-noncommercial)
- Downloads ONLY the commercial-clean `CUAD` golden set & corpus from Hugging Face
  (`ldasd/legalbench-rag-bilingual_v1_public`, Apache-2.0) via `huggingface_hub` (never touching
  `contractnli` unless `--allow-noncommercial` is set), and outputs a verified tune-only JSONL.

Run:
    uv run python -m pipeline.ingest.sources.legalbench_rag --dry-run
    uv run python -m pipeline.ingest.sources.legalbench_rag --self-test
    uv run python -m pipeline.ingest.sources.legalbench_rag
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

from huggingface_hub import snapshot_download

from pipeline import config
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "legalbench_rag"
HF_MIRROR_REPO = "ldasd/legalbench-rag-bilingual_v1_public"

CLEAN_SUBCORPORA = frozenset({"cuad", "maud"})
QUARANTINED_SUBCORPORA = frozenset({"contractnli", "privacy_qa"})

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt=(
        "MIT (zeroentropy-ai/legalbenchrag) & Apache-2.0 (HF mirror ldasd/legalbench-rag-bilingual_v1_public); "
        "component-segregated ingest keeps ONLY CC BY 4.0 sub-corpora (CUAD, MAUD) by default; "
        "ContractNLI (CC BY-NC-SA 4.0) and PrivacyQA are quarantined behind --allow-noncommercial."
    ),
    licence_url="https://huggingface.co/datasets/ldasd/legalbench-rag-bilingual_v1_public",
    accessed_date="2026-12-11",
    commercial_status="pass",
    byte_budget_bytes=500 << 20,
    streamable=False,
    has_verbatim_clauses=False,
)


_REF_KEYS = frozenset({"corpus", "subcorpus", "dataset", "file_path", "path", "doc_id", "source"})
_ROW_LIST_KEYS = ("relevant_passages", "snippets", "contexts", "relevant_docs", "ground_truth", "gold")


def _squash(s: str) -> str:
    """Lowercase with every non-alphanumeric removed, so contract_nli / contract-nli / Contract NLI all match one marker."""
    return re.sub(r"[^a-z0-9]", "", s.lower())


def classify_subcorpus(path_or_name: str) -> str:
    """Fail closed: any quarantined marker anywhere in the ref wins over a clean marker in the same ref.

    Quarantine markers are checked first, on the separator-stripped form, so `contractnli/cuad_nda.txt`
    and `privacy_qa/cuad.txt` are quarantined, not CUAD. Only then are cuad / maud matched.
    """
    squashed = _squash(path_or_name)
    if "contractnli" in squashed:
        return "contractnli"
    if "privacy" in squashed:
        return "privacy_qa"
    low = path_or_name.lower()
    if "cuad" in low:
        return "cuad"
    if "maud" in low:
        return "maud"
    return "unknown"


def allowed_subcorpora(*, allow_noncommercial: bool = False) -> frozenset[str]:
    """CC BY sub-corpora always; the non-commercial ones (ContractNLI, PrivacyQA) only when explicitly requested."""
    return (CLEAN_SUBCORPORA | QUARANTINED_SUBCORPORA) if allow_noncommercial else CLEAN_SUBCORPORA


def _add_ref_value(v: object, refs: list[str]) -> None:
    if isinstance(v, str) and v.strip():
        refs.append(v)
    elif isinstance(v, list):
        refs.extend(x for x in v if isinstance(x, str) and x.strip())


def _collect_refs(node: object, refs: list[str]) -> None:
    """Walk a nested dict/list at any depth: identifier-keyed strings, and bare strings held in lists."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in _REF_KEYS:
                _add_ref_value(v, refs)
            if isinstance(v, (dict, list)):
                _collect_refs(v, refs)
    elif isinstance(node, list):
        for item in node:
            if isinstance(item, str):
                _add_ref_value(item, refs)
            elif isinstance(item, (dict, list)):
                _collect_refs(item, refs)


def _row_refs(row: dict) -> list[str]:
    """Every file path, corpus name or source string that identifies the sub-corpus of a query row, at any depth."""
    refs: list[str] = []
    for k in _REF_KEYS:
        _add_ref_value(row.get(k), refs)
    notes = row.get("notes")
    if isinstance(notes, str) and "sources=" in notes:
        refs.extend(part.split("@", 1)[0] for part in notes.split("sources=", 1)[1].split(";"))
    for key in _ROW_LIST_KEYS:
        val = row.get(key)
        if val is not None:
            _collect_refs(val, refs)
    return refs


def _row_allowed(row: dict, allowed: frozenset[str]) -> tuple[bool, str]:
    """Return (is_allowed, subcorpus). Allowed only if every sub-corpus the row references is allowed.

    A row that references no known sub-corpus is rejected.
    """
    subs = {classify_subcorpus(r) for r in _row_refs(row)} - {"unknown"}
    if not subs:
        return False, "unknown"
    return subs.issubset(allowed), sorted(subs)[0]


def _snippets_allowed(snippets: list, allowed: frozenset[str]) -> bool:
    """Every ref in the snippets must be an allowed sub-corpus; an unidentifiable snippet is rejected."""
    subs = {classify_subcorpus(r) for r in _row_refs({"snippets": snippets})}
    return bool(subs) and subs <= allowed


def extract_clean_benchmark(zip_path: Path, out_dir: Path, *, allow_noncommercial: bool = False) -> dict:
    """Extract LegalBench-RAG zip, segregating commercial-clean vs quarantined sub-corpora."""
    allowed = allowed_subcorpora(allow_noncommercial=allow_noncommercial)
    out_dir.mkdir(parents=True, exist_ok=True)
    clean_jsonl = out_dir / "legalbench_rag_clean.jsonl"
    counts = {"kept_queries": 0, "skipped_quarantined_queries": 0, "kept_files": 0, "skipped_quarantined_files": 0}

    with zipfile.ZipFile(zip_path, "r") as zf, open(clean_jsonl, "w", encoding="utf-8") as out_fh:
        for info in zf.infolist():
            if info.is_dir():
                continue
            sub = classify_subcorpus(info.filename)
            if sub not in allowed:
                counts["skipped_quarantined_files"] += 1
                continue
            if info.filename.endswith(".json") and "benchmark" in info.filename.lower():
                data = json.loads(zf.read(info.filename).decode("utf-8"))
                tests = data.get("tests") if isinstance(data, dict) else (data if isinstance(data, list) else [])
                for t in tests:
                    if not isinstance(t, dict):
                        continue
                    query = str(t.get("query") or "").strip()
                    snippets = t.get("snippets") or []
                    if snippets and not _snippets_allowed(snippets, allowed):
                        counts["skipped_quarantined_queries"] += 1
                        continue
                    if not query:
                        continue
                    row = {"source": "legalbench_rag", "subcorpus": sub, "licence": "CC-BY-4.0", "query": query, "snippets": snippets}
                    out_fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                    counts["kept_queries"] += 1
                counts["kept_files"] += 1
            elif info.filename.endswith(".txt"):
                target = out_dir / "corpus" / sub / Path(info.filename).name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(info.filename))
                counts["kept_files"] += 1
    return counts


def pull(allow_noncommercial: bool = False) -> dict:
    dest = config.raw_dir(SOURCE)
    allowed = allowed_subcorpora(allow_noncommercial=allow_noncommercial)
    patterns = ["README.md", "golden_set/en/contract.legalbench.jsonl", "corpus/en/cuad/*"]
    if allow_noncommercial:
        patterns.append("corpus/en/contractnli/*")
    snapshot_download(
        repo_id=HF_MIRROR_REPO,
        repo_type="dataset",
        local_dir=str(dest),
        allow_patterns=patterns,
    )
    golden = dest / "golden_set" / "en" / "contract.legalbench.jsonl"
    clean_jsonl = dest / "legalbench_rag_clean.jsonl"
    cuad_dir = dest / "corpus" / "en" / "cuad"
    cuad_files = sorted(cuad_dir.glob("*.txt")) if cuad_dir.exists() else []
    kept, skipped = 0, 0
    if golden.exists():
        with open(clean_jsonl, "w", encoding="utf-8") as out_fh:
            for line in golden.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                ok, sub = _row_allowed(row, allowed)
                if not ok:
                    skipped += 1
                    continue
                query = str(row.get("query") or row.get("question") or "").strip()
                if not query:
                    continue
                lic = "CC-BY-4.0" if sub in CLEAN_SUBCORPORA else "CC-BY-NC-SA-4.0"
                out_fh.write(json.dumps({
                    "source": "legalbench_rag",
                    "subcorpus": sub,
                    "licence": lic,
                    "query": query,
                    "relevant_passages": row.get("relevant_passages") or [],
                }, ensure_ascii=False) + "\n")
                kept += 1
    return {"kept_queries": kept, "skipped_quarantined_queries": skipped, "cuad_corpus_docs": len(cuad_files)}


def self_test() -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        zp = Path(td) / "mock.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            zf.writestr("benchmarks/cuad.json", json.dumps({"tests": [{"query": "What is the cap?", "snippets": [{"file_path": "cuad/a.txt", "span": [0, 10]}]}]}))
            zf.writestr("benchmarks/contractnli.json", json.dumps({"tests": [{"query": "NC query", "snippets": [{"file_path": "contractnli/b.txt", "span": [0, 10]}]}]}))
            zf.writestr("corpus/cuad/a.txt", "Liability cap clause text.")
            zf.writestr("corpus/contractnli/b.txt", "Non-commercial NDA text.")
        out = Path(td) / "out"
        stats = extract_clean_benchmark(zp, out, allow_noncommercial=False)
        assert stats["kept_queries"] == 1
        assert stats["skipped_quarantined_files"] == 2
        assert (out / "corpus" / "cuad" / "a.txt").exists()
        assert not (out / "corpus" / "contractnli").exists()
    print("legalbench_rag self-test ok")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print status; no network")
    ap.add_argument("--self-test", action="store_true", help="run offline licence-segregation test")
    ap.add_argument("--allow-noncommercial", action="store_true", help="include NC sub-corpora (default OFF)")
    args = ap.parse_args(argv)
    if args.self_test:
        self_test()
        return
    if args.dry_run:
        print(f"legalbench_rag: clean subcorpora={sorted(CLEAN_SUBCORPORA)}, quarantined={sorted(QUARANTINED_SUBCORPORA)}")
        return
    stats = pull(allow_noncommercial=args.allow_noncommercial)
    print(f"legalbench_rag: {json.dumps(stats)}")


if __name__ == "__main__":
    main()
