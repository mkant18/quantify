"""Verify stored retrieval vectors against installed local weights; no new semantic examples."""
import json
from pathlib import Path
import numpy as np
from eval.api_eval import configure, isolated_connection

ROOT = Path(__file__).resolve().parent.parent
configure(ROOT)
from pipeline.link.patterns import normalise
from pipeline.models.embed import get_embedder

with isolated_connection() as conn:
    rows = conn.execute("""SELECT DISTINCT ci.id, ci.text, ci.embedding::real[]
        FROM clause_instance ci JOIN analogous_litigation_evidence e ON e.clause_id=ci.id
        WHERE ci.embedding IS NOT NULL AND e.verification->>'disposition'='publish' ORDER BY ci.id""").fetchall()
embedder = get_embedder("qwen3-0.6b")
texts = [normalise(r[1]) for r in rows]
vectors = embedder.embed(texts)
result = {"model": embedder.name, "device": str(embedder.m.device), "max_sequence_length": embedder.m.max_seq_length,
          "rows": [], "purpose": "Numerical index compatibility, not semantic accuracy. All are existing indexed references."}
for (cid, _, old), new in zip(rows, vectors):
    old = np.asarray(old, dtype=np.float32)
    result["rows"].append({"clause_id": cid, "dimensions": len(old), "finite": bool(np.isfinite(old).all()),
        "stored_norm": float(np.linalg.norm(old)), "cosine_with_regenerated": float(old @ new / np.linalg.norm(old)),
        "max_absolute_delta": float(np.max(np.abs(old - new)))})
result["truncated_reference_count"] = embedder.n_truncated(texts)
path = ROOT / "docs/evidence/2026-12-04-continuation/embedding-compatibility.json"
path.write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
