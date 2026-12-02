"""ALEA and ACORD are clause corpora, not contracts. Each ALEA parquet set / the ACORD corpus becomes ONE synthetic
contract (is_corpus = true, history_known = 'unknown') so clause_instance keeps its NOT NULL contract_id.
Never count these rows as contracts in any rate.

Real formats (checked 2026-12-02):
- alea-clause-same-diff: text is a task prompt; clean clauses are gold JSON clause_a / clause_b. No clause type.
- alea-clause-type, alea-clause-presence-yn: prompt holds numbered sections "[n] text"; gold.window_labels[n-1] lists
  that section's clause types. Rows sharing a group_id repeat the same passage, so only the first is used.
  The label_mc / label_list / minimal_pair prompt kinds have no numbered sections and are not loaded (shortcut:
  they hold one clause each; add if the pattern step needs more text).
- acord: ACORD zip, member '.../corpus.jsonl' with {_id, text}."""
import json
import re
import zipfile

import pandas as pd
import pyarrow.parquet as pq

from pipeline import config
from pipeline.ingest.loaders.common import skip, text_hash, upsert_clauses, upsert_contract, upsert_source

SECTION = re.compile(r"^\[(\d+)\] (.*?)(?=\n\n)", re.S | re.M)


def alea_clauses(rows: list[dict]) -> list[dict]:
    out, seen = [], set()

    def add(text, ctype=None):
        h = text_hash(text)
        if text.strip() and h not in seen:
            seen.add(h)
            out.append({"position": len(out), "text": text.strip(), "clause_type": ctype})

    for r in rows:
        gold = json.loads(r["gold"])
        if "clause_a" in gold:  # same-diff
            add(gold["clause_a"]); add(gold["clause_b"])
        elif r["group_id"] not in seen:
            seen.add(r["group_id"])
            labels = gold.get("window_labels", [])
            for n, text in SECTION.findall(r["text"]):
                i = int(n) - 1
                add(text, "|".join(labels[i]) if i < len(labels) and labels[i] else None)
    return out


def corpus_lines(raw: bytes) -> list[dict]:
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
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
        rows = pq.read_table(f, columns=["text", "gold", "group_id"]).to_pylist()
        n += upsert_clauses(conn, cid, alea_clauses(rows))
    return n


def load_acord(conn) -> int:
    n = 0
    for z in sorted(config.raw_dir("acord").glob("*.zip")):
        with zipfile.ZipFile(z) as zf:  # read in memory, never extracted
            for m in zf.namelist():
                if m.endswith("/corpus.jsonl") or m == "corpus.jsonl":
                    sid = upsert_source(conn, "acord", z.name, licence="CC BY 4.0")
                    cid = upsert_contract(conn, sid, m, title="ACORD clause corpus", is_corpus=True)
                    n += upsert_clauses(conn, cid, corpus_lines(zf.read(m)))
    return n or skip("acord")
