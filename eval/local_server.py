"""Loopback-only review server using the candidate and temporary evaluation logs.

QUANTIFY_EVAL_MODE controls explicitly labelled dependency-failure simulations.
No provider request is made in any mode; permanent data is read-only.
"""
import os
from pathlib import Path

from eval.api_eval import configure, isolated_connection

ROOT = Path(__file__).resolve().parent.parent
mode = os.environ.get("QUANTIFY_EVAL_MODE", "embedding")
configure(ROOT)
from api import main
from api.repo import PgRepo, RemoteEmbedder

connection = isolated_connection()
r = PgRepo(connection, embedder=False if mode in {"type_only", "keyword", "failure"} else None)
if mode == "keyword":
    r._encoder = False
elif mode == "failure":
    class BrokenEncoder:
        name = "injected_model_load_failure"

        def classify(self, *args, **kwargs):
            raise RuntimeError("controlled local unavailable-model fixture")
    r._encoder = BrokenEncoder()
elif mode == "credit_out":
    import httpx
    class CreditOut(RemoteEmbedder):
        def __init__(self):
            self.model = "injected_402_no_network"

        def embed(self, texts, kind="doc"):
            request = httpx.Request("POST", "http://127.0.0.1/injected-402")
            response = httpx.Response(402, request=request)
            raise httpx.HTTPStatusError("controlled credit-out fixture", request=request, response=response)
    r._embedder = CreditOut()
    # Permit the fake call to reach the real 402 branch; it cannot access a provider.
    r.spend_cap_reached = lambda: False
    r._corroborate = lambda text, label: {"status": "single_model", "reason": "evaluation_no_provider", "votes": {}}
    r._key_terms = lambda text: {"ok": False, "backend": "evaluation_no_provider", "parties": [], "dates": [], "amounts": []}
elif mode == "spend_cap":
    r._embedder = RemoteEmbedder("http://127.0.0.1:1/never-called")
elif mode != "embedding" and mode != "type_only":
    raise ValueError("Unknown evaluation mode")
main._repo = r
app = main.app
