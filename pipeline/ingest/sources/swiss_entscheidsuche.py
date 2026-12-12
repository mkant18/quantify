"""Swiss open court decisions from entscheidsuche.ch (Federal Supreme Court CH_BGE/CH_BGer + cantonal courts).

Overview §7 dual-jurisdiction mandate (US + Switzerland). Filters for Swiss Obligationenrecht (OR)
contract disputes containing verbatim contract clauses or dispute holdings.

This is the optional CH track (load_all --jurisdiction CH) and is not part of the default US graph.
Rows written here carry "provenance": "entscheidsuche.ch". The 250 CH_BGer rows in the Swiss set come
from the Hugging Face dataset rcds/swiss_rulings, not from this module.

Run:
    uv run python -m pipeline.ingest.sources.swiss_entscheidsuche --dry-run
    uv run python -m pipeline.ingest.sources.swiss_entscheidsuche --self-test
    uv run python -m pipeline.ingest.sources.swiss_entscheidsuche --limit 100
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

from pipeline import config
from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "swiss_entscheidsuche"
INDEX_BASE = "https://entscheidsuche.ch/docs"
BUDGET = fetch.Budget(200 << 20)  # 200 MB cap

MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt=(
        "Two provenances. 250 CH_BGer rulings come from the Hugging Face dataset rcds/swiss_rulings, whose "
        "metadata conflicts (CC-BY-SA-4.0 vs CC-BY-4.0), so share-alike is applied conservatively. 7 CH_BGE "
        "rulings come from entscheidsuche.ch, official Swiss court publications."
    ),
    licence_url="https://entscheidsuche.ch/",
    accessed_date="2026-12-11",
    commercial_status="share_alike",
    byte_budget_bytes=200 << 20,
    streamable=True,
    has_verbatim_clauses=True,
)

# Swiss contract-law markers (German / French / Italian OR terms)
SWISS_CONTRACT_PAT = re.compile(
    r"\b(?:Obligationenrecht|Art\.\s*\d+\s*(?:OR|CO)|Vertragsverletzung|Konventionalstrafe|"
    r"Haftungsbeschränkung|Konkurrenzverbot|Schadenersatz|Kündigung|Kaufvertrag|Werkvertrag|"
    r"Auftrag|Mietvertrag|clause\s+pénale|violation\s+du\s+contrat|dommages-intérêts|résiliation)\b",
    re.I,
)


def parse_entscheid_json(meta: dict, body_html: str | None, url: str) -> dict | None:
    """Normalize an entscheidsuche.ch JSON metadata + HTML/text body into a dispute record."""
    if not isinstance(meta, dict):
        return None
    text = ""
    if body_html:
        text = BeautifulSoup(body_html, "html.parser").get_text("\n").strip()
    if not text:
        parts = []
        for k in ("Abstract", "Title", "Headnote", "Text"):
            v = meta.get(k)
            if isinstance(v, list):
                for item in v:
                    if isinstance(item, dict) and item.get("Text"):
                        parts.append(str(item["Text"]))
                    elif isinstance(item, str):
                        parts.append(item)
            elif isinstance(v, str) and v.strip():
                parts.append(v.strip())
        text = "\n\n".join(parts).strip()
    if not text:
        return None
    signatur = str(meta.get("Signatur") or meta.get("Spider") or "CH_BGE").strip()
    docket = str(meta.get("Num") or meta.get("ID") or "").strip()
    if not docket:
        return None
    date = str(meta.get("Datum") or "").strip() or None
    return {
        "forum": f"CH:{signatur}",
        "docket": docket,
        "decision_date": date,
        "url": url,
        "provenance": "entscheidsuche.ch",
        "text": text,
    }


def _list_links(url: str, ext: str) -> list[str]:
    r = fetch.get(url, per_second=2.0)
    BUDGET.spend(len(r.content))
    return [m for m in re.findall(r'href="([^"]+)"', r.text) if m.endswith(ext) and not m.startswith("?")]


def pull(limit: int = 80, courts: tuple[str, ...] = ("CH_BGE", "CH_BGer")) -> Path:
    dest_dir = config.raw_dir(SOURCE)
    out_path = dest_dir / "swiss_contract_rulings.jsonl"
    seen: set[str] = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    seen.add(json.loads(line)["docket"])
                except Exception:
                    pass

    kept = len(seen)
    with open(out_path, "a", encoding="utf-8") as fh:
        for court in courts:
            if kept >= limit:
                break
            try:
                json_files = _list_links(f"{INDEX_BASE}/{court}/", ".json")
            except Exception:
                continue
            # Prefer newest rulings first
            for jf in reversed(json_files):
                if kept >= limit:
                    break
                jurl = f"{INDEX_BASE}/{court}/{jf}"
                try:
                    jr = fetch.get(jurl, per_second=3.0)
                    BUDGET.spend(len(jr.content))
                    meta = jr.json()
                except Exception:
                    continue
                docket = str(meta.get("Num") or meta.get("ID") or jf[:-5]).strip()
                if docket in seen:
                    continue
                body_html = None
                html_ref = (meta.get("HTML") or {}).get("Datei") if isinstance(meta.get("HTML"), dict) else None
                if html_ref:
                    try:
                        hr = fetch.get(f"{INDEX_BASE}/{court}/{html_ref}", per_second=3.0)
                        BUDGET.spend(len(hr.content))
                        body_html = hr.text
                    except Exception:
                        pass
                rec = parse_entscheid_json(meta, body_html, jurl)
                if not rec or not SWISS_CONTRACT_PAT.search(rec["text"]):
                    continue
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                seen.add(rec["docket"])
                kept += 1
    return out_path


def self_test() -> None:
    meta = {"Signatur": "CH_BGE", "Num": "BGE 145 III 20", "Datum": "2019-01-15"}
    html = '<html><body><p>Gemäss Art. 97 OR gilt: "Die Haftung ist auf den Vertragswert beschränkt." Beschwerde abgewiesen.</p></body></html>'
    rec = parse_entscheid_json(meta, html, "https://entscheidsuche.ch/docs/CH_BGE/test.json")
    assert rec is not None
    assert rec["forum"] == "CH:CH_BGE"
    assert rec["docket"] == "BGE 145 III 20"
    assert SWISS_CONTRACT_PAT.search(rec["text"])
    assert parse_entscheid_json({}, None, "https://entscheidsuche.ch/x") is None
    print("swiss_entscheidsuche self-test ok")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--limit", type=int, default=80)
    args = ap.parse_args(argv)
    if args.self_test:
        self_test()
        return
    if args.dry_run:
        print(f"would pull up to {args.limit} Swiss OR contract rulings into {config.RAW_DIR / SOURCE}")
        return
    p = pull(limit=args.limit)
    lines = sum(1 for l in p.read_text(encoding="utf-8").splitlines() if l.strip()) if p.exists() else 0
    print(f"swiss_entscheidsuche: {lines} rulings stored in {p}")


if __name__ == "__main__":
    main()
