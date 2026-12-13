"""ICAT (schematise/ICAT-version1, CC BY-SA 4.0; share-alike applies to derived work).
train.csv has only (text, target): a clause-like passage and a label 'contractclause' / 'notcontract'. It carries no
judgment id, judgment text or clause-to-judgment link, so NO dispute or attribution rows are made (the judgments are
in PDFs.zip, not parsed here). What maps cleanly: the 'contractclause' passages become clause_instance rows of one
synthetic corpus contract ("icat-train", contract_origin 'clause_corpus'), position = CSV row order, clause_type left NULL
(the label is binary, not a type). 'notcontract' rows are rejected as not_contract_clause, blank passages as empty_text."""
from collections import Counter

import pandas as pd

from pipeline import config
from pipeline.ingest.loaders.common import LoadResult, skip, upsert_clauses, upsert_contract, upsert_source

SOURCE_KIND = "icat"
LICENCE = "CC BY-SA 4.0"


def load(conn) -> LoadResult:
    p = config.raw_dir("icat") / "train.csv"
    if not p.exists():
        return skip(SOURCE_KIND)
    df = pd.read_csv(p, dtype=str)
    rejected, texts = Counter(), []
    for t, y in zip(df["text"], df["target"]):
        if y != "contractclause":
            rejected["not_contract_clause"] += 1
        elif not isinstance(t, str) or not t.strip():
            rejected["empty_text"] += 1
        else:
            texts.append(t)
    sid = upsert_source(conn, SOURCE_KIND, "hf:schematise/ICAT-version1", licence=LICENCE)
    cid = upsert_contract(conn, sid, "icat-train", "ICAT train.csv contract clauses", contract_origin="clause_corpus")
    upsert_clauses(conn, cid, [{"position": i, "text": t} for i, t in enumerate(texts)])
    return LoadResult.checked(SOURCE_KIND, len(df), len(texts), rejected)
