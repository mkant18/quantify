"""Run the loaders of one jurisdiction against the database and record raw / loaded / rejected per source in ingest_audit.
Loaders with no downloaded data log 'skipped: no data' and report 0 / 0 / 0. The graph is United States only: non-US sources
are quarantined (QUARANTINED_SOURCES; their raw data sits in data/quarantine/non_us/) and no jurisdiction here loads them.
--dry-run builds every row with the real loader code but writes nothing (no audit rows either) and needs no database."""
import argparse
import logging
from datetime import datetime, timezone

from pipeline.ingest.loaders import boards, cold_cases, contractual_events, corpora, courtlistener, cuad, edgar_ex10, expansion, fjc_idb
from pipeline.ingest.loaders.common import LoadResult, record_audit

LOADERS = {"fjc_idb": fjc_idb.load, "asbca": boards.load_asbca, "cbca": boards.load_cbca,
           "alea": corpora.load_alea, "acord": corpora.load_acord, "cuad": cuad.load, "edgar_ex10": edgar_ex10.load,
           "courtlistener": courtlistener.load, "contractual_events": contractual_events.load,
           "cap_caselaw": expansion.load_cap, "maud": expansion.load_maud, "edgar_litigation": expansion.load_edgar_litigation,
           "cold_cases": cold_cases.load}
US_SOURCES = ("fjc_idb", "asbca", "cbca", "cap_caselaw", "courtlistener", "contractual_events", "edgar_litigation", "cold_cases",
              "cuad", "edgar_ex10", "maud", "alea", "acord")
# Non-US sources, quarantined until a later jurisdiction iteration; never loaded into the graph.
QUARANTINED_SOURCES = {"uk_tna": "non-US; Open Justice Licence v2.0 excludes computational analysis",
                       "swiss_entscheidsuche": "non-US; mixed rcds/swiss_rulings and entscheidsuche.ch provenance",
                       "icat": "non-US (Indian contract clauses in adjudicated judgments)"}
# US sources whose upstream file is legitimately empty; I9 accepts raw_count == 0 only for these.
EMPTY_ALLOWED = {"cap_caselaw": "upstream file is 0 bytes (see data/MANIFEST.md)"}
JURISDICTIONS = {"US": US_SOURCES}


class DryConn:
    """Accepts and discards every statement; fake ids come back from RETURNING."""
    def execute(self, *a, **k): return self
    def fetchone(self): return (1,)
    def cursor(self): return self
    def executemany(self, *a, **k): pass
    def __enter__(self): return self
    def __exit__(self, *a): pass


def run(conn, *, run_id: str, jurisdiction: str = "US", only: list[str] | None = None, audit: bool = True) -> list[LoadResult]:
    """Load the sources of `jurisdiction` (all of them, or just `only`) and, if `audit`, write one ingest_audit row per source.
    Never commits."""
    if jurisdiction not in JURISDICTIONS:
        raise ValueError(f"unknown jurisdiction {jurisdiction!r}; expected one of {sorted(JURISDICTIONS)}")
    sources = JURISDICTIONS[jurisdiction]
    unknown = sorted(set(only or ()) - set(sources))
    if unknown:
        raise ValueError(f"sources {unknown} are not part of jurisdiction {jurisdiction}: {list(sources)}")
    results = []
    for name in sources:
        if only and name not in only:
            continue
        result = LOADERS[name](conn)
        result.check()
        if audit:
            record_audit(conn, run_id, result)
        results.append(result)
    return results


def format_table(results: list[LoadResult]) -> str:
    lines = [f"{'source':<22}{'raw':>10}{'loaded':>10}{'rejected':>10}  reasons"]
    for r in results:
        lines.append(f"{r.source_kind:<22}{r.raw_count:>10}{r.loaded_count:>10}{r.rejected_count:>10}  {r.rejected_reasons or ''}")
    lines.append(f"{'total':<22}{sum(r.raw_count for r in results):>10}{sum(r.loaded_count for r in results):>10}"
                 f"{sum(r.rejected_count for r in results):>10}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jurisdiction", choices=sorted(JURISDICTIONS), default="US")
    ap.add_argument("--only", nargs="+", metavar="SOURCE", help="load just these sources of the jurisdiction")
    ap.add_argument("--dry-run", action="store_true", help="build rows without writing; no database needed")
    ap.add_argument("--run-id", default=None, help="ingest_audit run id (default: load-<UTC timestamp>)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run_id = args.run_id or "load-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if args.dry_run:
        print(format_table(run(DryConn(), run_id=run_id, jurisdiction=args.jurisdiction, only=args.only, audit=False)) + "\n(dry run)")
        return 0
    from pipeline.db import connect

    with connect() as conn:
        print(format_table(run(conn, run_id=run_id, jurisdiction=args.jurisdiction, only=args.only)))
        conn.commit()
        for t in ("source", "contract", "clause_instance", "dispute", "outcome", "ingest_audit"):
            print(f"table {t}: {conn.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
