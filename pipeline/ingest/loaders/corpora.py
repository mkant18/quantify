"""ALEA and ACORD are clause corpora, not contracts. Each ALEA parquet set / the ACORD corpus becomes ONE synthetic
contract (contract_origin 'clause_corpus', history_known 'unknown') so clause_instance keeps its NOT NULL contract_id.
Never count these rows as contracts in any rate.

Real formats (checked 2026-12-02):
- alea-clause-same-diff: text is a task prompt; clean clauses are gold JSON clause_a / clause_b. No clause type (stays NULL).
- alea-clause-type, alea-clause-presence-yn: prompt holds numbered sections "[n] text"; gold.window_labels[n-1] lists
  that section's clause types, snake_case, mapped to the canonical Title Case names. A section with several labels has no
  single type and stays NULL. Rows sharing a group_id repeat the same passage, so only the first row of a group is used.
  The label_mc / label_list / minimal_pair prompt kinds have no numbered sections and are rejected as no_sections.
  The last section of a chat-templated prompt runs into the template ("...text\n```<|eot|>\n<|assistant|>\nYes. ..."), so
  every section is cut at the first chat token and stripped of its closing fence.
- acord: ACORD zip, member '.../corpus.jsonl' with {_id, text}.
Record accounting: one ALEA record is one parquet row, one ACORD record is one corpus line. Rejections: duplicate_group
(a repeat of a group's passage), no_sections, duplicate_clause (every clause of the row was already loaded), empty_text. A row that still adds clauses stays loaded;
its repeated clauses are logged as partial_duplicate_clause."""
import json
import logging
import re
import zipfile
from collections import Counter

import pyarrow.parquet as pq

from pipeline import config
from pipeline.ingest.loaders.common import LoadResult, skip, text_hash, upsert_clauses, upsert_contract, upsert_source

log = logging.getLogger("loader")

SECTION_MARK = re.compile(r"^\[(\d+)\] ", re.M)
CHAT_RESIDUE = re.compile(r"\s*(?:```|\"\"\")?\s*<\|.*", re.S)
CLOSING_FENCE = re.compile(r"\s*(?:```|\"\"\")\s*$")
LABEL_NAMES = {
    "non_compete": "Non-Compete", "non_solicit": "Non-Solicit", "non_disparagement": "Non-Disparagement",
    "mfn": "Most Favored Nation", "assignment": "Anti-Assignment", "termination_convenience": "Termination For Convenience",
    "reps_warranties": "Representations And Warranties", "attorneys_fees": "Attorneys' Fees",
    "litigation_rep": "Litigation Representation", "successors_assigns": "Successors And Assigns",
}


def clause_type_name(label: str) -> str:
    return LABEL_NAMES.get(label) or label.replace("_", " ").title()


def prompt_sections(text: str) -> list[str]:
    """Texts of the numbered sections "[1] ...", "[2] ..." of a prompt, in order, without chat-template residue."""
    marks = list(SECTION_MARK.finditer(text))
    out = []
    for i, m in enumerate(marks):
        if int(m.group(1)) != len(out) + 1:  # an answer line that starts "[3] ..." is not a section
            continue
        body = text[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(text)]
        body = CHAT_RESIDUE.sub("", body).split("\n\n", 1)[0]
        out.append(CLOSING_FENCE.sub("", body).strip())
    return out


def alea_clauses(rows: list[dict], rejected: Counter | None = None, partial: Counter | None = None) -> list[dict]:
    """Deduplicated clauses of ALEA rows; every row that adds none is counted in `rejected` under its reason, and every
    clause dropped from a row that still adds others is counted in `partial` as partial_duplicate_clause."""
    rejected = Counter() if rejected is None else rejected
    partial = Counter() if partial is None else partial
    out, seen, groups = [], set(), set()
    for r in rows:
        gold = json.loads(r["gold"])
        if "clause_a" in gold:  # same-diff
            items = [(gold["clause_a"], None), (gold["clause_b"], None)]
        else:
            labels = gold.get("window_labels", [])
            items = [(text, clause_type_name(labels[i][0]) if i < len(labels) and labels[i] and len(labels[i]) == 1 else None)
                     for i, text in enumerate(prompt_sections(r["text"]))]
        items = [(t.strip(), ctype) for t, ctype in items if t.strip()]
        if not items:
            rejected["no_sections"] += 1
            continue
        if r["group_id"] in groups:
            rejected["duplicate_group"] += 1
            continue
        groups.add(r["group_id"])
        fresh = [(t, ctype) for t, ctype in items if text_hash(t) not in seen]
        if not fresh:
            rejected["duplicate_clause"] += 1
        else:
            partial["partial_duplicate_clause"] += len(items) - len(fresh)
        for t, ctype in fresh:
            seen.add(text_hash(t))
            out.append({"position": len(out), "text": t, "clause_type": ctype})
    return out


def corpus_lines(raw: bytes, rejected: Counter | None = None) -> list[dict]:
    rejected = Counter() if rejected is None else rejected
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    kept = [r for r in rows if str(r.get("text", "")).strip()]
    rejected["empty_text"] += len(rows) - len(kept)
    return [{"position": i, "text": r["text"]} for i, r in enumerate(kept)]


def load_alea(conn) -> LoadResult:
    files = sorted(config.raw_dir("alea").glob("*/data/*.parquet"))
    if not files:
        return skip("alea")
    raw, loaded, rejected, partial = 0, 0, Counter(), Counter()
    for f in files:
        name = f.parents[1].name
        sid = upsert_source(conn, "alea", name, licence="CC BY 4.0", reliability="labels from drafters' headings")
        cid = upsert_contract(conn, sid, f"{name}/{f.name}", title=f"ALEA corpus {name}", contract_origin="clause_corpus")
        rows = pq.read_table(f, columns=["text", "gold", "group_id"]).to_pylist()
        file_rejected = Counter()
        upsert_clauses(conn, cid, alea_clauses(rows, file_rejected, partial))
        raw += len(rows)
        loaded += len(rows) - sum(file_rejected.values())
        rejected += file_rejected
    log.info("alea: %d clauses dropped from rows that still add others (partial_duplicate_clause)", partial["partial_duplicate_clause"])
    return LoadResult.checked("alea", raw, loaded, rejected)


def load_acord(conn) -> LoadResult:
    raw, loaded, rejected = 0, 0, Counter()
    for z in sorted(config.raw_dir("acord").glob("*.zip")):
        with zipfile.ZipFile(z) as zf:  # read in memory, never extracted
            for m in zf.namelist():
                if m.endswith("/corpus.jsonl") or m == "corpus.jsonl":
                    sid = upsert_source(conn, "acord", z.name, licence="CC BY 4.0")
                    cid = upsert_contract(conn, sid, m, title="ACORD clause corpus", contract_origin="clause_corpus")
                    file_rejected = Counter()
                    clauses = corpus_lines(zf.read(m), file_rejected)
                    upsert_clauses(conn, cid, clauses)
                    raw += len(clauses) + sum(file_rejected.values())
                    loaded += len(clauses)
                    rejected += file_rejected
    return LoadResult.checked("acord", raw, loaded, rejected) if raw else skip("acord")
