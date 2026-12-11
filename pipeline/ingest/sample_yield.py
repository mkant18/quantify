"""Empirical yield sampler for candidate contract-to-dispute and training/eval sources.

Never guesses yield: fetches small, rate-limited live samples, checks licence metadata,
and measures verbatim-clause quote rate, outcome rate, and dollar-amount rate.

Run:
    uv run python -m pipeline.ingest.sample_yield --output docs/evidence/2026-12-11-source-expansion/yield_samples.json
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import httpx

from pipeline import config
from pipeline.ingest import fetch

QUOTE_PAT = re.compile(
    r'(?:"[^"]{60,1200}"|“[^”]{60,1200}”|(?:Section|Article|Clause|Paragraph)\s+\d+(?:\.\d+)*[^.\n]{0,80}(?:provides?|states?|reads?)[^.\n]{0,40}:)',
    re.I,
)
CONTRACT_PAT = re.compile(
    r"\b(?:breach of contract|limitation of liability|liquidated damages|indemnif\w*|termination for convenience|"
    r"best efforts|commercially reasonable efforts|non-compete|exclusivity|change of control|material adverse effect|"
    r"force majeure|warranty|govern(?:ing|ed)\s+law|vertragsverletzung|obligationenrecht|schadenersatz|konventionalstrafe)\b",
    re.I,
)
OUTCOME_PAT = re.compile(
    r"\b(?:affirmed|reversed|remanded|judgment for|summary judgment|motion to dismiss|appeal is (?:sustained|denied)|"
    r"awarded|damages of|gutgeheissen|abgewiesen)\b",
    re.I,
)
DOLLAR_PAT = re.compile(r"(?:US\$|\$|CHF|EUR)\s?\d[\d,]*(?:\.\d+)?(?:\s*(?:million|billion|thousand))?", re.I)


def score_text(text: str) -> dict:
    return {
        "has_contract_term": bool(CONTRACT_PAT.search(text)),
        "has_verbatim_quote": bool(QUOTE_PAT.search(text)),
        "has_outcome": bool(OUTCOME_PAT.search(text)),
        "has_amount": bool(DOLLAR_PAT.search(text)),
        "chars": len(text),
    }


def probe_hf_datasets() -> dict:
    """Discover high-download contract/legal datasets on Hugging Face with commercial licences."""
    found = []
    seen = set()
    with httpx.Client(headers={"User-Agent": config.EDGAR_USER_AGENT}, timeout=30, follow_redirects=True) as c:
        for query in ("contract", "legalbench", "maud", "asbca", "swiss_rulings", "court opinion"):
            r = c.get("https://huggingface.co/api/datasets", params={"search": query, "sort": "downloads", "direction": -1, "limit": 15})
            if r.status_code != 200:
                continue
            for item in r.json():
                did = item.get("id")
                if not did or did in seen:
                    continue
                seen.add(did)
                tags = item.get("tags") or []
                lic = [t.split(":", 1)[1] for t in tags if t.startswith("license:")]
                found.append({
                    "id": did,
                    "downloads": item.get("downloads", 0),
                    "likes": item.get("likes", 0),
                    "lastModified": item.get("lastModified"),
                    "licenses": lic,
                    "gated": item.get("gated", False),
                })
    found.sort(key=lambda x: x["downloads"], reverse=True)
    return {"status": "ok", "count": len(found), "top_30": found[:30]}


def probe_courtlistener_s3() -> dict:
    from pipeline.ingest.sources import courtlistener as cl

    out = {}
    for fam in ("opinions", "opinion-clusters", "dockets", "fjc-integrated-database"):
        try:
            key, size = cl.latest(fam)
            out[fam] = {"latest_key": key, "size_gb": round(size / (1 << 30), 3)}
        except Exception as exc:
            out[fam] = {"error": str(exc)}
    return out


def probe_cap_sample() -> dict:
    """Sample known commercial-contract opinions from Harvard CAP static.case.law."""
    urls = [
        "https://static.case.law/f2d/601/cases/0609-01.json",
        "https://static.case.law/f2d/532/cases/0001-01.json",
        "https://static.case.law/f2d/635/cases/1081-01.json",
        "https://static.case.law/f3d/88/cases/0087-01.json",
        "https://static.case.law/ny-2d/74/cases/0487-01.json",
        "https://static.case.law/md/405/cases/0435-01.json",
    ]
    rows = []
    with httpx.Client(headers={"User-Agent": config.EDGAR_USER_AGENT}, timeout=30, follow_redirects=True) as c:
        for u in urls:
            try:
                r = c.get(u)
                if r.status_code != 200:
                    rows.append({"url": u, "status": r.status_code})
                    continue
                d = r.json()
                ops = d.get("casebody", {}).get("opinions") or []
                txt = "\n".join(o.get("text", "") for o in ops)
                rows.append({"url": u, "name": d.get("name_abbreviation"), "date": d.get("decision_date"), **score_text(txt)})
            except Exception as exc:
                rows.append({"url": u, "error": str(exc)})
    usable = sum(1 for r in rows if r.get("has_verbatim_quote") and r.get("has_outcome"))
    return {"status": "ok", "sampled": len(rows), "usable_verbatim_and_outcome": usable, "rows": rows}


def probe_swiss_entscheidsuche() -> dict:
    """Check entscheidsuche.ch public index & sample CH_BGer / ZH_HGer contract rulings."""
    with httpx.Client(headers={"User-Agent": config.EDGAR_USER_AGENT}, timeout=30, follow_redirects=True) as c:
        r = c.get("https://entscheidsuche.ch/docs/Index/")
        if r.status_code != 200:
            # Try status JSON endpoint
            r2 = c.get("https://entscheidsuche.ch/docs/status.json")
            return {"index_status": r.status_code, "status_json": r2.status_code, "sample": r2.text[:500]}
        # Look for CH_BGer and ZH_HGer json links
        links = re.findall(r'href="([^"]+\.json)"', r.text)
        return {"index_status": 200, "json_indexes_found": len(links), "sample_links": links[:15]}


def probe_uk_tna() -> dict:
    """Check UK National Archives Find Case Law Atom feed (Open Justice Licence)."""
    with httpx.Client(headers={"User-Agent": config.EDGAR_USER_AGENT}, timeout=30, follow_redirects=True) as c:
        r = c.get("https://caselaw.nationalarchives.gov.uk/atom.xml", params={"query": "breach of contract", "per_page": 5})
        if r.status_code != 200:
            return {"status": r.status_code}
        entries = re.findall(r"<title>([^<]+)</title>", r.text)
        return {"status": 200, "entries_found": max(0, len(entries) - 1), "sample_titles": entries[1:6]}


def probe_gao() -> dict:
    """Check GAO bid protest decisions public listing."""
    url = "https://www.gao.gov/legal/bid-protests"
    try:
        r = fetch.get(url, per_second=1.0)
        return {"status": r.status_code, "robots_allowed": fetch.allowed(url), "bytes": len(r.content)}
    except Exception as exc:
        return {"error": str(exc), "robots_allowed": fetch.allowed(url)}


def probe_edgar_sample() -> dict:
    """Sample 2024QTR1 master.idx using configured EDGAR_USER_AGENT."""
    from pipeline.ingest.sources import edgar_ex10

    agent = fetch.require_real_agent()
    r = fetch.get(edgar_ex10.master_url("2024QTR1"), per_second=10.0)
    rows = edgar_ex10.parse_master(r.text)
    by_form: dict[str, int] = {}
    for row in rows:
        by_form[row["form"]] = by_form.get(row["form"], 0) + 1
    return {
        "status": "ok",
        "agent_configured": bool(agent),
        "quarter": "2024QTR1",
        "total_10k_10q_8k_filings": len(rows),
        "by_form": by_form,
    }


def probe_legalbench_rag() -> dict:
    """Inspect zeroentropy-ai/legalbenchrag repo metadata and licence."""
    with httpx.Client(headers={"User-Agent": config.EDGAR_USER_AGENT}, timeout=30, follow_redirects=True) as c:
        lic = c.get("https://api.github.com/repos/zeroentropy-ai/legalbenchrag/license")
        readme = c.get("https://raw.githubusercontent.com/zeroentropy-ai/legalbenchrag/main/README.md")
        dropbox_links = re.findall(r"https://www\.dropbox\.com/[^\s\)\"']+", readme.text) if readme.status_code == 200 else []
        return {
            "repo_license": lic.json().get("license", {}).get("spdx_id") if lic.status_code == 200 else lic.status_code,
            "readme_status": readme.status_code,
            "dropbox_links_found": len(dropbox_links),
            "dropbox_links": dropbox_links[:3],
        }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Empirical yield sampler for candidate Quantify data sources")
    ap.add_argument("--output", type=Path, default=Path("docs/evidence/2026-12-11-source-expansion/yield_samples.json"))
    args = ap.parse_args(argv)

    probes = {
        "courtlistener_s3": probe_courtlistener_s3,
        "cap_sample": probe_cap_sample,
        "swiss_entscheidsuche": probe_swiss_entscheidsuche,
        "uk_tna": probe_uk_tna,
        "gao": probe_gao,
        "edgar_sample": probe_edgar_sample,
        "legalbench_rag": probe_legalbench_rag,
        "hf_datasets": probe_hf_datasets,
    }
    results = {"timestamp": datetime.now(timezone.utc).isoformat(), "probes": {}}
    for name, fn in probes.items():
        try:
            results["probes"][name] = fn()
        except Exception as exc:
            results["probes"][name] = {"error": f"{type(exc).__name__}: {exc}"}

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
