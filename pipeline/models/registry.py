"""Which backends can run right now. CLI: .venv/Scripts/python -I -m pipeline.models.registry"""
from __future__ import annotations

from pipeline import config
from pipeline.models.embed import embedder_status

LLM_JOBS = ("classify", "extract", "link", "explain")


def available_backends() -> dict[str, dict[str, str]]:
    """job -> {backend: 'ok' | reason it will not run}. Never calls an API."""
    llm = {p: "ok" if config.key(k) else f"{k} not set" for p, k in (("anthropic", "ANTHROPIC_API_KEY"), ("openai", "OPENAI_API_KEY"))}
    local = {"classify": {"centroid": "ok (needs an embedder and labelled examples)"}, "extract": {"regex": "ok"},
             "link": {"template": "ok"}, "explain": {"template": "ok"}}
    return {"embed": embedder_status(), **{j: {**llm, **local[j]} for j in LLM_JOBS}}


if __name__ == "__main__":
    for job, bs in available_backends().items():
        print(job)
        for b, s in bs.items():
            print(f"  {b:16} {s}")
