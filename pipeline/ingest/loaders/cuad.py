"""CUAD: raw/cuad/data.zip -> CUADv1.json (SQuAD layout: one paragraph per contract, questions id '<title>__<Label>').
One real contract per title; one clause_instance per labelled answer span (clause_type = CUAD label, span = char offsets)."""
import json
import zipfile

from pipeline import config
from pipeline.ingest.loaders.common import skip, upsert_clauses, upsert_contract, upsert_source


def contract_clauses(paragraph: dict) -> list[dict]:
    ctx, spans = paragraph["context"], set()
    for q in paragraph["qas"]:
        label = q["id"].rsplit("__", 1)[1]
        for a in q["answers"]:
            spans.add((a["answer_start"], a["answer_start"] + len(a["text"]), label))
    return [{"position": i, "text": ctx[s:e], "start": s, "end": e, "clause_type": label}
            for i, (s, e, label) in enumerate(sorted(spans))]


def load(conn) -> int:
    z = config.raw_dir("cuad") / "data.zip"
    if not z.exists():
        return skip("cuad")
    with zipfile.ZipFile(z) as zf:  # read in memory, never extracted
        data = json.loads(zf.read("CUADv1.json"))["data"]
    sid = upsert_source(conn, "cuad", z.name, licence="CC BY 4.0", reliability="expert-labelled spans")
    n = 0
    for doc in data:
        cid = upsert_contract(conn, sid, doc["title"], title=doc["title"])
        n += upsert_clauses(conn, cid, contract_clauses(doc["paragraphs"][0]))
    return n
