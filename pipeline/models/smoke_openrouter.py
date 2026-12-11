"""Live OpenRouter smoke: 1 embed call + 1 rerank call, then a JSON report. Run: python -m pipeline.models.smoke_openrouter
Costs a fraction of a cent; reads OPENROUTER_API_KEY from .env / the environment and prints a JSON error (exit 2) if it is unset."""
from __future__ import annotations

import json
import sys

import numpy as np

from pipeline import config
from pipeline.models.embed import OPENROUTER_EMBED_DIM, OpenRouterEmbed, ProviderRequestError
from pipeline.models.rerank import OpenRouterReranker

CLAUSES = ["In no event shall either party's liability exceed the fees paid in the twelve months preceding the claim.",
           "Nothing in this Agreement limits liability for fraud or willful misconduct."]
QUERY = "limitation of liability capped at fees paid"
DOCS = ["Liability under this Agreement shall not exceed the total fees paid by Customer in the prior twelve months.",
        "The cafeteria serves a free lunch to staff every Friday."]
COST_CEILING = 0.001
# Upper-bound USD per 1M tokens, used only when OpenRouter reports no cost: deliberately above the listed prices.
FALLBACK_PER_MTOK = 0.10


def run() -> dict:
    emb = OpenRouterEmbed()
    vecs = emb.embed(CLAUSES)
    norms = np.linalg.norm(vecs, axis=1)
    assert vecs.shape == (2, OPENROUTER_EMBED_DIM), f"embed shape {vecs.shape}"
    assert np.allclose(norms, 1.0, atol=1e-4), f"embed norms {norms.tolist()}"
    meta = OpenRouterReranker().score_with_meta(QUERY, DOCS)
    s = meta["scores"]
    assert s[0] > s[1], f"relevant doc {s[0]:.4f} not above irrelevant {s[1]:.4f}"
    reported = [c for c in (emb.last_usage.get("cost"), meta["usage"].get("cost")) if isinstance(c, (int, float))]
    est_tokens = (emb.last_usage.get("total_tokens") or 0) + len(QUERY + "".join(DOCS)) // 4
    cost = sum(reported) if len(reported) == 2 else sum(reported) + est_tokens * FALLBACK_PER_MTOK / 1e6
    assert cost < COST_CEILING, f"smoke cost ${cost:.6f} over ${COST_CEILING}"
    return {"ok": True, "embed": {"model": emb.last_usage["model"], "shape": list(vecs.shape), "norms": [round(float(n), 6) for n in norms],
                                  "latency_ms": round(emb.last_usage["latency_ms"], 1), "usage": emb.last_usage},
            "rerank": {"model": meta["model"], "scores": [round(float(x), 4) for x in s], "margin": meta["margin"],
                       "latency_ms": round(meta["latency_ms"], 1), "usage": meta["usage"]},
            "cost_usd": round(cost, 6), "cost_source": "reported" if len(reported) == 2 else "estimated_upper_bound"}


def main() -> int:
    if not config.key("OPENROUTER_API_KEY"):
        print(json.dumps({"ok": False, "error": "OPENROUTER_API_KEY not set (add it to .env or the environment)"}))
        return 2
    try:
        report = run()
    except ProviderRequestError as e:
        print(json.dumps({"ok": False, "error": str(e), "reason": e.reason, "status_code": e.status_code}))
        return 1
    except AssertionError as e:
        print(json.dumps({"ok": False, "error": f"check failed: {e}"}))
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
