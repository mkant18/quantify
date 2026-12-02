"""ICAT (schematise/ICAT-version1, CC BY-SA 4.0; share-alike applies to derived work).
train.csv has only (text, target): a clause-like passage and a label 'contractclause' / 'notcontract'. It carries no
judgment id, judgment text or clause-to-judgment link, so NO dispute or attribution rows are made (the judgments are
in PDFs.zip, not parsed here). What maps cleanly: the 'contractclause' passages become clause_instance rows of one
synthetic corpus contract ("icat-train", is_corpus true), position = CSV row order, clause_type left NULL (the label
is binary, not a type). 'notcontract' rows are dropped."""
import pandas as pd

from pipeline import config
from pipeline.ingest.loaders.common import skip, upsert_clauses, upsert_contract, upsert_source

LICENCE = "CC BY-SA 4.0"


def load(conn) -> int:
    p = config.raw_dir("icat") / "train.csv"
    if not p.exists():
        return skip("icat")
    df = pd.read_csv(p, dtype=str)
    texts = [t for t, y in zip(df["text"], df["target"]) if y == "contractclause" and isinstance(t, str) and t.strip()]
    sid = upsert_source(conn, "icat", "hf:schematise/ICAT-version1", licence=LICENCE)
    cid = upsert_contract(conn, sid, "icat-train", "ICAT train.csv contract clauses", is_corpus=True)
    return upsert_clauses(conn, cid, [{"position": i, "text": t} for i, t in enumerate(texts)])
