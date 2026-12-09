"""Optional remote inference worker for Qwen/Qwen3-Embedding-0.6B (1024-dim).

Deployable on Modal (`modal deploy worker/embed_app.py`) or run standalone with
uvicorn (`uvicorn worker.embed_app:web_app --port 8001`). Set EMBED_API_URL in
Vercel to the deployed worker URL (it serves OpenAI-style POST /embeddings) to enable live pgvector cosine matching on
/score and /analyze.
"""
from __future__ import annotations

import os
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

web_app = FastAPI(title="Quantify Embedding Worker")
_model = None


class EmbedIn(BaseModel):  # OpenAI-compatible request, as api.repo.RemoteEmbedder sends it
    input: list[str]
    model: str | None = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        import torch

        dev = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if dev == "cuda" else torch.float32
        _model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B", device=dev, model_kwargs={"torch_dtype": dtype})
        _model.max_seq_length = 1024
    return _model


@web_app.post("/embeddings")
def embed(body: EmbedIn, authorization: str | None = Header(default=None)):
    expected = os.getenv("EMBED_API_TOKEN")
    if expected and authorization != f"Bearer {expected}":
        raise HTTPException(401, "Unauthorized")
    m = _get_model()
    vecs = m.encode(body.input, batch_size=16, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
    return {"data": [{"index": i, "embedding": v} for i, v in enumerate(vecs.tolist())]}
