"""CUAD: raw/cuad/data.zip -> CUADv1.json (SQuAD layout: one paragraph per contract, questions id '<title>__<Label>').
One real contract per title; one clause_instance per labelled answer span (clause_type = CUAD label, span = char offsets).
contract.governing_law is the first "Governing Law" answer span (whitespace-normalised). A contract whose text is identical
to an earlier one is rejected as exact_duplicate, so one agreement is not counted twice."""
import json
import zipfile
from collections import Counter

from pipeline import config
from pipeline.ingest.loaders.common import LoadResult, skip, text_hash, upsert_clauses, upsert_contract, upsert_source

SOURCE_KIND = "cuad"


def contract_clauses(paragraph: dict) -> list[dict]:
    ctx, spans = paragraph["context"], set()
    for q in paragraph["qas"]:
        label = q["id"].rsplit("__", 1)[1]
        for a in q["answers"]:
            spans.add((a["answer_start"], a["answer_start"] + len(a["text"]), label))
    return [{"position": i, "text": ctx[s:e], "start": s, "end": e, "clause_type": label}
            for i, (s, e, label) in enumerate(sorted(spans))]


def governing_law(paragraph: dict) -> str | None:
    answers = [a for q in paragraph["qas"] if q["id"].rsplit("__", 1)[1] == "Governing Law" for a in q["answers"]]
    return " ".join(min(answers, key=lambda a: a["answer_start"])["text"].split()) if answers else None


def load(conn) -> LoadResult:
    z = config.raw_dir("cuad") / "data.zip"
    if not z.exists():
        return skip(SOURCE_KIND)
    with zipfile.ZipFile(z) as zf:  # read in memory, never extracted
        data = json.loads(zf.read("CUADv1.json"))["data"]
    sid = upsert_source(conn, SOURCE_KIND, z.name, licence="CC BY 4.0", reliability="expert-labelled spans")
    rejected, seen, n = Counter(), set(), 0
    for doc in data:
        para = doc["paragraphs"][0]
        h = text_hash(para["context"])
        if h in seen:
            rejected["exact_duplicate"] += 1
            continue
        seen.add(h)
        cid = upsert_contract(conn, sid, doc["title"], title=doc["title"], governing_law=governing_law(para))
        upsert_clauses(conn, cid, contract_clauses(para))
        n += 1
    return LoadResult.checked(SOURCE_KIND, len(data), n, rejected)
