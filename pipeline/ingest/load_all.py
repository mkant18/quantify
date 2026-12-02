"""Run every loader against the database. Loaders with no downloaded data log 'skipped: no data'."""
import logging

from pipeline.db import connect
from pipeline.ingest.loaders import boards, corpora, edgar_ex10, fjc_idb

LOADERS = {"fjc_idb": fjc_idb.load, "asbca": boards.load_asbca, "cbca": boards.load_cbca,
           "alea": corpora.load_alea, "acord": corpora.load_acord, "edgar_ex10": edgar_ex10.load}

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with connect() as conn:
        for name, fn in LOADERS.items():
            print(f"{name}: {fn(conn)} rows")
        conn.commit()
        for t in ("source", "contract", "clause_instance", "dispute", "outcome"):
            print(f"table {t}: {conn.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
