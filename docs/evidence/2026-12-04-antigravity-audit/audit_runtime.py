"""Local read-only runtime probes. No provider inference, writes or final-test inputs."""
import collections
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
for key in ("OPENROUTER_API_KEY", "TYPESAFE_API_KEY", "AI_GATEWAY_API_KEY", "VERCEL_OIDC_TOKEN",
            "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "VOYAGE_API_KEY", "COHERE_API_KEY", "ISAACUS_API_KEY",
            "EMBED_API_URL", "EMBED_API_TOKEN"):
    os.environ.pop(key, None)
os.environ["SPEND_CAP_USD"] = "0"

import numpy as np
import psycopg
from pgvector.psycopg import register_vector
from api.repo import PgRepo
from pipeline import config

if urlparse(config.DATABASE_URL).hostname not in ("localhost", "127.0.0.1", "::1"):
    raise RuntimeError("Audit requires the local database")
result = {"source": str(ROOT), "provider_inference": False, "database_writes": False}
with psycopg.connect(config.DATABASE_URL, options="-c default_transaction_read_only=on") as conn:
    repo = PgRepo(conn, embedder=False)
    items = repo._published_analogies()
    result["published_comparisons"] = len(items)
    result["raw_embedding_types"] = dict(collections.Counter(type(i.get("embedding")).__name__ for i in items))
    known = next((i["embedding"] for i in items if i.get("embedding") is not None), None)
    if known is not None:
        dim = len(json.loads(known)) if isinstance(known, str) else len(known)
        try:
            repo.retrieve_precedents("serialization probe", vec=np.zeros(dim, dtype=np.float32), clause_type="Cap On Liability")
            result["unregistered_vector_retrieval"] = "completed"
        except Exception as exc:
            result["unregistered_vector_retrieval"] = type(exc).__name__
        register_vector(conn)
        repo = PgRepo(conn, embedder=False)
        try:
            repo.retrieve_precedents("serialization probe", vec=np.zeros(dim, dtype=np.float32), clause_type="Cap On Liability")
            result["registered_vector_retrieval"] = "completed"
        except Exception as exc:
            result["registered_vector_retrieval"] = type(exc).__name__
    result["read_only_transaction"] = conn.execute("SHOW transaction_read_only").fetchone()[0]
    conn.rollback()

(Path(__file__).parent / "runtime.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
