"""Contractual Events in Court Decisions (Louisiana opinions, CC BY 4.0) -> source + one dispute per document.
Input: raw/contractual_events/contractual-events-dataset.zip, read in memory; only text/<id>.txt members are used.
Row: forum "LA-court", docket = the file stem (e.g. "7059800-0"), decision_text = the opinion text.
Skipped: the brat .ann annotation files (annotator-N/) -- event/argument spans, not a clause-to-outcome mapping.
Records are the text/<id>.txt members; a blank one is rejected as empty_text."""
import zipfile
from collections import Counter

from pipeline import config
from pipeline.ingest.loaders.common import LoadResult, skip, upsert_dispute, upsert_source

SOURCE_KIND = "contractual_events"
LICENCE = "CC BY 4.0"


def read_docs(zpath) -> list[tuple[str, str]]:
    with zipfile.ZipFile(zpath) as z:
        return [(n[len("text/"):-len(".txt")], z.read(n).decode("utf-8", errors="replace"))
                for n in sorted(z.namelist()) if n.startswith("text/") and n.endswith(".txt")]


def load(conn) -> LoadResult:
    z = config.raw_dir("contractual_events") / "contractual-events-dataset.zip"
    if not z.exists():
        return skip(SOURCE_KIND)
    sid = upsert_source(conn, SOURCE_KIND, "zenodo:8098312", licence=LICENCE)
    all_docs = read_docs(z)
    docs = [(i, t) for i, t in all_docs if t.strip()]
    for doc_id, text in docs:
        upsert_dispute(conn, sid, "LA-court", doc_id, decision_text=text)
    return LoadResult.checked(SOURCE_KIND, len(all_docs), len(docs), +Counter(empty_text=len(all_docs) - len(docs)))
