"""ALEA and ACORD are clause corpora, not contracts. Each parquet file (alea) or corpus member (acord) becomes ONE
synthetic contract (is_corpus = true, history_known = 'unknown') so clause_instance keeps its NOT NULL contract_id.
Never count these rows as contracts in any rate.
alea: raw/alea/<set>/data/*.parquet, text in the first of TEXT_COLS present, label from LABEL_COLS.
acord: raw/acord/*.zip, member whose name contains 'corpus' (.jsonl {_id, text} or .tsv id<TAB>text)."""
import json
import zipfile

import pandas as pd

from pipeline import config
from pipeline.ingest.loaders.common import skip, upsert_clauses, upsert_contract, upsert_source

TEXT_COLS = ("text", "clause", "clause_text", "text_a", "content")
LABEL_COLS = ("label", "clause_type", "type")


def df_clauses(df: pd.DataFrame) -> list[dict]:
    df = df.rename(columns=str.lower)
    tc = next((c for c in TEXT_COLS if c in df.columns), None)
    if tc is None:
        return []
    lc = next((c for c in LABEL_COLS if c in df.columns), None)
    return [{"position": i, "text": r[tc], "clause_type": str(r[lc]) if lc and not pd.isna(r[lc]) else None}
            for i, r in enumerate(df.to_dict("records")) if isinstance(r[tc], str) and r[tc].strip()]


def corpus_lines(name: str, raw: bytes) -> list[dict]:
    rows = []
    for line in raw.decode("utf-8").splitlines():
        if not line.strip():
            continue
        if name.endswith(".jsonl"):
            rows.append(json.loads(line))
        else:
            parts = line.split("\t", 1)
            rows.append({"_id": parts[0], "text": parts[1] if len(parts) > 1 else ""})
    return [{"position": i, "text": r["text"]} for i, r in enumerate(rows) if str(r.get("text", "")).strip()]


def load_alea(conn) -> int:
    files = sorted(config.raw_dir("alea").glob("*/data/*.parquet"))
    if not files:
        return skip("alea")
    n = 0
    for f in files:
        name = f.parents[1].name
        sid = upsert_source(conn, "alea", name, licence="CC BY 4.0", reliability="labels from drafters' headings")
        cid = upsert_contract(conn, sid, f"{name}/{f.name}", title=f"ALEA corpus {name}", is_corpus=True)
        n += upsert_clauses(conn, cid, df_clauses(pd.read_parquet(f)))
    return n


def load_acord(conn) -> int:
    n = 0
    for z in sorted(config.raw_dir("acord").glob("*.zip")):
        with zipfile.ZipFile(z) as zf:  # read in memory, never extracted
            for m in zf.namelist():
                if "corpus" in m.lower() and m.endswith((".jsonl", ".tsv")):
                    sid = upsert_source(conn, "acord", z.name, licence="CC BY 4.0")
                    cid = upsert_contract(conn, sid, m, title="ACORD clause corpus", is_corpus=True)
                    n += upsert_clauses(conn, cid, corpus_lines(m, zf.read(m)))
    return n or skip("acord")
