"""Contractual Events in Court Decisions (Louisiana opinions, CC BY 4.0) -> source + one dispute per document.
Input: raw/contractual_events/contractual-events-dataset.zip, read in memory; only text/<id>.txt members are used.
Row: forum "LA-court", docket = the file stem (e.g. "7059800-0"), decision_text = the opinion text.
Skipped: the brat .ann annotation files (annotator-N/) -- event/argument spans, not a clause-to-outcome mapping."""
import zipfile

from pipeline import config
from pipeline.ingest.loaders.common import skip, upsert_source

LICENCE = "CC BY 4.0"


def read_docs(zpath) -> list[tuple[str, str]]:
    with zipfile.ZipFile(zpath) as z:
        return [(n[len("text/"):-len(".txt")], z.read(n).decode("utf-8", errors="replace"))
                for n in sorted(z.namelist()) if n.startswith("text/") and n.endswith(".txt")]


def load(conn) -> int:
    z = config.raw_dir("contractual_events") / "contractual-events-dataset.zip"
    if not z.exists():
        return skip("contractual_events")
    sid = upsert_source(conn, "contractual_events", "zenodo:8098312", licence=LICENCE)
    docs = [(i, t) for i, t in read_docs(z) if t.strip()]
    for doc_id, text in docs:
        conn.execute(
            """INSERT INTO dispute (source_id, forum, docket, decision_text) VALUES (%s,%s,%s,%s)
               ON CONFLICT (forum, docket) DO UPDATE SET decision_text = EXCLUDED.decision_text""",
            (sid, "LA-court", doc_id, text))
    return len(docs)
