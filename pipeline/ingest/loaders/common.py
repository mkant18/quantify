import hashlib
import logging

log = logging.getLogger("loader")


def text_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()


def skip(name: str) -> int:
    log.warning("%s: skipped: no data", name)
    return 0


def upsert_source(conn, kind: str, ref: str, licence: str | None = None, reliability: str | None = None) -> int:
    return conn.execute(
        """INSERT INTO source (kind, ref, licence, reliability, retrieved_at) VALUES (%s,%s,%s,%s,now())
           ON CONFLICT (kind, ref) DO UPDATE SET licence = COALESCE(EXCLUDED.licence, source.licence),
             reliability = COALESCE(EXCLUDED.reliability, source.reliability) RETURNING id""",
        (kind, ref, licence, reliability)).fetchone()[0]


def upsert_contract(conn, source_id: int, external_id: str, title: str | None = None, is_corpus: bool = False) -> int:
    return conn.execute(
        """INSERT INTO contract (source_id, external_id, title, is_corpus) VALUES (%s,%s,%s,%s)
           ON CONFLICT (source_id, external_id) DO UPDATE SET title = EXCLUDED.title RETURNING id""",
        (source_id, external_id, title, is_corpus)).fetchone()[0]


def upsert_clauses(conn, contract_id: int, clauses: list[dict]) -> int:
    """clauses: dicts with position, text, optional heading/start/end/clause_type. Idempotent on (contract_id, position)."""
    rows = [(contract_id, c["position"], c.get("heading"), c["text"], text_hash(c["text"]),
             c.get("start"), c.get("end"), c.get("clause_type")) for c in clauses]
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO clause_instance (contract_id, position, heading, text, text_hash, span_start, span_end, clause_type)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (contract_id, position) DO UPDATE SET heading = EXCLUDED.heading, text = EXCLUDED.text,
                 text_hash = EXCLUDED.text_hash, span_start = EXCLUDED.span_start, span_end = EXCLUDED.span_end,
                 clause_type = EXCLUDED.clause_type""", rows)
    return len(rows)
