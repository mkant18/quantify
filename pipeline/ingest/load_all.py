"""Run every loader against the database. Loaders with no downloaded data log 'skipped: no data'.
--dry-run builds every row with the real loader code but writes nothing and needs no database."""
import logging
import sys

from pipeline.ingest.loaders import boards, contractual_events, corpora, courtlistener, cuad, edgar_ex10, fjc_idb, icat

LOADERS = {"fjc_idb": fjc_idb.load, "asbca": boards.load_asbca, "cbca": boards.load_cbca,
           "alea": corpora.load_alea, "acord": corpora.load_acord, "cuad": cuad.load, "edgar_ex10": edgar_ex10.load,
           "courtlistener": courtlistener.load, "icat": icat.load, "contractual_events": contractual_events.load}


class DryConn:
    """Accepts and discards every statement; fake ids come back from RETURNING."""
    def execute(self, *a, **k): return self
    def fetchone(self): return (1,)
    def cursor(self): return self
    def executemany(self, *a, **k): pass
    def __enter__(self): return self
    def __exit__(self, *a): pass


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if "--dry-run" in sys.argv:
        for name, fn in LOADERS.items():
            print(f"{name}: {fn(DryConn())} rows (dry run)")
        raise SystemExit
    from pipeline.db import connect

    with connect() as conn:
        for name, fn in LOADERS.items():
            print(f"{name}: {fn(conn)} rows")
        conn.commit()
        for t in ("source", "contract", "clause_instance", "dispute", "outcome"):
            print(f"table {t}: {conn.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
