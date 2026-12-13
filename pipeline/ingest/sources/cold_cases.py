"""harvard-lil/cold-cases on Hugging Face: US court opinions, filtered to civil/commercial contract disputes.

Licence (HF card tag license:cc0-1.0): CC0 1.0 Universal; the opinions are public court decisions.

Pull: download SHARDS (3 of the 32 parquet shards, about 3 GB; shards are randomly partitioned),
stream each shard's rows, keep the opinions that pass `classify` (all US federal and state courts;
contract or commercial terms present; clear non-contract domains excluded) and write them to
data/raw/cold_cases/<shard>.jsonl with provenance (shard, row id, court, date, url). Per-shard filter
counts go to data/raw/cold_cases/<shard>.stats.json. The shard parquet files stay in _shards/.

  uv run python -I -m pipeline.ingest.sources.cold_cases --dry-run
  uv run python -I -m pipeline.ingest.sources.cold_cases --self-test
  uv run python -I -m pipeline.ingest.sources.cold_cases
  uv run python -I -m pipeline.ingest.sources.cold_cases --restat   # re-apply a changed filter to the pulled shards
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import HfApi, hf_hub_download

from pipeline import config
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "cold_cases"
REPO_ID = "harvard-lil/cold-cases"
SHARDS = (0, 11, 22)
MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="CC0 1.0 Universal (HF card tag: license:cc0-1.0); public US court decisions.",
    licence_url="https://huggingface.co/datasets/harvard-lil/cold-cases",
    accessed_date="2026-12-11",
    commercial_status="pass",
    byte_budget_bytes=4 << 30,
    streamable=False,
    has_verbatim_clauses=False,
)

# Federal appellate (incl. Federal Circuit), district, bankruptcy, special (Court of Federal Claims, ...) and
# every state court level. Tribal, territory, military, committee, international and test courts are out.
US_COURT_TYPES = frozenset({"F", "FD", "FB", "FBP", "FS", "S", "SA", "ST", "SS"})
HEAD_CHARS = 3000
MIN_CONTRACT_TERMS = 4

CONTRACT_TERMS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.I) for p in (
        r"breach(?:ed|es)? of (?:the |a |an |their |its )?(?:\w+ ){0,2}(?:contract|agreement|lease|warrant)",
        r"\bbreach of contract\b",
        r"\bcontractual\b",
        r"\bindemnif\w*",
        r"\blimitation of liability\b|\blimit(?:s|ing)? (?:its |their )?liability\b",
        r"\bwarrant(?:y|ies)\b",
        r"\btermination (?:clause|provision|for (?:cause|convenience))\b|\bterminat(?:e|ed|ion) (?:of )?the (?:agreement|contract|lease)\b",
        r"\bliquidated damages\b",
        r"\bmerger clause\b|\bintegration clause\b|\bentire agreement\b|\bparol evidence\b",
        r"\blease\b|\blessor\b|\blessee\b|\blandlord\b|\btenant\b",
        r"\blicen[sc]e agreement\b|\blicensor\b|\blicensee\b",
        r"\bpurchase (?:agreement|and sale agreement|order)\b|\bsale of goods\b",
        r"\bsubcontract\w*",
        r"\bnon-?compet\w*|\bnon-?solicit\w*|\brestrictive covenant\b",
        r"\bexclusiv(?:e|ity) (?:agreement|dealing|rights?|provision|clause)\b",
        r"\b(?:agreement|contract) (?:provides?|provided|states?|stated|required?|obligat\w*)\b",
        r"\bclause\b|\bprovision of the (?:agreement|contract)\b",
        r"\bconsideration\b.{0,60}\b(?:agreement|contract|promise)\b",
        r"\bpromissory (?:estoppel|note)\b|\bunjust enrichment\b|\bquantum meruit\b",
        r"\bdistribut(?:or|orship)\b|\bfranchis(?:e|or|ee)\b|\bjoint venture\b|\bsupply (?:agreement|contract)\b",
        r"\bservices? agreement\b|\bmaster agreement\b|\bconstruction contract\b|\bemployment agreement\b",
        r"\binsurance polic(?:y|ies)\b.{0,80}\b(?:exclusion|coverage)\b",
    )
)
NON_CONTRACT_DOMAINS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.I) for p in (
        r"\bhabeas corpus\b|\bpost-?conviction\b|\bcertificate of appealability\b|\b28 U\.?S\.?C\.? ?§? ?2(?:254|255)\b",
        r"\bindict(?:ed|ment)\b|\bcriminal (?:defendant|case|appeal|prosecution|conviction)\b|\bsentenc(?:e|ed|ing) (?:hearing|guidelines)\b|\bguilty plea\b|\bwas convicted\b|\bpleaded guilty\b",
        r"\bdissolution of (?:the )?marriage\b|\bdivorce\b|\bchild (?:custody|support)\b|\balimony\b|\bparental rights\b|\bvisitation\b",
        r"\bimmigration judge\b|\bBoard of Immigration Appeals\b|\bremoval proceedings\b|\bpetition for review of an order of removal\b|\basylum\b|\bdeportation\b|\bnaturalization\b",
        r"\bSocial Security (?:Administration|disability)\b|\bdisability insurance benefits\b|\bsupplemental security income\b|\bAdministrative Law Judge\b.{0,80}\bdisab",
    )
)
NON_CONTRACT_CAPTION = re.compile(
    r"^(?:the )?(?:people|state|commonwealth)(?: of [a-z.' ]+?)? v\.|^(?:in re|matter of) (?:the )?(?:marriage|custody|adoption)\b", re.I)
CRIMINAL_CAPTION = re.compile(r"^\s*United States v\.|\bv\. (?:the )?(?:State|People|Commonwealth)(?: of [\w .']+)?\s*$", re.I)
TAX_CAPTION = re.compile(r"\bv\. Commissioner\b", re.I)
BREACH = re.compile(
    r"breach(?:ed|es)? of (?:the |a |an |their |its )?(?:\w+ ){0,2}(?:contract|agreement|lease|warrant)|\bbreach of contract\b"
    r"|\bbreached (?:the |a |an |their |its )?(?:\w+ ){0,2}(?:contract|agreement|lease)", re.I)
GOVERNMENT_CONTRACT = re.compile(
    r"\bTucker Act\b|\bContract Disputes Act\b|\bMiller Act\b|\bFederal Acquisition Regulation\b|\bcontracting officer\b"
    r"|\bgovernment contract\w*|\bArmed Services Board\b", re.I)
# Domains scanned over the whole opinion: (pattern, minimum hits, minimum hits per 10,000 characters). A domain excludes
# the opinion only when its hits also outnumber twice the breach-of-contract hits, i.e. the dispute is not centrally contractual.
DOMAIN_SIGNALS: dict[str, tuple[re.Pattern[str], int, int]] = {
    name: (re.compile(p, re.I), hits, density) for name, (p, hits, density) in {
        "criminal": (r"\bindict(?:ed|ment)s?\b|\bconvicted\b|\bsentenc(?:e|ed|ing)\b|\bguilty (?:plea|verdict)|\bpleaded guilty\b|\bhabeas corpus\b"
                     r"|\bpenal code\b|\bcriminal (?:defendant|case|appeal|prosecution|conviction|trial|charges?)\b|\bmotion to suppress\b", 4, 3),
        "tax": (r"\bTax Court\b|\bCommissioner of Internal Revenue\b|\bnotice of deficiency\b|\bInternal Revenue Code\b|\bI\.R\.C\.|\bIRS\b"
                r"|\bincome tax deficienc", 4, 3),
        "prison": (r"\b42 U\.?S\.?C\.? ?§? ?1983\b|\bsection 1983\b|\bEighth Amendment\b|\b(?:inmates?|prisoners?)\b|\bprison conditions\b"
                   r"|\bdepartment of corrections\b", 5, 3),
        "family": (r"\bpalimony\b|\bdivorce\b|\bdissolution of (?:the )?marriage\b|\bchild custody\b|\bcustody of\b|\balimony\b"
                   r"|\bmarital (?:property|relationship|home)\b|\bmeretricious\b|\bchild support\b|\bcohabit\w*", 3, 2),
        "land_use": (r"\bzoning\b|\brent control\b|\bland[- ]use\b|\bplanning commission\b", 5, 3),
        "discrimination": (r"\bTitle VII\b|\b(?:42 U\.?S\.?C\.? ?§? ?|section )1981\b|\bEqual Employment Opportunity Commission\b|\bEEOC\b"
                           r"|\bAge Discrimination in Employment\b|\bdisparate (?:treatment|impact)\b|\bhostile work environment\b", 4, 3),
        "water_rights": (r"\bwater rights?\b|\briparian\b|\bprior appropriation\b", 3, 2),
        "erisa": (r"\bERISA\b|\bEmployee Retirement Income Security Act\b|\bplan administrator\b", 4, 3),
    }.items()
}


def classify(*, court_type: str | None, case_name: str | None, nature_of_suit: str | None, text: str | None) -> str | None:
    """Why an opinion is rejected, or None when it is a US civil/commercial contract opinion.

    Reasons: non_us (court type outside US_COURT_TYPES), empty_text, filtered_non_contract (see `exclusion`).
    """
    if court_type not in US_COURT_TYPES:
        return "non_us"
    if not (text or "").strip():
        return "empty_text"
    return "filtered_non_contract" if exclusion(case_name=case_name, nature_of_suit=nature_of_suit, text=text) else None


def exclusion(*, case_name: str | None, nature_of_suit: str | None, text: str) -> str | None:
    """The non-contract domain of a US opinion, or None when it is a civil/commercial contract opinion.

    Domains: a criminal or tax caption ("United States v.", "v. State/People/Commonwealth", "v. Commissioner") unless the text
    shows government-contract or a clearly contractual dispute; a clear domain in the caption or the first HEAD_CHARS
    characters; a DOMAIN_SIGNALS domain dominating the whole opinion; fewer than MIN_CONTRACT_TERMS contract terms ("no_contract_terms").
    """
    name = (case_name or "").strip()
    head = f"{name}\n{nature_of_suit or ''}\n{text[:HEAD_CHARS]}"
    if NON_CONTRACT_CAPTION.search(name) or any(p.search(head) for p in NON_CONTRACT_DOMAINS):
        return "head"
    if sum(1 for p in CONTRACT_TERMS if p.search(text)) < MIN_CONTRACT_TERMS:
        return "no_contract_terms"
    breach = len(BREACH.findall(text))
    hits = {d: len(p.findall(text)) for d, (p, _, _) in DOMAIN_SIGNALS.items()}
    if TAX_CAPTION.search(name):
        return "tax"
    if CRIMINAL_CAPTION.search(name) and len(GOVERNMENT_CONTRACT.findall(text)) < 2 and not (breach >= 5 and hits["criminal"] < breach):
        return "criminal"
    for domain, (_, min_hits, min_density) in DOMAIN_SIGNALS.items():
        n = hits[domain]
        if n >= min_hits and n * 10_000 >= min_density * len(text) and n > 2 * breach:
            return domain
    return None


def opinion_text(opinions: list[dict] | None) -> str:
    """The non-empty opinion texts of one case, in stored order, separated by a blank line."""
    return "\n\n".join(o["opinion_text"].strip() for o in opinions or [] if (o.get("opinion_text") or "").strip())


def record(shard: str, row: dict, text: str) -> dict:
    """One filtered case with its provenance."""
    return {
        "shard": shard,
        "id": row["id"],
        "court": row["court_short_name"],
        "court_full_name": row["court_full_name"],
        "court_type": row["court_type"],
        "jurisdiction": row["court_jurisdiction"],
        "date_filed": row["date_filed"].isoformat() if row["date_filed"] else None,
        "url": f"https://www.courtlistener.com/opinion/{row['id']}/{row['slug'] or 'case'}/",
        "case_name": row["case_name"] or row["case_name_short"],
        "nature_of_suit": row["nature_of_suit"],
        "text": text,
    }


COLUMNS = ["id", "date_filed", "slug", "case_name", "case_name_short", "nature_of_suit", "opinions",
           "court_short_name", "court_full_name", "court_type", "court_jurisdiction"]


def shard_file(index: int) -> str:
    names = [s.rfilename for s in HfApi().dataset_info(REPO_ID).siblings if s.rfilename.startswith(f"part-{index:05d}-")]
    if len(names) != 1:
        raise SystemExit(f"expected one shard {index:05d} in {REPO_ID}, found {names}")
    return names[0]


def filter_shard(parquet: Path, out_dir: Path, batch_rows: int = 500) -> dict:
    """Stream one shard; write kept cases to <shard>.jsonl and the counts to <shard>.stats.json."""
    shard = parquet.name.split("-")[0] + "-" + parquet.name.split("-")[1]
    counts: Counter = Counter()
    tmp = out_dir / f"{shard}.jsonl.part"
    with open(tmp, "w", encoding="utf-8") as fh:
        for batch in pq.ParquetFile(parquet).iter_batches(batch_size=batch_rows, columns=COLUMNS):
            for row in batch.to_pylist():
                counts["scanned"] += 1
                text = opinion_text(row["opinions"])
                reason = classify(court_type=row["court_type"], case_name=row["case_name"],
                                  nature_of_suit=row["nature_of_suit"], text=text)
                if reason:
                    counts[reason] += 1
                    continue
                counts["kept"] += 1
                fh.write(json.dumps(record(shard, row, text), ensure_ascii=False) + "\n")
    tmp.rename(out_dir / f"{shard}.jsonl")
    stats = {"shard": shard, **counts}
    (out_dir / f"{shard}.stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    return stats


def restat(out_dir: Path) -> list[dict]:
    """Re-apply the current filter to the kept cases of every shard and record the outcome in <shard>.stats.json:
    "kept" is what still passes, "refiltered" counts the cases the stricter filter removed, by domain."""
    result = []
    for path in sorted(out_dir.glob("part-*.jsonl")):
        stats_path = path.with_suffix(".stats.json")
        stats = json.loads(stats_path.read_text(encoding="utf-8"))
        stats["kept"] = stats.get("kept_at_pull", stats["kept"])
        refiltered: Counter = Counter()
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                if classify(court_type=r["court_type"], case_name=r["case_name"], nature_of_suit=r["nature_of_suit"], text=r["text"]):
                    refiltered[exclusion(case_name=r["case_name"], nature_of_suit=r["nature_of_suit"], text=r["text"]) or "other"] += 1
        stats.update(kept_at_pull=stats["kept"], kept=stats["kept"] - sum(refiltered.values()), refiltered=dict(sorted(refiltered.items())))
        stats_path.write_text(json.dumps(stats, indent=1), encoding="utf-8")
        result.append(stats)
    return result


def pull() -> list[dict]:
    out = config.raw_dir(SOURCE)
    shards_dir = out / "_shards"
    stats = []
    for i in SHARDS:
        name = shard_file(i)
        local = hf_hub_download(REPO_ID, name, repo_type="dataset", local_dir=str(shards_dir))
        stats.append(filter_shard(Path(local), out))
        print(f"cold_cases: {stats[-1]}", flush=True)
    return stats


def self_test() -> None:
    contract = "The agreement provides indemnification. Breach of contract: the warranty and the lease clause fail."
    assert classify(court_type="SA", case_name="Acme v. Beta", nature_of_suit=None, text=contract) is None
    assert classify(court_type="FD", case_name="Acme v. Beta", nature_of_suit=None, text=contract) is None
    assert classify(court_type="I", case_name="x", nature_of_suit=None, text=contract) == "non_us"
    assert classify(court_type="FD", case_name="x", nature_of_suit=None, text="  ") == "empty_text"
    assert classify(court_type="S", case_name="State v. Roe", nature_of_suit=None, text=contract) == "filtered_non_contract"
    print("cold_cases self-test ok")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--restat", action="store_true", help="re-apply the filter to the pulled shards and rewrite their stats")
    args = ap.parse_args(argv)
    if args.restat:
        for s in restat(config.raw_dir(SOURCE)):
            print(f"cold_cases: {s}")
        return
    if args.self_test:
        self_test()
        return
    if args.dry_run:
        print(f"would download shards {SHARDS} of {REPO_ID} into {config.RAW_DIR / SOURCE / '_shards'} and filter them")
        return
    totals = Counter()
    for s in pull():
        totals.update({k: v for k, v in s.items() if k != "shard"})
    print(f"cold_cases: {dict(totals)}")


if __name__ == "__main__":
    main()
