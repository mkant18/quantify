"""Catalog of the local/experimental assessors kept out of the production hot path.

Decision 48: production inference is hosted only (OpenRouter embed + rerank, TypeSafe jev-1.14.0). The assessors below load
local weights (torch / transformers / ONNX) and belong to the roadmap Zero-Egress Local-Only Edition. Nothing here imports a model
library or touches weights at import time: `load(name)` imports the owning module on demand, and importing this package is free.
"""
from __future__ import annotations

import importlib

ROADMAP_LOCAL_ONLY = True

# name -> where it lives and what it is. `module` is imported lazily; `attr` (optional) names the class/function inside it;
# `policy` entries are ReferenceReranker policy names in api.reference_index rather than importable modules.
CATALOG: dict[str, dict] = {
    "grounded_reference_config": {"module": "pipeline.models.grounded_reference_config", "role": "pinned Qwen3-1.7B config for the grounded reference policy"},
    "span_relation_config": {"module": "pipeline.models.span_relation_config", "role": "pinned config for the span-relation local policy"},
    "grounded_constrained": {"module": "pipeline.models.grounded_constrained", "role": "constrained local decoding for grounded reference assessment"},
    "bge": {"module": "pipeline.models.rerank", "attr": "BGEReranker", "role": "BAAI/bge-reranker-v2-m3 cross-encoder (512-token window)"},
    "qwen_pair": {"module": "pipeline.models.rerank", "attr": "QwenReranker", "policy": "qwen_pair", "role": "Qwen3-Reranker pairwise yes/no policy"},
    "qwen_joint": {"module": "pipeline.models.rerank", "attr": "QwenReranker", "policy": "qwen_joint", "role": "Qwen3-Reranker joint-document policy"},
    "laya": {"module": "pipeline.models.laya", "role": "Laya typed-decisions ModernBERT head, local Jev-shaped answers"},
}


def names() -> list[str]:
    return sorted(CATALOG)


def load(name: str):
    """Import the experimental assessor's module (or its named attribute). Imports code only; weights load when you construct it."""
    entry = CATALOG[name]
    mod = importlib.import_module(entry["module"])
    return getattr(mod, entry["attr"]) if "attr" in entry else mod
