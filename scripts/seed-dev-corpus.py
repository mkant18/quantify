#!/usr/bin/env python
"""Deterministic, zero-network dev corpus for Postgres: the fixture Gate Rules 11 and 13 run against.

Why this exists (spec section 0, item 8): `pipeline/link/self_test.py` needs non-empty `estimate` rows and
1024-dim `clause_pattern` vectors, and `pipeline/link/analogy_probe.py` reads frozen
`docs/research/litigation-2026-12-03/analogous/*.json` and then fetches specific `clause_instance.id` rows for the
rejected links. Neither script may fall back to `MemoryRepo` or to the keyword matcher (which reports
`similarity = null`); both must go through the real pgvector path. So this seeder:

1. applies `pipeline/db/migrations/*.sql` when the schema is absent,
2. writes every relational table the two gates touch (`source`, `contract`, `clause_instance`, `clause_pattern`,
   `clause_pattern_member`, `dispute`, `dispute_contract`, `attribution`, `outcome`, `dispute_severity`, `estimate`),
3. gives every clause a deterministic 1024-dim unit embedding from the local hashing embedder below, and
4. can serve that same embedder over loopback (`--serve-embed`) so the *query* vector and the *stored* vectors live in
   the same space. No provider is called, no key is read, and nothing leaves the machine: `$0.00`, fully offline.

Honesty of the data:
- Reviewed/rejected clause text is copied verbatim from the frozen research package (read only). Three rejected
  clause ids kept no text in the package; those rows exist with `text` NULL and no embedding, which the probe reports
  as "text not retained" instead of matching a clause we do not have.
- Every wording-family fixture clause below is SYNTHETIC and labelled as such in the contract title/source. The
  estimates are SYNTHETIC (`model_run = synthetic-dev-seed-v1`, caveats say so) and are fixtures for the pipeline, not
  measurements.

Usage:
    .venv/bin/python scripts/seed-dev-corpus.py --reset                     # DATABASE_URL or the default dev DSN
    .venv/bin/python scripts/seed-dev-corpus.py --database-url postgresql://...
    .venv/bin/python scripts/seed-dev-corpus.py --dry-run                   # build + validate the rows, write nothing
    .venv/bin/python scripts/seed-dev-corpus.py --serve-embed --port 0 --port-file /tmp/port
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # `python scripts/x.py` puts scripts/ on sys.path, not the repo root
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402  (after the sys.path fix so `pipeline` imports resolve the same way)

DIM = 1024
EMBED_MODEL = "dev-fixture-hash-1024-v1"
MODEL_RUN = "synthetic-dev-seed-v1"
PATTERN_VERSION = 1
RESEARCH_PKG = ROOT / "docs/research/litigation-2026-12-03/analogous"

# Seeded ids live in disjoint ranges so a reseed can delete exactly what it owns.
FIXTURE_CONTRACT_BASE = 1000
FIXTURE_CLAUSE_BASE = 900000
DISPUTE_IDS = (1, 2, 3)
ATTRIBUTION_IDS = (1, 2, 3)

_TABLE_ORDER = ("attribution", "outcome", "dispute_severity", "dispute_contract", "dispute", "estimate",
                "clause_pattern_member", "clause_pattern", "clause_instance", "contract_relation", "contract", "source")

# ---------------------------------------------------------------- deterministic embedding

_TOKEN = re.compile(r"[a-z0-9]+")
# Function words carry no wording signal: keeping them only lets two unrelated clauses look similar.
_STOP = frozenset("""a an the of to in for and or by on at as is are be been being was were shall will would may might
must any all such other others its it this that these those with from under into than then not no if each either
neither party parties agreement section sections clause clauses term terms time during within upon hereby herein""".split())
_SUFFIXES = ("ations", "ation", "ments", "ment", "ings", "ing", "ies", "ied", "ers", "er", "ed", "es", "s")


def _stem(token: str) -> str:
    """Crude, deterministic suffix stripping so 'compete'/'competing' and 'terminate'/'termination' share a feature."""
    if len(token) <= 4:
        return token
    for suffix in _SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= 4:
            return token[: -len(suffix)]
    return token


def tokens(text: str) -> list[str]:
    return [_stem(t) for t in _TOKEN.findall(text.lower()) if t not in _STOP]


def _bucket(feature: str) -> tuple[int, float]:
    """Signed feature hashing: (index, +1/-1) from a stable digest. No PYTHONHASHSEED dependence."""
    digest = int.from_bytes(hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest(), "big")
    return digest % DIM, (1.0 if (digest >> 63) & 1 else -1.0)


def embed(text: str) -> np.ndarray:
    """1024-dim unit vector of the clause's own wording. Deterministic, dependency-light, no network."""
    vec = np.zeros(DIM, dtype=np.float32)
    for token in tokens(text):
        index, sign = _bucket("u:" + token)
        vec[index] += sign
    norm = float(np.linalg.norm(vec))
    return vec / norm if norm else vec


def embed_batch(texts: list[str]) -> np.ndarray:
    return np.stack([embed(t) for t in texts]) if texts else np.zeros((0, DIM), dtype=np.float32)


def centroid(vectors: list[np.ndarray]) -> np.ndarray:
    mean = np.mean(np.stack(vectors), axis=0)
    norm = float(np.linalg.norm(mean))
    return mean / norm if norm else mean

# ---------------------------------------------------------------- fixture wording families

# Authored CUAD-register clauses for the six clause types `pipeline/link/self_test.py` probes. SYNTHETIC.
FIXTURE_CLAUSES: dict[str, list[str]] = {
    "Cap On Liability": [
        "The aggregate liability of either party under this Agreement shall not exceed the total fees paid by Customer "
        "in the twelve (12) months immediately preceding the event giving rise to the claim.",
        "Vendor's maximum liability arising out of or relating to this Agreement is limited to the amounts actually "
        "paid by Customer during the six months before the claim.",
        "In no event shall Supplier's total liability exceed the greater of the fees paid under the applicable Order "
        "Form or one hundred thousand dollars ($100,000).",
        "Each party's liability for all claims under this Agreement is capped at the fees paid to Supplier in the "
        "preceding twelve months.",
        "Notwithstanding anything to the contrary, the total cumulative liability of the Company shall not exceed the "
        "fees paid for the services giving rise to the claim.",
        "In no event shall Vendor's maximum liability for all claims arising out of or related to this Agreement exceed "
        "the fees paid in the twelve months preceding the claim.",
        "Each party's total aggregate liability under this Agreement shall not exceed the fees paid in the twelve "
        "months preceding the claim, and that cap applies to all claims however arising.",
    ],
    "Uncapped Liability": [
        "Nothing in this Agreement shall limit either party's liability for gross negligence, fraud, willful "
        "misconduct, or death or personal injury.",
        "The limitation of liability set forth in this Section shall not apply to breaches of confidentiality, "
        "indemnification obligations, or infringement of intellectual property rights.",
        "Neither party excludes or limits its liability for fraud, fraudulent misrepresentation, or any matter for "
        "which liability cannot be excluded by law.",
        "The exclusions and limitations in this Clause do not apply to any claim arising from a party's willful "
        "misconduct or gross negligence.",
        "Nothing in this Agreement shall limit or exclude either party's liability for indemnification obligations, "
        "gross negligence, or willful misconduct, and the limitations of liability shall not apply to breaches of "
        "confidentiality.",
    ],
    "Termination For Convenience": [
        "Either party may terminate this Agreement for convenience upon sixty (60) days' prior written notice to the "
        "other party, without cause and without liability.",
        "Customer may terminate this Agreement at any time without cause by giving thirty (30) days' written notice to "
        "Supplier.",
        "The Company reserves the right to terminate the Services for convenience on ninety (90) days' notice.",
        "Either party may, at any time and for any reason, terminate this Agreement for convenience by written notice.",
        "The Customer may cancel and terminate this Order Form at any time for any reason without cause upon written "
        "notice to the Company.",
    ],
    "Non-Compete": [
        "During the Term and for a period of eighteen (18) months thereafter, the Contractor shall not, directly or "
        "indirectly, engage in any business that competes with the Company within the Territory.",
        "The Employee agrees not to compete with the Company or its affiliates during employment and for two years "
        "following termination of employment.",
        "Seller shall not, for a period of three (3) years, directly or indirectly own, manage, or operate a competing "
        "business within fifty miles of any store.",
        "Consultant covenants that it will not directly or indirectly compete with the Company's core products during "
        "the engagement and for twelve months following its termination.",
        "Franchisee shall not engage in any competitive business during the term and for two years after termination "
        "of this Agreement.",
    ],
    "Exclusivity": [
        "During the Term, Supplier shall be the exclusive provider of the Products to Buyer, and Buyer shall not "
        "purchase competing products from any third party.",
        "The Company grants Distributor the exclusive right to market and sell the Products in the Territory during "
        "the Term.",
        "Customer agrees to purchase the Services exclusively from Vendor and shall not source similar services from "
        "any competitor during the Term.",
        "Seller appoints Buyer as its exclusive distributor of the Goods in North America, and Seller shall not "
        "appoint any other distributor in the Territory.",
        "Vendor grants Customer the exclusive right to distribute the Software within the Territory during the "
        "Initial Term of this Agreement.",
    ],
    "Liquidated Damages": [
        "If Supplier fails to deliver the Goods by the Delivery Date, Supplier shall pay liquidated damages of one "
        "percent (1%) of the contract value per day, which the parties agree is a reasonable pre-estimate of loss.",
        "The parties agree that the early termination charge of $50,000 is a genuine pre-estimate of the losses "
        "likely to be suffered and is not a penalty.",
        "Delay damages of $2,500 per day constitute liquidated damages and are the sole remedy for late completion of "
        "the works.",
        "If Contractor fails to achieve completion by the scheduled date, Contractor shall pay $5,000 per day as "
        "liquidated damages and not as a penalty.",
    ],
}

# ---------------------------------------------------------------- frozen research package (read only)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def load_research(pkg: Path = RESEARCH_PKG) -> dict:
    """Reviewed clause rows (published first), plus the rejected ids and the case each one belongs to."""
    read = lambda name: json.loads((pkg / name).read_text(encoding="utf-8"))
    curated, verified, rejected = read("curated-cases.json"), read("verified-matches.json"), read("rejected-links.json")
    published = {v["case_key"] for v in verified if v["disposition"] == "publish"}
    clauses: dict[int, dict] = {}
    for case in curated:
        for link in case["links"]:
            cid = link["clause_id"]
            if cid in clauses:
                continue
            clauses[cid] = {
                "clause_id": cid,
                "clause_type": link["clause_type"],
                "text": link["clause_quote"],
                "contract_id": link.get("contract_id"),
                "external_id": link.get("contract_external_id"),
                "case_key": case["case_key"],
                "published": case["case_key"] in published,
            }
    rejected_ids = sorted({i for r in rejected for i in (r.get("clause_ids") or [r["clause_id"]])})
    case_of = {r["case_key"]: r["case_key"] for r in rejected}
    unretained = {cid: case_of.get(_case_key_for(rejected, cid)) for cid in rejected_ids if cid not in clauses}
    return {"clauses": clauses, "rejected_ids": rejected_ids, "unretained": unretained}


def _case_key_for(rejected: list[dict], clause_id: int) -> str | None:
    for row in rejected:
        if clause_id == row.get("clause_id") or clause_id in (row.get("clause_ids") or []):
            return row["case_key"]
    return None

# ---------------------------------------------------------------- the row plan


def build_plan(version: int = PATTERN_VERSION) -> dict:
    """Every row this seeder writes, computed before any connection is opened (so `--dry-run` is meaningful)."""
    research = load_research()
    clauses: list[dict] = []
    contracts: dict[object, dict] = {}

    # 1. contracts that hold the reviewed reference clauses, keyed by the CUAD contract id the package records.
    for cid, row in sorted(research["clauses"].items()):
        key = row["contract_id"]
        if key not in contracts:
            contracts[key] = {"id": len(contracts) + 1, "source_id": 1, "external_id": row["external_id"],
                              "title": f"{row['external_id']} (CUAD reference contract)", "is_corpus": False}
    # 2. one synthetic wording-family corpus holder per fixture clause type.
    for offset, clause_type in enumerate(FIXTURE_CLAUSES):
        contracts[("fixture", clause_type)] = {
            "id": FIXTURE_CONTRACT_BASE + offset, "source_id": 2,
            "external_id": f"DEV-FIXTURE-{_slug(clause_type)}",
            "title": f"{clause_type} wording-family fixture corpus (SYNTHETIC)",
            "is_corpus": True,
        }

    positions: collections.Counter = collections.Counter()

    def add_clause(cid, contract_key, clause_type, text, heading):
        positions[contract_key] += 1
        clauses.append({
            "id": cid, "contract_id": contracts[contract_key]["id"], "position": positions[contract_key],
            "heading": heading, "text": text,
            "text_hash": hashlib.sha256(text.encode("utf-8")).hexdigest() if text is not None
            else hashlib.sha256(f"unretained:{cid}".encode("utf-8")).hexdigest(),
            "span_start": 0 if text is not None else None,
            "span_end": len(text) if text is not None else None,
            "clause_type": clause_type,
            "embedding": embed(text) if text else None,
        })

    for cid, row in sorted(research["clauses"].items()):
        add_clause(cid, row["contract_id"], row["clause_type"], row["text"], row["clause_type"])
    # Rejected ids that kept no text: the row exists (the probe selects it) but claims no wording and no type.
    for cid in sorted(research["unretained"]):
        case = research["unretained"][cid]
        contract_key = next((row["contract_id"] for row in research["clauses"].values()
                             if case and row["case_key"] == case), next(iter(contracts)))
        add_clause(cid, contract_key, None, None, "unretained reference clause (research package kept no text)")
    for offset, (clause_type, texts) in enumerate(sorted(FIXTURE_CLAUSES.items())):
        for text in texts:
            add_clause(FIXTURE_CLAUSE_BASE + len(clauses), ("fixture", clause_type), clause_type, text,
                       f"{clause_type} (SYNTHETIC fixture)")

    by_id = {c["id"]: c for c in clauses}

    # 3. wording families: the reviewed references of a type, and the synthetic fixtures of a type.
    families: dict[tuple[str, str], list[int]] = collections.defaultdict(list)
    for cid, row in sorted(research["clauses"].items()):
        families[(row["clause_type"], "reviewed")].append(cid)
    for clause_type, texts in FIXTURE_CLAUSES.items():
        ids = [c["id"] for c in clauses if c["contract_id"] == contracts[("fixture", clause_type)]["id"]]
        families[(clause_type, "fixture")].extend(ids)

    patterns, members = [], []
    for pattern_id, ((clause_type, kind), ids) in enumerate(sorted(families.items()), start=1):
        vectors = [by_id[i]["embedding"] for i in ids if by_id[i]["embedding"] is not None]
        centre = centroid(vectors)
        patterns.append({
            "pattern_id": pattern_id, "version": version, "clause_type": clause_type,
            "label": f"{clause_type}: {kind} wording family ({len(ids)} clauses)",
            "centroid": centre, "member_ids": ids,
        })
        members.extend({"clause_instance_id": i, "pattern_id": pattern_id, "pattern_version": version,
                        "similarity": float(np.dot(by_id[i]["embedding"], centre))} for i in ids)
    pattern_of = {m["clause_instance_id"]: m["pattern_id"] for m in members}

    # 4. disputes, their contracts, the review queue, outcomes and severity bands.
    attributed = [_pick_member(families, "Liquidated Damages", "reviewed"),
                  _pick_member(families, "Exclusivity", "reviewed"),
                  _pick_member(families, "Cap On Liability", "reviewed")]
    decision = ("SYNTHETIC dev decision excerpt: the parties disputed performance and the court applied the "
                "wording family recorded in the referenced clause.")
    disputes = [{"id": dis_id, "source_id": 3, "forum": "dev-fixture-court", "docket": f"DEV-2026-{dis_id:04d}",
                 "filed_date": f"2025-0{dis_id}-15", "terminated_date": f"2025-0{dis_id}-28",
                 "nature_of_suit": "Breach of contract", "decision_text": decision} for dis_id in DISPUTE_IDS]
    dispute_contract = [{"dispute_id": d, "contract_id": by_id[attributed[i - 1]]["contract_id"]}
                        for i, d in enumerate(DISPUTE_IDS)]
    attributions = [
        {"id": ATTRIBUTION_IDS[0], "dispute_id": 1, "clause_instance_id": attributed[0], "role": "primary",
         "judge_type": "model", "evidence_text": decision[:60], "evidence_start": 0, "evidence_end": 60,
         "confidence": 0.71, "created_by": "seed-dev-corpus", "status": "proposed"},
        {"id": ATTRIBUTION_IDS[1], "dispute_id": 2, "clause_instance_id": attributed[1], "role": "contributing",
         "judge_type": "model", "evidence_text": decision[20:80], "evidence_start": 20, "evidence_end": 80,
         "confidence": 0.54, "created_by": "seed-dev-corpus", "status": "proposed"},
        {"id": ATTRIBUTION_IDS[2], "dispute_id": 3, "clause_instance_id": attributed[2], "role": "mentioned",
         "judge_type": "model", "evidence_text": decision[40:100], "evidence_start": 40, "evidence_end": 100,
         "confidence": 0.62, "created_by": "seed-dev-corpus", "status": "edited"},
    ]
    outcomes = [
        {"dispute_id": 1, "mode": "settled", "amount": 250000, "amount_status": "disclosed", "currency": "USD",
         "amount_date": "2025-01-28", "basis": "paid"},
        {"dispute_id": 2, "mode": "judgment", "amount": 1200000, "amount_status": "undisclosed", "currency": "USD",
         "amount_date": "2025-02-28", "basis": "awarded"},
        {"dispute_id": 3, "mode": "ongoing", "amount": None, "amount_status": "unknown", "currency": None,
         "amount_date": None, "basis": "claimed"},
    ]
    severity = [
        {"dispute_id": 1, "band": 1, "score": 0.66, "confidence": 0.72, "model": "synthetic-dev-seed-v1"},
        {"dispute_id": 2, "band": 2, "score": 0.81, "confidence": 0.68, "model": "synthetic-dev-seed-v1"},
        {"dispute_id": 3, "band": 0, "score": 0.24, "confidence": 0.51, "model": "synthetic-dev-seed-v1"},
    ]

    # 5. estimates: /score and self_test refuse to run without them, and every pattern needs its own rows.
    estimates = [row for p in patterns for row in _estimate_rows(p)]

    return {
        "sources": _sources(),
        "contracts": list(contracts.values()),
        "clauses": clauses,
        "patterns": patterns,
        "members": members,
        "disputes": disputes,
        "dispute_contract": dispute_contract,
        "attributions": attributions,
        "outcomes": outcomes,
        "severity": severity,
        "estimates": estimates,
        "pattern_of": pattern_of,
        "rejected_ids": research["rejected_ids"],
        "unretained_ids": sorted(research["unretained"]),
    }


def _pick_member(families: dict, clause_type: str, kind: str) -> int:
    return families[(clause_type, kind)][0]


def _sources() -> list[dict]:
    return [
        {"id": 1, "kind": "cuad", "ref": "https://www.atticusprojectai.org/cuad",
         "retrieved_at": "2026-12-11T00:00:00Z", "licence": "CC BY 4.0", "reliability": "public_corpus"},
        {"id": 2, "kind": "dev_fixture", "ref": "seed://dev-corpus/wording-families",
         "retrieved_at": "2026-12-11T00:00:00Z", "licence": None, "reliability": "synthetic_fixture"},
        {"id": 3, "kind": "dev_fixture", "ref": "seed://dev-corpus/disputes",
         "retrieved_at": "2026-12-11T00:00:00Z", "licence": None, "reliability": "synthetic_fixture"},
    ]


def _estimate_rows(pattern: dict) -> list[dict]:
    """Three rows per pattern in the shape `pipeline.stats.estimates.read` expects, all marked SYNTHETIC."""
    pid, clause_type = pattern["pattern_id"], pattern["clause_type"]
    rate = round(0.02 + 0.004 * (pid % 7), 4)
    severity_median = float(50000 + 25000 * (pid % 5))
    detail = {
        "clause_type": clause_type,
        "n_contracts": 12 + pid,
        "n_disputes": 1 + (pid % 3),
        "exposure_years": round(38.5 + pid, 1),
        "n_amounts_disclosed": 1 + (pid % 4),
        "n_amounts_missing": 2 + (pid % 5),
        "caveats": ["SYNTHETIC dev-corpus fixture, not real outcome data.",
                    "Association, not causation; unmeasured confounders remain."],
        "sources": {"disputes": 1 + (pid % 3), "contracts": 12 + pid},
    }
    base = {"pattern_id": pid, "pattern_version": pattern["version"], "model_run": MODEL_RUN,
            "covariates_adjusted": ["deal_size_band", "governing_law"], "detail": detail}
    rows = [
        {**base, "metric": "dispute_rate_per_contract_year", "mean": rate, "lo": round(rate * 0.75, 4),
         "hi": round(rate * 1.3, 4), "interval_level": 0.9},
        {**base, "metric": "dispute_rate_per_contract_year", "mean": rate, "lo": round(rate * 0.69, 4),
         "hi": round(rate * 1.42, 4), "interval_level": 0.95},
        {**base, "metric": "severity_median", "mean": severity_median, "lo": severity_median * 0.72,
         "hi": severity_median * 1.35, "interval_level": 0.9},
    ]
    return rows

# ---------------------------------------------------------------- writing


def _connect(url: str):
    import psycopg
    return psycopg.connect(url, connect_timeout=10)


def _register_vector(conn) -> None:
    """Register the `vector` adapters after the migrations created the extension (it must already exist)."""
    import psycopg
    from pgvector.psycopg import register_vector
    try:
        register_vector(conn)
    except psycopg.ProgrammingError as exc:  # no pgvector in this database
        raise SystemExit(f"error: pgvector is not installed in this database ({exc}); "
                         "run `CREATE EXTENSION vector` or drop --no-migrate") from exc


def ensure_schema(conn, apply: bool = True) -> list[str]:
    """Apply the shipped migrations (`pipeline.ingest.migrate`, tracked in schema_migrations) when the schema is absent.

    Returns the migration filenames this run applied; an already-migrated database returns [].
    """
    if conn.execute("SELECT to_regclass('public.clause_instance')").fetchone()[0] is not None:
        return []
    if not apply:
        raise SystemExit("error: public schema has no clause_instance table; drop --no-migrate so the migrations run")
    from pipeline.ingest.migrate import migrate
    return migrate(conn)


_SEEDED_IDS = {
    "attribution": "id = ANY(%s)", "outcome": "dispute_id = ANY(%s)", "dispute_severity": "dispute_id = ANY(%s)",
    "dispute_contract": "dispute_id = ANY(%s)", "dispute": "id = ANY(%s)", "estimate": "pattern_version = %s",
    "clause_pattern_member": "pattern_version = %s", "clause_pattern": "version = %s",
    "clause_instance": "id = ANY(%s)", "contract": "id = ANY(%s)", "source": "id = ANY(%s)",
}


def clear(conn, plan: dict, everything: bool) -> None:
    """Delete exactly the rows this seeder owns (or truncate everything with --reset)."""
    if everything:
        conn.execute(f"TRUNCATE TABLE {', '.join(_TABLE_ORDER)} RESTART IDENTITY CASCADE")
        return
    params = {
        "attribution": list(ATTRIBUTION_IDS), "outcome": list(DISPUTE_IDS), "dispute_severity": list(DISPUTE_IDS),
        "dispute_contract": list(DISPUTE_IDS), "dispute": list(DISPUTE_IDS),
        "estimate": plan["patterns"][0]["version"] if plan["patterns"] else PATTERN_VERSION,
        "clause_pattern_member": plan["patterns"][0]["version"] if plan["patterns"] else PATTERN_VERSION,
        "clause_pattern": plan["patterns"][0]["version"] if plan["patterns"] else PATTERN_VERSION,
        "clause_instance": [c["id"] for c in plan["clauses"]],
        "contract": [c["id"] for c in plan["contracts"]],
        "source": [s["id"] for s in plan["sources"]],
    }
    for table in _TABLE_ORDER:  # children before parents
        if table not in _SEEDED_IDS:  # contract_relation is truncated with --reset and never seeded
            continue
        conn.execute(f"DELETE FROM {table} WHERE {_SEEDED_IDS[table]}", (params[table],))


def write(conn, plan: dict) -> dict:
    inserted = {}

    def insert(sql: str, rows: list[tuple]) -> None:
        with conn.cursor() as cur:
            cur.executemany(sql, rows)

    insert("INSERT INTO source (id, kind, ref, retrieved_at, licence, reliability) VALUES (%s,%s,%s,%s,%s,%s)",
           [(s["id"], s["kind"], s["ref"], s["retrieved_at"], s["licence"], s["reliability"]) for s in plan["sources"]])
    inserted["source"] = len(plan["sources"])

    insert("""INSERT INTO contract (id, source_id, external_id, title, history_known, is_corpus, contract_origin)
              VALUES (%s,%s,%s,%s,'unknown',%s,%s)""",
           [(c["id"], c["source_id"], c["external_id"], c["title"], c["is_corpus"],
             "clause_corpus" if c["is_corpus"] else "full_contract") for c in plan["contracts"]])
    inserted["contract"] = len(plan["contracts"])

    insert("""INSERT INTO clause_instance (id, contract_id, position, heading, text, text_hash, span_start, span_end,
                                         clause_type, embedding)
              VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
           [(c["id"], c["contract_id"], c["position"], c["heading"], c["text"], c["text_hash"], c["span_start"],
             c["span_end"], c["clause_type"], c["embedding"]) for c in plan["clauses"]])
    inserted["clause_instance"] = len(plan["clauses"])

    insert("""INSERT INTO clause_pattern (pattern_id, version, label, clause_type, centroid)
              VALUES (%s,%s,%s,%s,%s)""",
           [(p["pattern_id"], p["version"], p["label"], p["clause_type"], p["centroid"]) for p in plan["patterns"]])
    inserted["clause_pattern"] = len(plan["patterns"])

    insert("""INSERT INTO clause_pattern_member (clause_instance_id, pattern_id, pattern_version, similarity)
              VALUES (%s,%s,%s,%s)""",
           [(m["clause_instance_id"], m["pattern_id"], m["pattern_version"], m["similarity"]) for m in plan["members"]])
    inserted["clause_pattern_member"] = len(plan["members"])

    insert("""INSERT INTO dispute (id, source_id, forum, docket, filed_date, terminated_date, nature_of_suit, decision_text)
              VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
           [(d["id"], d["source_id"], d["forum"], d["docket"], d["filed_date"], d["terminated_date"],
             d["nature_of_suit"], d["decision_text"]) for d in plan["disputes"]])
    inserted["dispute"] = len(plan["disputes"])

    insert("INSERT INTO dispute_contract (dispute_id, contract_id) VALUES (%s,%s)",
           [(r["dispute_id"], r["contract_id"]) for r in plan["dispute_contract"]])
    inserted["dispute_contract"] = len(plan["dispute_contract"])

    insert("""INSERT INTO attribution (id, dispute_id, clause_instance_id, role, judge_type, evidence_text,
                                       evidence_start, evidence_end, confidence, created_by, status)
              VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
           [(a["id"], a["dispute_id"], a["clause_instance_id"], a["role"], a["judge_type"], a["evidence_text"],
             a["evidence_start"], a["evidence_end"], a["confidence"], a["created_by"], a["status"])
            for a in plan["attributions"]])
    inserted["attribution"] = len(plan["attributions"])

    insert("""INSERT INTO outcome (dispute_id, mode, amount, amount_status, currency, amount_date, basis)
              VALUES (%s,%s,%s,%s,%s,%s,%s)""",
           [(o["dispute_id"], o["mode"], o["amount"], o["amount_status"], o["currency"], o["amount_date"], o["basis"])
            for o in plan["outcomes"]])
    inserted["outcome"] = len(plan["outcomes"])

    insert("INSERT INTO dispute_severity (dispute_id, band, score, confidence, model) VALUES (%s,%s,%s,%s,%s)",
           [(s["dispute_id"], s["band"], s["score"], s["confidence"], s["model"]) for s in plan["severity"]])
    inserted["dispute_severity"] = len(plan["severity"])

    insert("""INSERT INTO estimate (pattern_id, pattern_version, model_run, metric, mean, lo, hi, interval_level,
                                   covariates_adjusted, detail)
              VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
           [(e["pattern_id"], e["pattern_version"], e["model_run"], e["metric"], e["mean"], e["lo"], e["hi"],
             e["interval_level"], e["covariates_adjusted"], json.dumps(e["detail"])) for e in plan["estimates"]])
    inserted["estimate"] = len(plan["estimates"])
    return inserted

# ---------------------------------------------------------------- loopback embed service


def serve_embed(host: str, port: int, port_file: str | None) -> int:
    """OpenAI-compatible POST /embeddings for the SAME deterministic embedder, so query and stored vectors agree.

    Loopback only, by construction: this is a local fixture, never a provider.
    """
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit(f"error: --serve-embed is loopback-only, refusing {host!r}")

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # readiness probe
            if self.path.rstrip("/") in {"/health", "/"}:
                return self._send(200, {"ok": True, "model": EMBED_MODEL, "dim": DIM})
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path.rstrip("/") != "/embeddings":
                return self._send(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
            except (ValueError, OSError):
                return self._send(400, {"error": "invalid JSON body"})
            texts = body.get("input")
            if isinstance(texts, str):
                texts = [texts]
            if not isinstance(texts, list) or not all(isinstance(t, str) for t in texts):
                return self._send(422, {"error": "input must be a list of strings"})
            vectors = embed_batch(texts)
            return self._send(200, {"model": body.get("model") or EMBED_MODEL,
                                    "data": [{"index": i, "embedding": v.tolist()} for i, v in enumerate(vectors)]})

        def log_message(self, *args):  # keep the gate output clean
            return

    httpd = ThreadingHTTPServer((host, port), Handler)
    bound = httpd.server_address[1]
    if port_file:
        Path(port_file).write_text(str(bound), encoding="utf-8")
    print(f"deterministic embed service ({EMBED_MODEL}) listening on http://{host}:{bound}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0

# ---------------------------------------------------------------- dry run / validation


def describe(plan: dict) -> dict:
    """Counts and integrity checks that hold without a database."""
    clause_ids = {c["id"] for c in plan["clauses"]}
    problems = []
    if len(clause_ids) != len(plan["clauses"]):
        problems.append("duplicate clause_instance ids")
    contract_ids = {c["id"] for c in plan["contracts"]}
    for c in plan["clauses"]:
        if c["contract_id"] not in contract_ids:
            problems.append(f"clause {c['id']} has no contract")
        if c["embedding"] is not None:
            if c["embedding"].shape != (DIM,) or not np.isfinite(c["embedding"]).all():
                problems.append(f"clause {c['id']} embedding is not a finite {DIM}-dim vector")
            elif abs(float(np.linalg.norm(c["embedding"])) - 1.0) > 1e-5:
                problems.append(f"clause {c['id']} embedding is not unit length")
    pattern_ids = {p["pattern_id"] for p in plan["patterns"]}
    if {m["pattern_id"] for m in plan["members"]} - pattern_ids:
        problems.append("member rows reference unknown patterns")
    if {e["pattern_id"] for e in plan["estimates"]} != pattern_ids:
        problems.append("every pattern needs estimate rows")
    if set(plan["rejected_ids"]) - {c["id"] for c in plan["clauses"]}:
        problems.append("every rejected clause id must exist in clause_instance")
    missing = sorted(set(plan["rejected_ids"]) - clause_ids)
    unretained = sorted(plan["unretained_ids"])
    return {
        "model": EMBED_MODEL, "dim": DIM, "pattern_version": PATTERN_VERSION,
        "tables": {"source": len(plan["sources"]), "contract": len(plan["contracts"]),
                   "clause_instance": len(plan["clauses"]), "clause_pattern": len(plan["patterns"]),
                   "clause_pattern_member": len(plan["members"]), "dispute": len(plan["disputes"]),
                   "dispute_contract": len(plan["dispute_contract"]), "attribution": len(plan["attributions"]),
                   "outcome": len(plan["outcomes"]), "dispute_severity": len(plan["severity"]),
                   "estimate": len(plan["estimates"])},
        "wording_families": [{"pattern_id": p["pattern_id"], "label": p["label"],
                              "members": len(p["member_ids"])} for p in plan["patterns"]],
        "rejected_clause_ids": {"total": len(plan["rejected_ids"]),
                                "with_text": len(plan["rejected_ids"]) - len(unretained),
                                "unretained": unretained,
                                "missing_rows": missing},
        "problems": problems,
    }

# ---------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic offline dev corpus for Postgres (Gate Rules 11 & 13).")
    parser.add_argument("--database-url", default=None, help="Postgres DSN (default: $DATABASE_URL)")
    parser.add_argument("--reset", action="store_true", help="truncate the seeded tables before inserting")
    parser.add_argument("--pattern-version", type=int, default=PATTERN_VERSION)
    parser.add_argument("--no-migrate", action="store_true", help="never apply pipeline/db/migrations (schema must exist)")
    parser.add_argument("--dry-run", action="store_true", help="build and validate the rows, write nothing")
    parser.add_argument("--serve-embed", action="store_true", help="serve the deterministic embedder on loopback")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--port-file", default=None, help="write the bound port here (useful with --port 0)")
    args = parser.parse_args(argv)

    if args.serve_embed:
        return serve_embed(args.host, args.port, args.port_file)

    plan = build_plan(args.pattern_version)
    report = describe(plan)
    if report["problems"]:
        print(json.dumps(report, indent=2))
        print("error: the row plan failed its own integrity checks", file=sys.stderr)
        return 2
    if args.dry_run:
        print(json.dumps(report, indent=2))
        return 0

    import os
    url = args.database_url or os.getenv("DATABASE_URL")
    if not url:
        print("error: pass --database-url or set DATABASE_URL", file=sys.stderr)
        return 2
    conn = _connect(url)
    try:
        migrated = ensure_schema(conn, apply=not args.no_migrate)
        _register_vector(conn)
        clear(conn, plan, everything=args.reset)
        inserted = write(conn, plan)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()
    print(json.dumps({"seeded": inserted, "reset": args.reset, "migrated": migrated,
                      "model": EMBED_MODEL, "pattern_version": args.pattern_version,
                      "gate_hint": "run the gates with EMBED_API_URL from `--serve-embed` so pgvector answers, "
                                   "e.g. scripts/test-postgres.sh --gate-only"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
