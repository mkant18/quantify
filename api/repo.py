"""Repository layer: in-memory (synthetic seed) fallback and a Postgres implementation."""
from concurrent.futures import CancelledError, ThreadPoolExecutor
import json
import logging
import os
import time
from copy import deepcopy

from pathlib import Path

from pipeline import config, spend, trace
from pipeline.extract.parse import split_clauses

_ONNX_DIR = Path(__file__).parent / "models" / "legal-bert-cuad-int8"  # built by pipeline.models.encoder_onnx export

_SAMPLE_FLAG = {  # SYNTHETIC: invented numbers, used only if SYNTHETIC_flags.json is absent
    "pattern_id": "efforts_0", "clause_type": "efforts", "n_contracts": 337, "n_disputes": 104,
    "exposure_years": 1373.6, "rate_per_contract_year": 0.044,
    "rate_interval_90": [0.035, 0.053], "rate_interval_95": [0.033, 0.056],
    "severity_median": 67250.0, "severity_interval_90": [43980.0, 102873.0],
    "n_amounts_disclosed": 16, "n_amounts_missing": 70,
    "caveats": ["SYNTHETIC sample, not real data.", "Association, not causation; unmeasured confounders remain."],
    "covariates_adjusted": ["deal_size_band", "governing_law", "industry"],
    "sources": {"disputes": 104, "contracts": 337},
}
_SAMPLE_REVIEW = [  # SYNTHETIC attributions
    {"id": 1, "dispute": "SYNTHETIC-0001", "forum": "SYNTHETIC", "role": "primary", "status": "proposed",
     "confidence": 0.72, "created_by": "synthetic-seed",
     "contract_title": "SYNTHETIC Master Supply Agreement", "clause_type": "efforts",
     "pattern_id": "efforts_0", "pattern_label": "efforts (efforts_0)",
     "clause_text": "Supplier shall use best efforts to deliver the Goods by the Delivery Date.",
     "evidence_text": "best efforts to deliver", "evidence_start": 23, "evidence_end": 46,
     "decision_excerpt": "SYNTHETIC decision excerpt: Supplier failed to use best efforts to deliver the Goods."},
    {"id": 2, "dispute": "SYNTHETIC-0002", "forum": "SYNTHETIC", "role": "contributing", "status": "proposed",
     "confidence": 0.55, "created_by": "synthetic-seed",
     "contract_title": "SYNTHETIC SaaS Subscription Agreement", "clause_type": "indemnity",
     "pattern_id": "indemnity_0", "pattern_label": "indemnity (indemnity_0)",
     "clause_text": "Each party shall indemnify the other against third-party claims.",
     "evidence_text": "indemnify the other", "evidence_start": 18, "evidence_end": 37,
     "decision_excerpt": "SYNTHETIC decision excerpt: Dispute over scope of third-party indemnification."},
]


def _load_flags() -> list[dict]:
    p = config.DATA_DIR / "derived" / "stats" / "SYNTHETIC_flags.json"
    return json.loads(p.read_text()) if p.exists() else [_SAMPLE_FLAG]


_KEYWORDS = {
    "Uncapped Liability": ("nothing in this agreement shall limit", "shall not limit", "shall not apply to breaches", "unlimited liability", "gross negligence", "willful misconduct"),
    "Cap On Liability": ("not exceed", "fees paid", "aggregate liability", "maximum liability", "cap on liability"),
    "Termination For Convenience": ("for convenience", "without cause", "written notice"),
    "Non-Compete": ("competes", "not to compete", "non-compete", "noncompete", "directly or indirectly engage"),
    "Exclusivity": ("exclusive", "exclusively", "solely from"),
    "Liquidated Damages": ("liquidated damages", "pre-agreed damages"),
    "Change Of Control": ("change of control", "change in control"),
    "efforts": ("best efforts", "reasonable efforts", "reasonable endeavours"),
    "indemnity": ("indemnif", "hold harmless"),
    "termination": ("terminat",),
}


def _reference_result(references, coverage, reasons=()):
    status = {"result": "found" if references else "none", "coverage": coverage,
              "reasons": sorted(set(reasons))}
    trace.step("retrieval_status", **status)
    if references:
        trace.step("precedents", count=len(references), case_names=[p["case_name"] for p in references])
    return {"precedents": references, "retrieval_status": status}


def _format_flag(f: dict) -> dict:
    return {
        "matched": True,
        "pattern_id": f["pattern_id"],
        "clause_type": f["clause_type"],
        **{k: f[k] for k in ("pattern_label", "similarity", "margin", "exemplar", "explanation", "model_run", "alternatives", "encoder_classification", "verification", "unusual_wording", "matching_method", "precedents", "retrieval_status") if k in f},
        "rate": {
            "per_contract_year": f["rate_per_contract_year"],
            "interval_90": f["rate_interval_90"],
            "interval_95": f["rate_interval_95"],
        },
        "severity": {
            "median": f["severity_median"],
            "interval_90": f["severity_interval_90"],
        },
        "caveats": f["caveats"],
        "covariates_adjusted": f["covariates_adjusted"],
        "sources": f["sources"],
    }


def _excerpt(decision_text: str | None, evidence_text: str | None, radius: int = 450) -> str | None:
    if not decision_text:
        return None
    if evidence_text:
        idx = decision_text.lower().find(evidence_text.lower())
        if idx != -1:
            start = max(0, idx - radius)
            end = min(len(decision_text), idx + len(evidence_text) + radius)
            prefix = "..." if start > 0 else ""
            suffix = "..." if end < len(decision_text) else ""
            return f"{prefix}{decision_text[start:end].strip()}{suffix}"
    snippet = decision_text[:radius * 2].strip()
    return snippet + ("..." if len(decision_text) > radius * 2 else "")


def openrouter_embed_model() -> str | None:
    """The hosted OpenRouter embedder's model id when that backend is selected, else None.

    Mirrors PgRepo._get_embedder: EMBED_API_URL (the AI Gateway / worker client) wins, then either
    LOCAL_EMBED_MODEL=openrouter or an OPENROUTER_EMBED_MODEL override selects the paid hosted embedder."""
    if os.getenv("EMBED_API_URL"):
        return None
    from pipeline.models.embed import OPENROUTER_EMBED_MODEL_DEFAULT
    if os.getenv("LOCAL_EMBED_MODEL") == "openrouter" or os.getenv("OPENROUTER_EMBED_MODEL"):
        return os.getenv("OPENROUTER_EMBED_MODEL") or OPENROUTER_EMBED_MODEL_DEFAULT
    return None


def _model_inventory() -> list[dict]:
    from pipeline.models.embed import _cached
    cuad_bert = config.DATA_DIR / "derived" / "models" / "legal-bert-base-cuad"
    cuad_rob = config.DATA_DIR / "derived" / "models" / "roberta-large-cuad"
    laya_dir = config.DATA_DIR / "hf_cache" / "hub" / "models--convaiinnovations--laya"
    embed_api = bool(os.getenv("EMBED_API_URL"))
    hosted = openrouter_embed_model()
    if embed_api:
        qwen_kind, qwen_status = "hosted (EMBED_API_URL)", "active (remote)"
    elif hosted:
        qwen_kind = "hosted (OpenRouter)"
        qwen_status = "active" if config.key("OPENROUTER_API_KEY") else "missing key"
    else:
        qwen_kind = "local"
        qwen_status = "active" if _cached("Qwen/Qwen3-Embedding-0.6B") else "keyword fallback"
    from pipeline.link import patterns
    declared = os.getenv("EMBED_MODEL", "alibaba/qwen3-embedding-0.6b") if embed_api else hosted
    if (embed_api or hosted) and not patterns.corpus_compatible_model(declared):
        qwen_status = f"not compatible with the stored vectors ({patterns.corpus_model()})"
    return [
        {"id": "qwen3-embed", "name": declared or os.getenv("LOCAL_EMBED_MODEL", "Qwen/Qwen3-Embedding-0.6B"), "role": "Clause embedding & pattern matching", "kind": qwen_kind, "status": qwen_status},
        {"id": "legal-bert-cuad", "name": "legal-bert-base-cuad (fine-tuned)", "role": "CUAD clause-type classifier (decides the type)",
         "kind": "local" if cuad_bert.exists() else "int8 ONNX in the API", "status": "active" if cuad_bert.exists() or (_ONNX_DIR / "model.onnx").exists() else "missing"},
        {"id": "roberta-cuad", "name": "roberta-large-cuad (fine-tuned)", "role": "CUAD clause-type classifier", "kind": "local", "status": "active" if cuad_rob.exists() else "missing"},
        {"id": "jev", "name": f"jev:{os.getenv('JEV_MODEL', 'jev-1.14.0')} (TypeSafe)", "role": "Typed decisions, linking & severity", "kind": "keyed (TYPESAFE_API_KEY)", "status": "active" if config.key("TYPESAFE_API_KEY") else "missing key"},
        {"id": "scaledown-classify", "name": "scaledown/classify-1 (OpenRouter)", "role": "Hosted typed clause classification", "kind": "keyed (OPENROUTER_API_KEY)", "status": "active" if config.key("OPENROUTER_API_KEY") else "missing key"},
        {"id": "scaledown-extract", "name": "scaledown/extract (OpenRouter)", "role": "Hosted structured fact extraction", "kind": "keyed (OPENROUTER_API_KEY)", "status": "active" if config.key("OPENROUTER_API_KEY") else "missing key"},
        {"id": "laya", "name": "laya-typed-decisions", "role": "Local typed-decision fallback", "kind": "local", "status": "active" if laya_dir.exists() else "missing"},
        {"id": "gliner2", "name": "fastino/gliner2-base-v1", "role": "Local entity extraction (parties/dates)", "kind": "local", "status": "active" if _cached("fastino/gliner2-base-v1") else "missing"},
    ]


class RemoteEmbedder:
    """OpenAI-compatible `/embeddings` client for hosted Qwen3-Embedding-0.6B: Vercel AI Gateway
    (EMBED_API_URL=https://ai-gateway.vercel.sh/v1, EMBED_MODEL=alibaba/qwen3-embedding-0.6b, auth by the function's OIDC token),
    DeepInfra, or worker/embed_app.py. Documents are embedded without an instruction prompt, as the stored vectors were."""

    def __init__(self, url: str, token: str | None = None, model: str | None = None):
        self.url, self.token = url.rstrip("/"), token
        self.model = model or os.getenv("EMBED_MODEL", "alibaba/qwen3-embedding-0.6b")

    def embed(self, texts: list[str], kind: str = "doc"):
        import httpx
        import numpy as np

        token = self.token or os.getenv("AI_GATEWAY_API_KEY") or os.getenv("VERCEL_OIDC_TOKEN")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        endpoint = httpx.URL(self.url)
        if (endpoint.scheme not in {"http", "https"} or not endpoint.host or endpoint.userinfo
                or endpoint.query or endpoint.fragment):
            raise ValueError("Invalid embedding service URL")
        if "://" in self.model:
            raise ValueError("Invalid embedding model identifier")
        provider = {
            "ai-gateway.vercel.sh": "vercel-ai-gateway",
            "api.deepinfra.com": "deepinfra",
        }.get(endpoint.host, "other-embedding")
        payload = {"model": self.model, "input": list(texts)}
        r, body = spend.http_attempt(
            provider, self.model,
            lambda: httpx.post(f"{self.url}/embeddings", json=payload, headers=headers, timeout=20),
            stage="embedding",
        )
        r.raise_for_status()
        if body is None:
            raise ValueError("Embedding service returned an invalid response")
        rows = sorted(body["data"], key=lambda d: d["index"])
        arr = np.asarray([d["embedding"] for d in rows], dtype=np.float32)
        if arr.shape != (len(texts), 1024):  # the stored vectors are 1024-d Qwen3; anything else would match nonsense
            raise ValueError(f"embedding service returned shape {arr.shape}, expected ({len(texts)}, 1024)")
        return arr / np.clip(np.linalg.norm(arr, axis=1, keepdims=True), 1e-12, None)


_MAX_CROSSCHECKS = 40
_MIN_WORDS = 6  # segments under this are headings or section numbers
_MAX_ANALYZE_CLAUSES = 32


def meaningful_segment(text: str) -> bool:
    return len(text.split()) >= _MIN_WORDS
_MIN_ENC_SCORE = 0.15  # near-random across 34 CUAD labels (1/34 ~= 0.03) should abstain
_JEV_WAIT_S = 12  # seconds to wait for the Jev cross-check
_KEY_TERMS_WAIT_S = 15
_SPECIALISTS_WAIT_S = 18


def _trace_crosscheck(v: dict | None, ms: int | None) -> None:
    """Record the cross-check from its verification dict, so it works when a test stubs `_corroborate`."""
    v = v if isinstance(v, dict) else {}
    trace.step("crosscheck", status=v.get("status"), reason=v.get("reason"), votes=v.get("votes") or {},
               held_out_accuracy=v.get("held_out_accuracy"), ms=ms)


def _trace_weak(m: dict | None) -> bool:
    rejected = _weak_and_rejected(m)
    trace.step("gate_weak_and_rejected", **({"result": "abstain", "why": "crosscheck_rejected"} if rejected else {"result": "pass"}))
    return rejected


def _unavailable(stage: str, msg: str, cause: BaseException | None = None) -> "ModelUnavailable":
    err = ModelUnavailable(msg)
    err.__cause__ = cause
    trace.fail(stage, err)
    return err


def _weak_and_rejected(m: dict | None) -> bool:
    """A flag on weak wording evidence (type only, or cosine below the typical cut) abstains when Jev answers and rejects
    Legal-BERT's type (decision 44; until then Jev and ScaleDown both had to reject). Type only, on held-out CUAD (demo scope), this cuts wrong-type flags from 9.0% to 3.7%
    and out-of-scope flags from 5.9% to 3.3%, at the cost of in-scope recall 0.770 -> 0.685. The 0.4 floor alone let a plain
    "Term ... between Acme and Beta" line through as Exclusivity (cosine 0.46, Legal-BERT 21%). A check that failed, timed
    out or was skipped is not a rejection, so the flag stays, marked "Cross-check incomplete"."""
    if not m or not (m.get("matching_method") == "type_only" or m.get("unusual_wording")):
        return False
    v = m.get("verification")
    return bool(v) and v.get("agree") == 0


_PAID_CALLS: list[float] = []


def _paid_call_allowed(limit_per_minute: int = 600) -> bool:
    """shortcut: per-instance limit on paid specialist calls; a provider-side monthly cap is the real ceiling."""
    now = time.time()
    _PAID_CALLS[:] = [t for t in _PAID_CALLS if now - t < 60]
    if len(_PAID_CALLS) >= limit_per_minute:
        return False
    _PAID_CALLS.append(now)
    return True


class EmbeddingCreditOut(RuntimeError):
    """The hosted embedding service refused for lack of prepaid credit (HTTP 402)."""


class ModelUnavailable(RuntimeError):
    """A configured hosted model failed; the API answers 503 instead of guessing a clause type."""


class AnalyzeAdmissionError(ValueError):
    reason = "too_many_meaningful_clauses"

    def __init__(self, count: int, limit: int):
        super().__init__(self.reason)
        self.count = count
        self.limit = limit


def _segment_analysis(text: str) -> tuple[list[dict], list[bool]]:
    with trace.run_timed("segment") as seg:
        clauses = split_clauses(text)
        meaningful = [meaningful_segment(c["text"]) for c in clauses]
        seg["clauses"] = len(clauses)
        count = sum(meaningful)
        if count > _MAX_ANALYZE_CLAUSES:
            raise AnalyzeAdmissionError(count, _MAX_ANALYZE_CLAUSES)
    return clauses, meaningful


# Measured on the 1,799 held-out CUAD spans (34 types): share right for the Legal-BERT type, by agreement with Jev.
_AGREEMENT_ACCURACY = {"jev_agrees": 0.894, "jev_differs": 0.453}  # held-out CUAD, 1,799 spans; Jev agrees on 78%


class MemoryRepo:
    name = "memory (SYNTHETIC seed)"

    def __init__(self):
        self._flags = _load_flags()
        self._review = deepcopy(_SAMPLE_REVIEW)

    def flags(self) -> list[dict]:
        return self._flags

    def match(self, text: str) -> dict | None:
        """No-DB fallback: keyword match to a SYNTHETIC flag of the type, or a clearly disclosed synthetic fallback template."""
        trace.set_run(path="memory_keyword", fallback_reason="no_estimates")
        t = text.lower()
        for ctype, words in _KEYWORDS.items():
            if any(w in t for w in words):
                trace.step("keyword_match", result="pass", clause_type=ctype)
                found = next((f for f in self._flags if f["clause_type"] == ctype), None)
                if found:
                    return found
                base = deepcopy(_SAMPLE_FLAG)
                base.update({
                    "pattern_id": f"{ctype.lower().replace(' ', '_')}_0",
                    "clause_type": ctype,
                    "pattern_label": f"{ctype}: wording family (synthetic fallback)",
                    "matching_method": "keyword",
                    "model_run": "SYNTHETIC-fallback",
                    "explanation": "Keyword-only demo result with invented outcomes; no wording family was retrieved.",
                    "verification": {
                        "status": "single_model",
                        "summary": "Keyword fallback match (Postgres offline).",
                    },
                })
                return base
        trace.step("keyword_match", result="abstain", why="no_keyword")
        return None

    def analyze(self, text: str) -> dict:
        clauses, meaningful = _segment_analysis(text)
        return self._analyze_memory(clauses, meaningful)

    def _analyze_memory(self, clauses: list[dict], meaningful: list[bool]) -> dict:
        out = []
        flagged = 0
        for i, (c, ok) in enumerate(zip(clauses, meaningful)):
            trace.meta(i, c["text"], c["start"], c["end"])
            with trace.clause(i):
                m = self.match(c["text"])
            trace.outcome(i, m)
            if m:
                flagged += 1
                flag = _format_flag(m)
            else:
                flag = {"matched": False, "message": "No known clause pattern matched this text closely enough."}
            with trace.clause(i):
                if not ok:
                    search = _reference_result([], "not_checked", ["too_short"])
                else:
                    search = self.search_precedents(c["text"])
            flag.update(search)
            out.append({
                "position": c["position"],
                "heading": c["heading"],
                "text": c["text"],
                "matched": bool(m),
                **search,
                "flag": flag,
            })
        return {
            "total_clauses": len(out),
            "flagged_count": flagged,
            "abstained_count": len(out) - flagged,
            "clauses": out,
        }

    def trace_context(self) -> dict:
        """Models and thresholds for the trace header: the in-memory demo loads no model."""
        first = self._flags[0] if self._flags else {}
        return {"models": {"type": None, "embed": None, "crosscheck": None, "pattern_version": 0,
                           "estimates_run": first.get("model_run"),
                           "deployment": os.getenv("VERCEL_DEPLOYMENT_ID") or os.getenv("VERCEL_URL") or "local"},
                "thresholds": {"floor_sim": None, "typical_sim": None, "min_words": None, "max_crosschecks": None,
                               "crosscheck_wait_s": None}}

    def log_trace(self, record) -> None:
        pass

    def spend_cap_reached(self) -> bool:
        return False

    def specialists(self, text: str) -> dict:
        return {
            "classifications": [],
            "extractions": [],
            "note": "Live specialist panel requires Postgres / local & keyed backends.",
        }

    def patterns(self, clause_type: str | None = None) -> list[dict]:
        items = []
        for f in self._flags:
            if clause_type and f["clause_type"] != clause_type:
                continue
            items.append({
                "pattern_id": f["pattern_id"],
                "label": f.get("pattern_label") or f"{f['clause_type']} ({f['pattern_id']})",
                "clause_type": f["clause_type"],
                "member_count": f.get("n_contracts", 0),
                "exemplar": f.get("exemplar"),
                "model_run": f.get("model_run"),
                "rate": {
                    "per_contract_year": f["rate_per_contract_year"],
                    "interval_90": f["rate_interval_90"],
                    "interval_95": f["rate_interval_95"],
                },
                "severity": {
                    "median": f["severity_median"],
                    "interval_90": f["severity_interval_90"],
                },
                "sources": f["sources"],
                "caveats": f["caveats"],
            })
        return items

    def pattern_detail(self, pattern_id: int | str) -> dict | None:
        pats = self.patterns()
        p = next((x for x in pats if str(x["pattern_id"]) == str(pattern_id)), None)
        if not p:
            return None
        alts = [x for x in pats if x["clause_type"] == p["clause_type"] and str(x["pattern_id"]) != str(pattern_id)][:5]
        return {"pattern": p, "members": [], "alternatives": alts}

    def graph(self) -> dict:
        """Nodes and edges for the graph view: clause type -> wording family (-> contract, dispute on Postgres)."""
        pats = self.patterns()
        nodes = [{"id": f"t:{t}", "kind": "type", "label": t} for t in sorted({p["clause_type"] for p in pats})]
        nodes += [{"id": f"f:{p['pattern_id']}", "kind": "family", "label": p["label"], "clause_type": p["clause_type"],
                   "member_count": p["member_count"], "exemplar": p.get("exemplar"), "model_run": p.get("model_run"),
                   "rate": p["rate"]["per_contract_year"], "rate_interval_90": p["rate"]["interval_90"],
                   "severity_median": p["severity"]["median"]} for p in pats]
        edges = [{"source": f"t:{p['clause_type']}", "target": f"f:{p['pattern_id']}", "kind": "has_family"} for p in pats]
        return {"nodes": nodes, "edges": edges, "meta": {"repo": self.name, "disputes_total": 0}}

    def overview(self) -> dict:
        by_status = {}
        for r in self._review:
            by_status[r["status"]] = by_status.get(r["status"], 0) + 1
        ctypes = {}
        for f in self._flags:
            ct = f["clause_type"]
            ctypes[ct] = ctypes.get(ct, 0) + 1
        return {
            "repo": self.name,
            "embed_model": "keyword-fallback (no Postgres)",
            "pattern_version": 0,
            "min_similarity": 0.6,
            "counts": {
                "contracts": 0,
                "clauses": 0,
                "patterns": len(self._flags),
                "disputes": 0,
                "attributions_total": len(self._review),
                "attributions_by_status": by_status,
                "severity_scored": 0,
            },
            "clause_types": [{"clause_type": k, "pattern_count": v, "clause_count": 0} for k, v in ctypes.items()],
            "dispute_forums": [],
            "models": _model_inventory(),
        }

    def review(self, status: str = "proposed") -> list[dict]:
        if status == "all":
            return list(self._review)
        return [r for r in self._review if r["status"] == status]

    def review_summary(self) -> dict[str, int]:
        counts = {"proposed": 0, "approved": 0, "rejected": 0, "edited": 0}
        for r in self._review:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        return counts

    def update(self, id: int, status: str, edit: dict | None = None) -> dict | None:
        for r in self._review:
            if r["id"] == id:
                r.update(status=status, **(edit or {}))
                return r
        return None

    def search_precedents(self, text, vec=None, clause_type=None, min_sim=0.72, limit=3):
        return _reference_result([], "unavailable", ["reference_store_unavailable"])

    def retrieve_precedents(self, text: str, vec=None, clause_type: str | None = None,
                           min_sim: float = 0.72, limit: int = 3) -> list[dict]:
        return self.search_precedents(text, vec, clause_type, min_sim, limit)["precedents"]

    def contract_litigation_summary(self, contract_id: int) -> dict:
        return {
            "contract_id": contract_id,
            "status": "unknown",
            "verified_match": False,
            "relationships": [],
            "cases": [],
            "safe_to_assume_no_litigation": False,
            "note": "No verified public match found; status is unknown, not 'no litigation' or 'safe'.",
        }


class PgRepo(MemoryRepo):
    """Review queue from `attribution`; patterns and estimates from Postgres once pipeline.link.patterns and
    pipeline.stats.estimates have run (until then, the SYNTHETIC seed flags and keyword match)."""
    name = "postgres"
    _REVIEWED_MECHANISM_MIN_SIM = 0.60
    _REVIEWED_MECHANISM_MIN_MARGIN = 0.03

    def __init__(self, conn, embedder=None, spend_ledger=None):
        super().__init__()
        self.conn, self._embedder = conn, embedder
        self._embedder_reason = None  # why a configured embedder was refused (never a silent substitution)
        self.spend_ledger = spend_ledger
        self.version = int(os.getenv("PATTERN_VERSION", "1"))
        self._est, self._est_at, self._lookups = None, 0.0, {}
        self._analogies, self._analogies_at = None, 0.0
        self._reference_policy = os.getenv("QUANTIFY_RETRIEVAL_POLICY", "frozen")
        if self._reference_policy not in {"frozen", "simple", "bge", "qwen_pair", "qwen_joint", "grounded",
                                         "span_relation", "grounded_constrained", "openrouter"}:
            raise ValueError("Unknown reference retrieval policy")
        self._reference_index = None
        self._reference_reranker = None
        self._grounded_assessor = None
        self._grounded_diagnostics = None
        self._span_relation_assessor = None
        self._span_relation_diagnostics = None
        self._grounded_constrained_assessor = None
        self._grounded_constrained_diagnostics = None
        if self._reference_policy != "frozen":
            from .reference_index import IndexCache, QWEN_JOINT_RERANKER, QWEN_PAIR_RERANKER, ReferenceReranker
            self._reference_index = IndexCache()
            if self._reference_policy == "bge":
                self._reference_reranker = ReferenceReranker()
            elif self._reference_policy == "qwen_pair":
                self._reference_reranker = QWEN_PAIR_RERANKER
            elif self._reference_policy == "qwen_joint":
                self._reference_reranker = QWEN_JOINT_RERANKER
            elif self._reference_policy == "grounded":
                from pipeline.models.grounded_reference import GROUNDED_ASSESSOR
                self._grounded_assessor = GROUNDED_ASSESSOR
            elif self._reference_policy == "span_relation":
                from pipeline.models.span_relation import SPAN_RELATION_ASSESSOR
                self._span_relation_assessor = SPAN_RELATION_ASSESSOR
            elif self._reference_policy == "grounded_constrained":
                from pipeline.models.grounded_constrained import ASSESSOR
                self._grounded_constrained_assessor = ASSESSOR
            elif self._reference_policy == "openrouter":
                self._reference_reranker = ReferenceReranker("openrouter", spend_check=self.spend_cap_reached)
        self._encoder = None
        self._roberta_encoder = None
        self._gliner = None
        self._laya = None

    def _local_device_options(self):
        return {"device": "cpu"} if self._reference_policy in {"span_relation", "grounded_constrained"} else {}

    def _get_embedder(self):
        if self._embedder is None:
            embed_url = os.getenv("EMBED_API_URL")
            model = os.getenv("LOCAL_EMBED_MODEL", "qwen3-0.6b")
            openrouter_model = os.getenv("OPENROUTER_EMBED_MODEL")
            if embed_url:
                self._embedder = RemoteEmbedder(embed_url, os.getenv("EMBED_API_TOKEN"))
            elif openrouter_embed_model():
                # Hosted OpenRouter embedding (default qwen/qwen3-embedding-4b at 1024 dims): a paid remote
                # embedder like RemoteEmbedder, so the spend cap removes it the same way.
                try:
                    from pipeline.models.embed import OpenRouterEmbed
                    self._embedder = OpenRouterEmbed("openrouter", model=openrouter_model or None)
                except Exception:
                    self._embedder = False
            else:
                try:
                    from pipeline.models.embed import get_embedder
                    self._embedder = get_embedder(model, **self._local_device_options())
                except Exception:
                    self._embedder = False
            if self._embedder:
                # The stored pattern centroids and clause vectors were built with one Qwen3-Embedding size. A
                # different size is a different space, so a cosine against it is meaningless: refuse it and
                # report why, instead of silently matching nonsense.
                from pipeline.link import patterns
                declared = getattr(self._embedder, "model", None) or getattr(self._embedder, "name", None)
                if not patterns.corpus_compatible_model(declared):
                    self._embedder, self._embedder_reason = False, "embed_model_mismatch"
        return self._embedder or None

    @staticmethod
    def _is_paid_remote(emb) -> bool:
        """Embedders whose calls cost money: the hosted /embeddings client or the OpenRouter embedder."""
        return isinstance(emb, RemoteEmbedder) or getattr(emb, "name", None) == "openrouter"

    def _get_encoder(self):
        """Fine-tuned Legal-BERT: full precision when the local weights exist, else the int8 ONNX copy bundled with the API
        (agrees with full precision on 97.4% of held-out CUAD spans; accuracy 0.795 against 0.798)."""
        if self._encoder is None:
            d = config.DATA_DIR / "derived" / "models" / "legal-bert-base-cuad"
            if d.exists():
                from pipeline.models.encoder_cls import EncoderClassifier
                self._encoder = EncoderClassifier(d, **self._local_device_options())
            elif (_ONNX_DIR / "model.onnx").exists():
                try:
                    from pipeline.models.encoder_onnx import OnnxEncoderClassifier
                    self._encoder = OnnxEncoderClassifier(_ONNX_DIR)
                except Exception as e:  # bundled but broken: never fall back to an untyped match
                    raise _unavailable("type_model", f"Legal-BERT ONNX failed to load: {e}", e) from e
            elif os.getenv("VERCEL"):
                raise _unavailable("type_model", "the Legal-BERT ONNX model was not bundled with this deployment")
            else:
                self._encoder = False
        return self._encoder or None

    @staticmethod
    def _embed(emb, texts):
        import numpy as np

        run = spend._RUN.get()
        cache = None
        key = (id(emb), tuple(texts))
        if run is not None:
            cache = getattr(run, "_embedding_cache", None)
            if cache is None:
                cache = run._embedding_cache = {}
            if key in cache:
                trace.run_step("embed_cache", status="hit", texts=len(texts))
                ok, value = cache[key]
                if ok:
                    return value
                raise value
        try:
            with trace.run_timed("embed_batch", n=len(texts)):
                value = np.asarray(emb.embed(texts), dtype=np.float32)
            if value.ndim != 2 or value.shape[0] != len(texts) or value.shape[1] == 0 or not np.isfinite(value).all():
                raise ValueError("embedding provider returned invalid vectors")
            if cache is not None:
                cache[key] = (True, value)
            return value
        except Exception as e:
            # A hosted embedder answers 402 when prepaid credit or a budget runs out: drop to the labelled type-only
            # path, never 503. httpx carries the status on .response; OpenRouterEmbed attaches it to its error.
            status = getattr(getattr(e, "response", None), "status_code", None) or getattr(e, "status_code", None)
            if status == 402:
                error = EmbeddingCreditOut(str(e))
                if cache is not None:
                    cache[key] = (False, error)
                raise error from e
            error = _unavailable("embedding", f"embedding service failed: {e}", e)
            if cache is not None:
                cache[key] = (False, error)
            raise error from e

    def _type_labels(self) -> list[str]:
        enc = self._get_encoder()
        return list(getattr(enc, "labels", None) or enc.model.config.label2id)

    def _corroborate(self, text: str, label: str) -> dict:
        """Ask Jev the same 34-label question Legal-BERT answered. Jev does not change the type (Legal-BERT is right more often
        when they differ); its agreement says how far to trust it. ScaleDown tags key terms but is not a correctness check
        (decision 44): on held-out CUAD the weak-wording rule does as well with Jev alone."""
        from concurrent.futures import wait
        from pipeline.models.systemone import SystemOneClassifier, get_client
        if self.spend_cap_reached():
            return {"status": "single_model", "votes": {}, "reason": "spend_cap", "summary": f"Legal-BERT typed this {label}. Cross-check skipped: monthly spend cap reached."}
        labels, body = self._type_labels(), self._strip_heading(text)
        if not _paid_call_allowed():
            return {"status": "single_model", "votes": {}, "reason": "rate_limit", "summary": f"Legal-BERT typed this {label}. Cross-check skipped: rate limit reached."}
        pool = ThreadPoolExecutor(max_workers=1)
        stage = None
        try:
            stage, fut = spend.submit(pool, "jev", lambda: SystemOneClassifier(get_client("jev")).classify(body, labels))
            done, _ = wait([fut], timeout=_JEV_WAIT_S)
            if fut not in done:
                stage.stop()
                raise TimeoutError
            vote = fut.result()["label"]
        except Exception as e:
            logging.getLogger(__name__).warning("jev corroboration failed: %s (run %s)", type(e).__name__, getattr(spend._RUN.get(), "id", None))
            return {"status": "single_model", "votes": {}, "reason": "no_answer", "summary": f"Legal-BERT typed this {label}. Cross-check incomplete (Jev did not answer)."}
        finally:
            if stage is not None:
                stage.stop()
            pool.shutdown(wait=False, cancel_futures=True)
        agree = vote == label
        acc = _AGREEMENT_ACCURACY["jev_agrees" if agree else "jev_differs"]
        summary = (f"Legal-BERT and Jev both typed this {label}: on held-out CUAD clauses Legal-BERT was right {acc:.0%} of the time when Jev agreed."
                   if agree else f"Legal-BERT typed this {label}; Jev says {vote}. When Jev differs, Legal-BERT was right {acc:.0%} of the time on held-out CUAD clauses.")
        return {"status": "verified" if agree else "divergent", "votes": {"jev": vote}, "agree": int(agree), "held_out_accuracy": acc, "summary": summary}

    def _crosscheck(self, text: str, label: str) -> dict:
        """`_corroborate`, timed, with the outcome recorded as a trace step."""
        t0 = time.perf_counter()
        v = self._corroborate(text, label)
        _trace_crosscheck(v, int((time.perf_counter() - t0) * 1000))
        return v

    def _get_roberta_encoder(self):
        if self._roberta_encoder is None:
            d = config.DATA_DIR / "derived" / "models" / "roberta-large-cuad"
            if d.exists():
                from pipeline.models.encoder_cls import EncoderClassifier
                self._roberta_encoder = EncoderClassifier(d, **self._local_device_options())
            else:
                self._roberta_encoder = False
        return self._roberta_encoder or None

    def _get_gliner(self):
        if self._gliner is None:
            try:
                from pipeline.models.extract_local import GLiNER2Extractor
                self._gliner = GLiNER2Extractor(**self._local_device_options())
            except Exception:
                self._gliner = False
        return self._gliner or None

    def _get_laya(self):
        if self._laya is None:
            try:
                from pipeline.models.systemone import get_client
                self._laya = get_client("laya", **self._local_device_options())
            except Exception:
                self._laya = False
        return self._laya or None

    def _published_analogies(self) -> list[dict]:
        from .litigation import load_published_analogies
        if self._reference_policy != "frozen":
            run = spend._RUN.get()
            if run is None:
                return load_published_analogies(self.conn)
            if not hasattr(run, "_reference_sources"):
                run._reference_sources = load_published_analogies(self.conn)
            return run._reference_sources
        if self._analogies is None or time.time() - self._analogies_at > 60:
            self._analogies = load_published_analogies(self.conn)
            self._analogies_at = time.time()
        return self._analogies

    @staticmethod
    def _precedent_output(item, similarity, retrieval_basis, retrieval_margin=None, clause_similarity=None):
        result = {
            "case_key": item["case_key"],
            "clause_id": item["reference_clause"]["clause_id"],
            "case_name": item["case_name"],
            "court": item["court"],
            "docket": item["docket"],
            "decision_date": item["decision_date"],
            "clause_type": item["clause_type"],
            "similarity": round(similarity, 3),
            "retrieval_basis": retrieval_basis,
            "relationship": "analogous_different_agreement",
            "different_agreement": True,
            "similarity_basis": item["similarity_basis"],
            "material_differences": item["material_differences"],
            "holding": item["holding"],
            "amounts": item["amounts"],
            "sources": item["sources"],
            "limitations": item["limitations"],
            "reference_clause": item["reference_clause"],
            "comparison_scope": "reviewed_reference_clause",
            "draft_analysis": False,
        }
        if retrieval_margin is not None:
            result["retrieval_margin"] = round(retrieval_margin, 3)
        if clause_similarity is not None:
            result["clause_similarity"] = round(clause_similarity, 3)
        return result

    def search_precedents(self, text, vec=None, clause_type=None, min_sim=0.72, limit=3):
        """Search independently of the family outcome. Legacy callers can request just the list."""
        with trace.timed("precedent_retrieval", policy=self._reference_policy) as timing:
            run = spend._RUN.get()
            fallback = run.trace.fallback_reason if run else None
            if vec is None and fallback in {"no_embedder", "spend_cap", "credit_out_402"}:
                trace.step("precedents", result="skipped", why=fallback)
                timing["result"] = "empty"
                return _reference_result([], "unavailable", [fallback])
            items = self._published_analogies()
            vetted = self._grounded_assessor or self._span_relation_assessor or self._grounded_constrained_assessor
            if items and clause_type is None:
                enc_cls = self._classify_encoder(text)
                clause_type = enc_cls["label"] if enc_cls else None
            if vetted:
                # An assessor policy keeps only accepted candidates (_retrieve_candidate discards legacy hits),
                # so skip the legacy retrievals instead of paying embeddings for hits that are thrown away.
                results, searched, problems = [], True, []
            else:
                results, searched, problems = self._retrieve_precedents(text, vec, clause_type, min_sim, limit, items)
                if not results and items and limit > 0:
                    results, completed, missing = self._retrieve_reviewed_mechanisms(text, vec, clause_type, items)
                    searched = searched or completed
                    problems.extend(missing)
            if self._reference_policy != "frozen" and items and limit > 0:
                results, completed, missing = self._retrieve_candidate(text, vec, items, results, limit, clause_type)
                searched = completed if vetted else searched or completed
                problems.extend(missing)
            timing["result"] = "found" if results else "empty"
            coverage = "partial" if problems and searched else "unavailable" if problems else "complete"
            return _reference_result(results, coverage, problems)

    def _retrieve_candidate(self, text, vec, items, previous, limit, clause_type):
        from . import reference_index as ri
        from pipeline.models.embed import Local
        from pipeline.link.patterns import normalise

        run = spend._RUN.get()
        assessor = self._grounded_assessor or self._span_relation_assessor or self._grounded_constrained_assessor
        # Only a non-assessor policy carries legacy hits in (`search_precedents` stops computing them for an
        # assessor, which keeps only what it assesses), so there is nothing left to report as omitted.
        try:
            rows, identity, allowed = ri.request_inventory(items, run)
        except ValueError as exc:
            return [], False, [str(exc) if str(exc) in {"reference_identity_conflict", "reference_inventory_over_limit"}
                                else "reference_inventory_invalid"]
        legacy = [] if assessor else [r for r in previous if (r["case_key"], r["clause_id"]) in allowed]
        problems = ["incomplete_reviewed_metadata"] if len(rows) != len(items) else []
        # The same-type lane in ri.rank needs each reference row's stored clause vector. Legacy retrieval
        # backfilled a missing one with a paid embed batch; with that lane skipped under an assessor policy
        # the backfill no longer runs, so the recall limit is reported instead of failing silently.
        if clause_type is not None and any(item.get("clause_type") == clause_type and item.get("embedding") is None
                                           for _, _, item in rows):
            problems.append("reference_embeddings_missing")
        if not rows:
            return legacy, False, problems or ["no_eligible_references"]
        emb = self._paid_embedder()
        if not isinstance(emb, Local) or getattr(emb, "name", None) != "qwen3-0.6b":
            return legacy, False, problems + ["local_qwen3_embedder_required"]
        maximum = ri.RERANKER_MAX_CLAUSES if self._reference_reranker else ri.MAX_CLAUSES
        if self._grounded_assessor:
            from pipeline.models import grounded_reference_config as gc
            assessor_config = gc
        elif self._span_relation_assessor:
            from pipeline.models import span_relation_config as sc
            assessor_config = sc
        elif self._grounded_constrained_assessor:
            from pipeline.models import grounded_constrained as cc
            assessor_config = cc
        if assessor:
            maximum = assessor_config.MAX_CLAUSES
        # A remote reranker charges the run's clause admission itself (see ReferenceReranker._assess_remote);
        # admitting here too would bill every clause twice.
        remote_reranker = bool(self._reference_reranker) and getattr(self._reference_reranker, "is_remote", False)
        if not remote_reranker and not ri.admit_clause(run, maximum):
            return legacy, False, problems + ["reference_budget_exhausted"]
        try:
            index = self._reference_index.get(os.getenv("QUANTIFY_REFERENCE_INDEX"),
                                              os.getenv("QUANTIFY_REFERENCE_INDEX_SHA256"), rows, identity)
        except (OSError, KeyError, ValueError) as exc:
            reason = str(exc)
            known = {"reference_index_unconfigured", "reference_index_digest_mismatch",
                     "reference_index_identity_mismatch", "reference_model_unavailable", "reference_vectors_invalid"}
            return legacy, False, problems + [reason if reason in known else "reference_index_unavailable"]
        if vec is None:
            vec = self._embed(emb, [normalise(text)])[0]
        try:
            candidates, ranking = ri.rank(rows, index, vec, clause_type)
        except (ValueError, TypeError) as exc:
            raise _unavailable("embedding", "reviewed-reference scoring failed", exc) from exc

        basis, priority = "reviewed_reference_fields", "support"
        reranker = self._reference_reranker
        if assessor:
            policy = self._reference_policy
            cfg = assessor_config
            basis, priority = f"reviewed_reference_{policy}", "composite"
            for *_, evidence in ranking:
                evidence["accepted"] = False
            assessments = [(key, {"Q": item["clause_quote"], "B": item["similarity_basis"],
                                  "I": item["issue"], "M": item["material_differences"]}, evidence)
                           for _, key, item, evidence in candidates]
            diagnostics = getattr(self, f"_{policy}_diagnostics")
            bounds = {"max_width": cfg.MAX_WIDTH} if self._span_relation_assessor else {"output_tokens": cfg.OUTPUT_TOKENS}
            with trace.timed(f"reference_{policy}", model=cfg.REPO, device=cfg.DEVICE, dtype=cfg.DTYPE,
                             context_tokens=cfg.CONTEXT_TOKENS, batch=cfg.BATCH, **bounds) as timing:
                extra = assessor.assess(text, assessments, request_started=getattr(run, "started", None),
                                        diagnostics=diagnostics)
                timing["partial_reasons"] = extra
                problems.extend(extra)
        elif reranker:
            basis, priority = "reviewed_reference_cross_encoder", reranker.support_key
            for *_, evidence in ranking:
                evidence["accepted"] = False
            try:
                with trace.timed("reference_reranker", model=reranker.name, max_tokens=reranker.max_tokens,
                                 device=getattr(reranker, "device", "cpu"), dtype="float32", batch=reranker.batch,
                                 activation=getattr(reranker, "activation",
                                                    "yes_minus_no" if reranker.is_qwen else "identity")) as timing:
                    if reranker.is_joint:
                        timing["partial_reasons"] = ["reference_reranker_unavailable"]
                    reranker_problems = reranker.assess(text, candidates, spend._RUN.get(), timing)
                    if reranker.is_joint:
                        timing["partial_reasons"] = reranker_problems
                    problems.extend(reranker_problems)
            except (RuntimeError, ImportError, OSError, ValueError, MemoryError) as exc:
                problems.append("reference_reranker_unavailable")
                trace.step("reference_reranker_failure", error_class=type(exc).__name__)
        kept = {r["case_key"] for r in legacy}
        admitted = sorted((r for r in candidates if r[3]["accepted"]),
                          key=lambda r: (-r[3][priority], -r[0], r[1]))
        admitted_hits = []
        for similarity, (key, _), item, evidence in admitted:
            if key not in kept:
                hit = self._precedent_output(item, similarity, basis)
                if reranker and reranker.is_joint:
                    hit["reranker_margin"] = evidence[priority]
                elif reranker:
                    hit["reranker_logit"] = round(evidence[reranker.support_key], 4)
                    hit["reranker_evidence_gap"] = round(evidence[reranker.gap_key], 4)
                admitted_hits.append(hit)
                kept.add(key)
        # Vetted candidate hits lead; legacy cosine hits only fill the remainder up to limit.
        results = (admitted_hits + legacy)[:limit]
        trace.step("reviewed_reference_candidates", policy=self._reference_policy, index_inventory=identity,
                   depth_per_lane=ri.DEPTH, candidate_count=len(candidates), reported_depth_per_lane=min(12, len(ranking)),
                   rows=[{"case_key": key, "clause_id": cid, "rank": position,
                          "type_agrees": item.get("clause_type") == clause_type if clause_type else None,
                          **{k: round(v, 6) if isinstance(v, float) and k != ri.QWEN_JOINT_MARGIN else v
                             for k, v in evidence.items()}}
                         for position, (_, (key, cid), item, evidence) in enumerate(ranking, start=1)
                         if position <= 12 or (evidence["typed_rank"] or 13) <= 12])
        completed = not (self._span_relation_assessor or self._grounded_constrained_assessor) or any(
            "decision" in evidence.get(self._reference_policy, {}) for _, _, _, evidence in candidates
        )
        return results, completed or not problems, problems

    def _retrieve_reviewed_mechanisms(self, text, vec, clause_type, items):
        """Search reviewed mechanism documents only after clause-text retrieval abstains."""
        import numpy as np
        import re
        from pipeline.link import patterns
        from pipeline.models.embed import Local

        def skipped(reason, **details):
            trace.step("reviewed_mechanism_retrieval", result="skipped", why=reason, **details)
            unavailable = {"clause_type_unavailable", "local_qwen3_embedder_required",
                           "reviewed_mechanism_metadata_unavailable", "credit_out_402"}
            return [], False, [reason] if reason in unavailable else []

        if clause_type is None:
            return skipped("clause_type_unavailable")
        # Development exposed false positives outside this qualified mechanism.
        # Keep all other types on the original clause-text retrieval path.
        license_types = {"Anti-Assignment", "Non-Transferable License"}
        if clause_type not in license_types:
            return skipped("outside_qualified_license_transfer_types")

        def license_transfer_context(value):
            return (
                isinstance(value, str)
                and re.search(r"\blicen[cs]\w*", value, re.I)
                and re.search(r"\b(?:(?:non[- ]?)?transfer|assign|consent)\w*", value, re.I)
            )

        if not license_transfer_context(text):
            return skipped("license_transfer_query_context_unavailable")
        emb = self._paid_embedder()
        if not isinstance(emb, Local) or getattr(emb, "name", None) != "qwen3-0.6b":
            return skipped("local_qwen3_embedder_required")

        if vec is None:
            try:
                batch = np.asarray(self._embed(emb, [patterns.normalise(text)]), dtype=np.float32)
            except EmbeddingCreditOut:
                return skipped("credit_out_402")
            except (TypeError, ValueError, OverflowError) as exc:
                raise _unavailable("embedding", "embedding service returned an invalid query vector", exc) from exc
            if batch.shape != (1, 1024) or not np.isfinite(batch).all():
                cause = ValueError("invalid query embedding batch")
                raise _unavailable("embedding", "embedding service returned an invalid query vector", cause) from cause
            vec = batch[0]
        try:
            query_vec = np.asarray(vec, dtype=np.float32)
        except (TypeError, ValueError, OverflowError) as exc:
            raise _unavailable("embedding", "embedding service returned an invalid query vector", exc) from exc
        if query_vec.ndim != 1 or query_vec.shape != (1024,) or not np.isfinite(query_vec).all():
            cause = ValueError("invalid query vector")
            raise _unavailable("embedding", "embedding service returned an invalid query vector", cause) from cause

        # The candidate store uses the identical frozen composite and doc-mode normalization.
        # Seed its legacy fallback from that matrix as well, avoiding a corpus embed per request.
        if self._reference_index is not None:
            from . import reference_index as ri
            try:
                rows, source, _ = ri.request_inventory(items, spend._RUN.get())
                index = self._reference_index.get(os.getenv("QUANTIFY_REFERENCE_INDEX"),
                                                  os.getenv("QUANTIFY_REFERENCE_INDEX_SHA256"), rows, source)
            except (OSError, KeyError, ValueError):
                pass  # The candidate lane records the unavailable/stale index in the final outcome.
            else:
                for (_, _, item), vector in zip(rows, index.vectors[:, 0]):
                    item["_reviewed_mechanism_embedder"] = emb
                    item["_reviewed_mechanism_embedding"] = vector
        documents = []
        for item in items:
            issue = item.get("issue")
            basis = item.get("similarity_basis")
            quote = item.get("clause_quote") or item.get("text")
            if not all(isinstance(value, str) and value.strip() for value in (issue, basis, quote)):
                continue
            item["_reviewed_mechanism_document"] = (
                f"Issue: {issue}\nReviewed similarity basis: {basis}\nReference clause: {quote}"
            )
            if item.get("_reviewed_mechanism_embedder") is not emb:
                item["_reviewed_mechanism_embedder"] = emb
                item["_reviewed_mechanism_embedding"] = None
            if item.get("_reviewed_mechanism_embedding") is None:
                documents.append(item)

        if not any(item.get("_reviewed_mechanism_document") for item in items):
            return skipped("reviewed_mechanism_metadata_unavailable")
        if documents:
            try:
                vectors = np.asarray(self._embed(
                    emb,
                    [patterns.normalise(item["_reviewed_mechanism_document"]) for item in documents],
                ), dtype=np.float32)
                if vectors.shape != (len(documents), 1024) or not np.isfinite(vectors).all():
                    cause = ValueError("invalid reviewed mechanism embedding batch")
                    raise _unavailable("embedding", "reviewed reference embedding is invalid", cause) from cause
                for item, vector in zip(documents, vectors):
                    item["_reviewed_mechanism_embedding"] = vector
            except EmbeddingCreditOut:
                return skipped("credit_out_402")
            except (TypeError, ValueError, OverflowError) as exc:
                raise _unavailable("embedding", "reviewed reference embedding is invalid", exc) from exc

        by_case = {}
        for item in items:
            vector = item.get("_reviewed_mechanism_embedding")
            if vector is None or not item.get("_reviewed_mechanism_document"):
                continue
            try:
                ref_vec = np.asarray(vector, dtype=np.float32)
            except (TypeError, ValueError, OverflowError) as exc:
                raise _unavailable("embedding", "reviewed reference embedding is invalid", exc) from exc
            if ref_vec.shape != query_vec.shape or not np.isfinite(ref_vec).all():
                cause = ValueError("invalid reviewed mechanism vector")
                raise _unavailable("embedding", "reviewed reference embedding is invalid", cause) from cause
            similarity = float(query_vec @ ref_vec)
            if not np.isfinite(similarity):
                cause = ValueError("nonfinite similarity")
                raise _unavailable("embedding", "reviewed reference similarity is invalid", cause) from cause
            case_key = item.get("case_key")
            if not isinstance(case_key, str) or not case_key:
                continue
            candidate = {"item": item, "similarity": similarity}
            previous = by_case.get(case_key)
            if previous is None or (similarity, -int(item["clause_id"])) > (
                previous["similarity"], -int(previous["item"]["clause_id"])
            ):
                by_case[case_key] = candidate

        ranked = sorted(by_case.values(), key=lambda x: (-x["similarity"], x["item"]["case_key"]))
        if len(ranked) < 2:
            return skipped("insufficient_distinct_cases", candidate_cases=len(ranked))
        top, runner_up = ranked[:2]
        margin = top["similarity"] - runner_up["similarity"]
        details = {
            "retrieval_basis": "reviewed_mechanism_embedding",
            "score": round(top["similarity"], 3),
            "minimum_score": self._REVIEWED_MECHANISM_MIN_SIM,
            "runner_up_case_key": runner_up["item"]["case_key"],
            "runner_up_score": round(runner_up["similarity"], 3),
            "margin": round(margin, 3),
            "minimum_margin": self._REVIEWED_MECHANISM_MIN_MARGIN,
            "candidate_cases": len(ranked),
        }
        if top["item"].get("clause_type") not in license_types:
            return skipped("top_case_type_mismatch", **details, top_case_type=top["item"].get("clause_type"))
        if not all(license_transfer_context(top["item"].get(field)) for field in ("issue", "similarity_basis")):
            return skipped("reviewed_license_transfer_context_unavailable", **details)
        details["type_compatibility"] = (
            "exact" if top["item"]["clause_type"] == clause_type else "reviewed_license_transfer_context"
        )
        if top["similarity"] < self._REVIEWED_MECHANISM_MIN_SIM:
            return skipped("below_minimum_score", **details)
        if margin < self._REVIEWED_MECHANISM_MIN_MARGIN:
            return skipped("insufficient_case_margin", **details)

        item = top["item"]
        clause_similarity = None
        raw_emb = item.get("embedding")
        if raw_emb is not None:
            try:
                if hasattr(raw_emb, "to_numpy"):
                    raw_emb = raw_emb.to_numpy()
                clause_vec = np.asarray(raw_emb, dtype=np.float32)
            except (TypeError, ValueError, OverflowError) as exc:
                raise _unavailable("embedding", "stored precedent embedding is invalid", exc) from exc
            if clause_vec.shape != query_vec.shape or not np.isfinite(clause_vec).all():
                cause = ValueError("invalid precedent vector")
                raise _unavailable("embedding", "stored precedent embedding is invalid", cause) from cause
            clause_similarity = float(query_vec @ clause_vec)
            if not np.isfinite(clause_similarity):
                cause = ValueError("nonfinite similarity")
                raise _unavailable("embedding", "precedent similarity is invalid", cause) from cause
        trace.step("reviewed_mechanism_retrieval", result="pass", **details)
        return [self._precedent_output(
            item, top["similarity"], "reviewed_mechanism_embedding", retrieval_margin=margin,
            clause_similarity=clause_similarity,
        )], True, []

    def _retrieve_precedents(self, text, vec, clause_type, min_sim, limit, items):
        import numpy as np
        from pipeline.link import patterns

        def skipped(reason):
            trace.step("precedents", result="skipped", why=reason)
            completed = reason == "no_compatible_reference_type"
            return [], completed, [] if completed else [reason]

        if not items:
            return skipped("no_published_references")
        if clause_type is None:
            return skipped("clause_type_unavailable")
        items = [it for it in items if it.get("clause_type") == clause_type]
        if not items:
            return skipped("no_compatible_reference_type")
        if vec is None:
            emb = self._paid_embedder()
            if not emb:
                return skipped(self._no_embedder_reason())
            try:
                batch = np.asarray(self._embed(emb, [patterns.normalise(text)]), dtype=np.float32)
            except EmbeddingCreditOut:
                return skipped("credit_out_402")
            except (TypeError, ValueError, OverflowError) as exc:
                raise _unavailable("embedding", "embedding service returned an invalid query vector", exc) from exc
            if batch.shape != (1, 1024) or not np.isfinite(batch).all():
                cause = ValueError("invalid query embedding batch")
                raise _unavailable("embedding", "embedding service returned an invalid query vector", cause) from cause
            vec = batch[0]
        missing = [it for it in items if it.get("embedding") is None]
        if missing:
            emb = self._paid_embedder()
            if emb:
                try:
                    mvecs = np.asarray(self._embed(emb, [patterns.normalise(it["text"]) for it in missing]), dtype=np.float32)
                    if mvecs.shape != (len(missing), 1024) or not np.isfinite(mvecs).all():
                        cause = ValueError("embedding batch length mismatch")
                        raise _unavailable("embedding", "embedding service returned an invalid batch", cause) from cause
                    for it, mv in zip(missing, mvecs):
                        it["embedding"] = mv
                except EmbeddingCreditOut:
                    trace.step("precedent_embedding", result="skipped", why="credit_out_402")
                except (TypeError, ValueError, OverflowError) as exc:
                    raise _unavailable("embedding", "embedding service returned an invalid batch", exc) from exc
            else:
                trace.step("precedent_embedding", result="skipped", why=self._no_embedder_reason())
        try:
            query_vec = np.asarray(vec, dtype=np.float32)
        except (TypeError, ValueError, OverflowError) as exc:
            raise _unavailable("embedding", "embedding service returned an invalid query vector", exc) from exc
        if query_vec.ndim != 1 or not np.isfinite(query_vec).all():
            cause = ValueError("invalid query vector")
            raise _unavailable("embedding", "embedding service returned an invalid query vector", cause) from cause
        scored: dict[str, dict] = {}
        for it in items:
            raw_emb = it.get("embedding")
            if raw_emb is None:
                continue
            try:
                if hasattr(raw_emb, "to_numpy"):
                    pvec = np.asarray(raw_emb.to_numpy(), dtype=np.float32)
                else:
                    pvec = np.asarray(raw_emb, dtype=np.float32)
            except (TypeError, ValueError, OverflowError) as exc:
                raise _unavailable("embedding", "stored precedent embedding is invalid", exc) from exc
            if pvec.ndim != 1 or pvec.shape != query_vec.shape or not np.isfinite(pvec).all():
                cause = ValueError("invalid precedent vector")
                raise _unavailable("embedding", "stored precedent embedding is invalid", cause) from cause
            if it["clause_type"] != clause_type:
                continue
            sim = float(query_vec @ pvec)
            if not np.isfinite(sim):
                cause = ValueError("nonfinite similarity")
                raise _unavailable("embedding", "precedent similarity is invalid", cause) from cause
            if sim < min_sim:
                continue
            ck = it["case_key"]
            if ck not in scored or sim > scored[ck]["similarity"]:
                scored[ck] = self._precedent_output(it, sim, "clause_embedding")
        results = sorted(scored.values(), key=lambda x: x["similarity"], reverse=True)[:limit]
        if not results:
            trace.step("precedents", result="empty", why="no_compatible_reference_above_threshold")
        missing_count = sum(it.get("embedding") is None for it in items)
        return results, missing_count < len(items), ["reference_embeddings_missing"] if missing_count else []

    def contract_litigation_summary(self, contract_id: int) -> dict:
        from .litigation import contract_litigation_summary
        return contract_litigation_summary(self.conn, contract_id)

    def _estimates(self) -> dict[int, dict]:
        from pipeline.stats import estimates
        # Re-read after 60 s: a serverless instance can outlive a re-export (on 2026-12-03 one served 153 families for minutes).
        if self._est is None or time.time() - self._est_at > 60:
            self._est, self._est_at = estimates.read(self.conn, self.version), time.time()
            self._lookups = {}  # per-type family lookups below depend only on the data, so they refresh with it
        return self._est

    def _cached(self, key, fn):
        """Memoise a pure lookup until the next estimate refresh (a 250-clause contract made ~700 identical queries)."""
        self._estimates()
        if key not in self._lookups:
            self._lookups[key] = fn()
        return self._lookups[key]

    def flags(self):
        return list(self._estimates().values()) or super().flags()

    def _alternatives_for(self, clause_type: str, exclude_id: int, limit: int = 3) -> list[dict]:
        return self._cached(("alt", clause_type, exclude_id, limit), lambda: self._alternatives_query(clause_type, exclude_id, limit))

    def _alternatives_query(self, clause_type: str, exclude_id: int, limit: int) -> list[dict]:
        rows = self.conn.execute(
            """SELECT p.pattern_id, p.label, count(m.clause_instance_id) AS n
               FROM clause_pattern p
               LEFT JOIN clause_pattern_member m ON m.pattern_id = p.pattern_id AND m.pattern_version = p.version
               WHERE p.version = %s AND p.clause_type = %s AND p.pattern_id <> %s
               GROUP BY p.pattern_id, p.label
               ORDER BY n DESC, p.pattern_id LIMIT %s""",
            (self.version, clause_type, exclude_id, limit),
        ).fetchall()
        ests = self._estimates()
        out = []
        for pid, lbl, cnt in rows:
            f = ests.get(pid)
            if not f:
                continue
            out.append({
                "pattern_id": pid,
                "label": lbl,
                "member_count": cnt,
                "rate_per_contract_year": f["rate_per_contract_year"],
                "rate_interval_90": f["rate_interval_90"],
                "severity_median": f["severity_median"],
            })
        return out

    @staticmethod
    def _strip_heading(text: str) -> str:
        """Strip leading numbered section headings (e.g. '3. Limitation of Liability.') so titles don't mask body carve-outs."""
        import re
        match = re.match(r"^\s*(?:#+\s*)?(?:(?:section|article)\s+[\dIVXivx]+|\d+(?:\.\d+)*[.)]?)\s+([^.\n:]{2,80})[.:]\s*", text, flags=re.I)
        if not match:
            return text
        # Only recognized noun headings are stripped. Unknown/operative prose is preserved.
        heading = match.group(1).strip().casefold()
        headings = {"limitation of liability", "limitations of liability", "liability", "indemnification",
                    "confidentiality", "termination", "termination for convenience", "term and renewal",
                    "non-compete", "restriction", "exclusivity", "liquidated damages", "change of control",
                    "force majeure", "governing law", "notices", "payment", "fees", "warranties", "dispute resolution"}
        return (text[match.end():] or text) if heading in headings else text

    def _classify_encoder(self, text: str) -> dict | None:
        enc = self._get_encoder()
        if not enc:
            return None
        with trace.timed("type_model") as d:
            try:
                res = enc.classify(self._strip_heading(text))  # all CUAD labels, including out-of-scope types
            except Exception as e:
                raise _unavailable("type_model", f"Legal-BERT failed: {e}", e) from e
            out = {"label": res["label"], "score": round(res["score"], 3), "backend": res["backend"]}
            d.update(out)
        return out

    @staticmethod
    def _boilerplate_guard_reason(text: str, clause_type: str) -> str | None:
        low = text.lower()
        cap_terms = ("fees paid", "aggregate liability", "maximum liability", "shall not exceed")
        fm_terms = ("force majeure", "beyond its reasonable control", "beyond the reasonable control", "beyond a party's reasonable control", "acts of god", "excusable delay")
        if clause_type in ("Cap On Liability", "Uncapped Liability") and any(t in low for t in fm_terms) and not any(k in low for k in cap_terms):
            return "force_majeure_guard"
        waiver_terms = ("insist on strict", "omission or delay", "exercising any right")
        if clause_type == "Cap On Liability" and any(t in low for t in waiver_terms) and not any(k in low for k in (*cap_terms, "liable for", "liability")):
            return "waiver_boilerplate_guard"
        return None

    def _match_vec(self, text: str, vec, corroborate: bool = True, family: dict | None = None,
                   enc_out: list | None = None) -> dict | None:
        """`family` is an analyze prefilter result: a same-type family match at FLOOR_SIM is reused instead of
        re-querying. `enc_out`, when given, receives the encoder classification (possibly None) so the caller can
        hand the type to precedent search instead of running Legal-BERT a second time."""
        from pipeline.link import patterns
        from pipeline.models.explain import TemplateExplainer
        typical = float(os.getenv("MATCH_MIN_SIM", patterns.MIN_SIM))
        enc_cls = self._classify_encoder(text)
        if enc_out is not None:
            enc_out.append(enc_cls)
        if enc_cls and enc_cls["score"] < _MIN_ENC_SCORE:
            trace.step("gate_encoder_confidence", result="abstain", why="low_encoder_confidence", score=enc_cls["score"])
            return None
        with trace.timed("family_match") as d:
            # The prefilter already ran `vec` against every family at FLOOR_SIM, so a same-type hit is reusable:
            # it is the global nearest, itself in the encoder's type, hence also the nearest of that type.
            reused = bool(enc_cls) and family is not None and family.get("clause_type") == enc_cls["label"]
            if reused:
                m = family
            elif enc_cls:
                # The encoder decides the type (decision 39: 0.78 of in-scope held-out clauses right, against 0.49 for the nearest
                # family); the family only supplies the exemplar and statistics. A type with no families abstains.
                m = patterns.match(self.conn, vec, self.version, min_sim=patterns.FLOOR_SIM, clause_type=enc_cls["label"])
            else:  # no encoder weights: nearest family of any type, above the cut
                m = patterns.match(self.conn, vec, self.version, min_sim=typical)
            if m:
                mg = m.get("margin")
                # margin_scope records which runner-up the reported margin was measured against: a reused
                # prefilter hit reports the nearest family of ANY type (never closer than the same-type one, so
                # the figure understates distinctness), a restricted query reports the same-type runner-up.
                d.update(result="pass", pattern_id=m["pattern_id"], similarity=round(m["similarity"], 3),
                         margin=None if mg is None else float(mg), margin_scope="any_type" if reused else "same_type")
            else:
                d.update(result="abstain", why="no_family_of_type_at_floor" if enc_cls else "no_family_above_cut")
        f = m and self._estimates().get(m["pattern_id"])
        if not f:
            if m:
                trace.step("gate_estimate", result="abstain", why="no_estimate")
            return None
        guard_why = self._boilerplate_guard_reason(text, m["clause_type"])
        if guard_why:
            trace.step("gate_force_majeure", result="abstain", why=guard_why)
            return None
        trace.step("gate_force_majeure", result="pass")
        unusual = m["similarity"] < typical
        trace.step("gate_typical", result="pass", unusual_wording=bool(unusual))
        out = {
            **f,
            "pattern_label": m["label"],
            "similarity": round(m["similarity"], 3),
            "margin": m.get("margin"),
            "exemplar": m["exemplar"],
            "explanation": TemplateExplainer().explain(text, m["exemplar"] or "")["text"],
            "alternatives": self._alternatives_for(m["clause_type"], m["pattern_id"], limit=2),
            "unusual_wording": unusual,  # right type, but no family is close: statistics may not apply
            "matching_method": "embedding",

        }
        if enc_cls:
            out["encoder_classification"] = enc_cls
            out["verification"] = self._crosscheck(text, enc_cls["label"]) if corroborate else None
            if corroborate and _trace_weak(out):  # analyze() cross-checks later and applies the same rule
                return None
        else:
            out["verification"] = {
                "status": "single_model",
                "summary": "Matched by Qwen3-Embedding-0.6B (local CUAD encoder unavailable for cross-check).",
            }
        if corroborate:
            out.update(self.search_precedents(text, vec=vec, clause_type=enc_cls["label"] if enc_cls else m["clause_type"]))
        return out


    def _match_typed(self, text: str, corroborate: bool = True) -> dict | None:
        """No embedding service: Legal-BERT decides the type (Jev corroborates); the family shown is the largest of
        that type. No similarity is reported, because no wording was compared. Without Legal-BERT, last resort: keywords."""
        enc_cls = self._classify_encoder(text)
        if not enc_cls:
            trace.set_run(path="keyword")
            m = self._match_keyword(text)
            trace.step("keyword_match", **({"result": "pass", "clause_type": m.get("clause_type")} if m else {"result": "abstain", "why": "no_keyword"}))
            return m
        if enc_cls["score"] < _MIN_ENC_SCORE:
            trace.step("gate_encoder_confidence", result="abstain", why="low_encoder_confidence", score=enc_cls["score"])
            return None
        trace.set_run(path="type_only")
        m = self._match_keyword(text, ctype=enc_cls["label"])
        if not m:
            trace.step("family_pick", result="abstain", why="no_family_of_type")
            return None
        guard_why = self._boilerplate_guard_reason(text, enc_cls["label"])
        if guard_why:
            trace.step("gate_force_majeure", result="abstain", why=guard_why)
            return None
        trace.step("family_pick", result="pass", pattern_id=m.get("pattern_id"))
        verification = self._crosscheck(text, enc_cls["label"]) if corroborate else None
        out = {**m, "matching_method": "type_only", "unusual_wording": False, "encoder_classification": enc_cls, "verification": verification,
               "explanation": f"Legal-BERT typed this {enc_cls['label']}. Wording was not compared (embedding service off, out of credit or over the monthly spend cap), so the "
                              "family shown is the largest of that type and its synthetic figures do not measure this draft."}
        return None if corroborate and _trace_weak(out) else out  # analyze() cross-checks later and applies the same rule

    def _match_keyword(self, text: str, ctype: str | None = None) -> dict | None:
        t = text.lower()
        matched_ctype = ctype or next((ct for ct, words in _KEYWORDS.items() if any(w in t for w in words)), None)
        if not matched_ctype:
            return None
        row = self._cached(("largest", matched_ctype), lambda: self.conn.execute(
            """SELECT p.pattern_id, p.label, p.clause_type,
                      (SELECT c.text FROM clause_pattern_member cm
                       JOIN clause_instance c ON c.id = cm.clause_instance_id
                       WHERE cm.pattern_id = p.pattern_id AND cm.pattern_version = p.version
                       ORDER BY cm.similarity DESC LIMIT 1) AS exemplar
               FROM clause_pattern p
               LEFT JOIN clause_pattern_member m ON m.pattern_id = p.pattern_id AND m.pattern_version = p.version
               WHERE p.version = %s AND p.clause_type = %s
               GROUP BY p.pattern_id, p.label, p.clause_type, p.version
               ORDER BY count(m.clause_instance_id) DESC, p.pattern_id LIMIT 1""",
            (self.version, matched_ctype),
        ).fetchone())
        if not row:
            return None
        pid, label, ctype, exemplar = row
        f = self._estimates().get(pid)
        if not f:
            return None
        return {
            **f,
            "pattern_label": label,
            "matching_method": "keyword",
            "unusual_wording": True,
            "verification": {"status": "single_model", "summary": "Keyword-only type match; vector and encoder models were unavailable. This is a representative family, not a measured wording match."},
            "exemplar": exemplar,
            "explanation": "Keywords suggest this clause type. The displayed family is the largest of that type; its synthetic figures do not measure this draft.",
            "alternatives": self._alternatives_for(ctype, pid, limit=2),
        }

    def match(self, text):
        if not self._estimates():
            return super().match(text)
        emb = self._paid_embedder()
        if not emb:
            trace.set_run(fallback_reason=self._no_embedder_reason())
            return self._match_typed(text)
        from pipeline.link import patterns
        try:
            vec = self._embed(emb, [patterns.normalise(text)])[0]
        except EmbeddingCreditOut:
            trace.set_run(fallback_reason="credit_out_402")
            return self._match_typed(text)
        trace.set_run(path="embedding")
        return self._match_vec(text, vec)

    def _no_embedder_reason(self) -> str:
        """Why `_paid_embedder` returned None: the corpus-model guard refused it, the spend cap removed it, or none is configured."""
        emb = self._get_embedder()
        return self._embedder_reason or ("spend_cap" if self._is_paid_remote(emb) else "no_embedder")

    def trace_context(self) -> dict:
        """Models and thresholds for the trace header, from state already loaded (no model load, no query, no URLs or keys)."""
        from pipeline.link import patterns
        dep = os.getenv("VERCEL_DEPLOYMENT_ID") or os.getenv("VERCEL_URL") or "local"
        enc, emb = self._encoder, self._embedder
        name = getattr(enc, "name", None) if enc else None
        est = self._est if isinstance(self._est, dict) else {}
        run = next((f.get("model_run") for f in est.values() if isinstance(f, dict) and f.get("model_run")), None)
        try:
            typical = float(os.getenv("MATCH_MIN_SIM", patterns.MIN_SIM))
        except ValueError:
            typical = None
        return {"models": {"type": f"encoder:{name}" if isinstance(name, str) else None,
                           "embed": ((getattr(emb, "model", None) or os.getenv("LOCAL_EMBED_MODEL", "qwen3-0.6b"))
                                     if self._is_paid_remote(emb)
                                     else os.getenv("LOCAL_EMBED_MODEL", "qwen3-0.6b") if emb else None),
                           "crosscheck": os.getenv("JEV_MODEL", "jev-1.14.0"), "pattern_version": self.version,
                           "estimates_run": run, "deployment": dep},
                "thresholds": {"floor_sim": patterns.FLOOR_SIM, "typical_sim": typical, "min_words": _MIN_WORDS,
                               "max_crosschecks": _MAX_CROSSCHECKS, "crosscheck_wait_s": _JEV_WAIT_S}}

    def analyze(self, text: str) -> dict:
        clauses, meaningful = _segment_analysis(text)
        if not self._estimates():
            return self._analyze_memory(clauses, meaningful)
        if not clauses:
            return {"total_clauses": 0, "flagged_count": 0, "abstained_count": 0, "clauses": []}
        pool = ThreadPoolExecutor(max_workers=6)
        try:
            with spend.stage_scope("analysis"):
                return self._analyze(text, clauses, meaningful, pool)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

    def _analyze(self, text: str, clauses: list[dict], meaningful: list[bool], pool) -> dict:
        from concurrent.futures import TimeoutError as FutureTimeout
        from pipeline.link import patterns
        terms_stage, terms = (None, None) if self.spend_cap_reached() else spend.submit(pool, "key_terms", self._key_terms, text)
        emb = self._paid_embedder()
        embedding_reason = None if emb else self._no_embedder_reason()
        if embedding_reason:
            trace.set_run(fallback_reason=embedding_reason)
        # Short headings can resemble a flaggable clause type to Legal-BERT. Skip them.
        idx = [i for i, ok in enumerate(meaningful) if ok]
        for i, (c, ok) in enumerate(zip(clauses, meaningful)):
            trace.meta(i, c["text"], c["start"], c["end"])
            with trace.clause(i):
                trace.step("segment", **({"result": "pass"} if ok else {"result": "abstain", "why": "too_short"}))
        if emb:
            try:
                vecs = self._embed(emb, [patterns.normalise(clauses[i]["text"]) for i in idx]) if idx else []
                trace.set_run(path="embedding")
            except EmbeddingCreditOut:
                embedding_reason = "credit_out_402"
                trace.set_run(fallback_reason=embedding_reason)
                emb = None
        enc_cls_by_idx = {}
        if not emb:
            vec_by_idx = {}
            matches = []
            for i, (c, ok) in enumerate(zip(clauses, meaningful)):
                with trace.clause(i):
                    matches.append(self._match_typed(c["text"], corroborate=False) if ok else None)
        else:
            vec_by_idx = dict(zip(idx, vecs))
            matches = [None] * len(clauses)
            for i, v in zip(idx, vecs):
                with trace.clause(i):
                    # Below the floor for every family means below it within any type: abstain without running Legal-BERT.
                    pref = patterns.match(self.conn, v, self.version, min_sim=patterns.FLOOR_SIM)
                    if pref is None:
                        trace.step("prefilter_floor", result="abstain", why="below_floor_any_type")
                        continue
                    trace.step("prefilter_floor", result="pass")
                    enc_out = []
                    matches[i] = self._match_vec(clauses[i]["text"], v, corroborate=False, family=pref, enc_out=enc_out)
                    enc_cls_by_idx[i] = enc_out[0] if enc_out else None
        typed = [(c, m) for c, m in zip(clauses, matches) if m and m.get("encoder_classification")]
        for c, m in typed[_MAX_CROSSCHECKS:]:  # spend guardrail on paid specialist calls per contract
            m["verification"] = {"status": "single_model", "reason": "over_limit", "summary": f"Cross-check skipped: only the first {_MAX_CROSSCHECKS} flagged clauses are cross-checked."}
            with trace.clause(c["position"]):
                _trace_crosscheck(m["verification"], None)
        typed = typed[:_MAX_CROSSCHECKS]

        def check(cm):
            with trace.clause(cm[0]["position"]):  # set here: the worker thread has its own copy of the context
                return self._crosscheck(cm[0]["text"], cm[1]["encoder_classification"]["label"])
        checks = [spend.submit(pool, "crosscheck", check, item)[1] for item in typed]
        for (_, m), future in zip(typed, checks):
            m["verification"] = future.result()
        unconfirmed = {}
        for i, m in enumerate(matches):
            if m and m.get("encoder_classification"):
                with trace.clause(i):
                    if _trace_weak(m):
                        unconfirmed[i] = m["matching_method"]
            elif _weak_and_rejected(m):
                unconfirmed[i] = m["matching_method"]
        matches = [None if i in unconfirmed else m for i, m in enumerate(matches)]
        # Computed after the nulling: a Jev-rejected clause keeps no type and receives no precedents.
        # An unmatched clause reuses the encoder type from matching, so Legal-BERT does not run twice.
        reference_types = [((m.get("encoder_classification") or {}).get("label") or m.get("clause_type")) if m
                           else None if i in unconfirmed else (enc_cls_by_idx.get(i) or {}).get("label")
                           for i, m in enumerate(matches)]
        try:
            key_terms = terms.result(timeout=_KEY_TERMS_WAIT_S) if terms else {"ok": False, "backend": "scaledown-extract", "parties": [], "dates": [], "amounts": []}
            kt_reason = None if terms else "spend_cap"
        except (FutureTimeout, CancelledError) as exc:
            key_terms = {"ok": False, "backend": "scaledown-extract", "parties": [], "dates": [], "amounts": []}
            kt_reason = "cancelled" if isinstance(exc, CancelledError) else "timeout"
        finally:
            if terms_stage is not None:
                terms_stage.stop()
        trace.run_step("key_terms", ok=bool(key_terms.get("ok")), parties=len(key_terms.get("parties") or []), dates=len(key_terms.get("dates") or []),
                       amounts=len(key_terms.get("amounts") or []), reason=kt_reason)
        out = []
        flagged = 0
        for i, (c, m) in enumerate(zip(clauses, matches)):
            trace.outcome(i, m)
            if m:
                flagged += 1
                flag = _format_flag(m)
            elif i in unconfirmed:
                why = "wording was not compared" if unconfirmed[i] == "type_only" else "the wording gave no strong match"
                flag = {"matched": False, "message": f"Not flagged: Jev rejected Legal-BERT's clause type, and {why}."}
            else:
                flag = {"matched": False, "message": "No known clause pattern matched this text closely enough."}
            with trace.clause(i):
                if not meaningful[i]:
                    search = _reference_result([], "not_checked", ["too_short"])
                elif i in unconfirmed:
                    search = _reference_result([], "unavailable", ["crosscheck_rejected"])
                elif embedding_reason:
                    search = _reference_result([], "unavailable", [embedding_reason])
                else:
                    search = self.search_precedents(c["text"], vec=vec_by_idx[i], clause_type=reference_types[i])
            flag.update(search)
            out.append({
                "position": c["position"],
                "heading": c["heading"],
                "text": c["text"],
                "matched": bool(m),
                **search,
                "flag": flag,
            })
        return {
            "total_clauses": len(out),
            "flagged_count": flagged,
            "abstained_count": len(out) - flagged,
            "clauses": out,
            "key_terms": key_terms,
        }

    @staticmethod
    def _key_terms(text: str) -> dict:
        """Parties, dates and amounts from ScaleDown extract; only terms found verbatim in the contract are kept."""
        try:
            from pipeline.models.extract_local import ScaleDownExtractor
            r = ScaleDownExtractor().extract(text[:60000])  # shortcut: first 60k characters only; chunk if contracts run longer
        except Exception as e:
            logging.getLogger(__name__).warning("ScaleDown extract failed: %s (run %s)", type(e).__name__, getattr(spend._RUN.get(), "id", None))
            return {"ok": False, "backend": "scaledown-extract", "parties": [], "dates": [], "amounts": []}
        return {"ok": bool(r.get("valid_json")), "backend": r["backend"],
                "parties": [p for p, ok in zip(r["parties"], r["parties_verbatim"]) if ok],
                "dates": [d for d in r["dates"] if d.get("verbatim")],
                "amounts": [a for a in r["amounts"] if a.get("in_source")]}

    def log_trace(self, record) -> None:
        trace.write(self.conn, record)

    def spend_cap_reached(self) -> bool:
        """Skip paid calls when known UTC-month spend reaches the threshold or its ledger is unavailable."""
        return spend.cap_reached(getattr(self, "spend_ledger", None))

    def _paid_embedder(self):
        emb = self._get_embedder()
        return None if self._is_paid_remote(emb) and self.spend_cap_reached() else emb

    def specialists(self, text: str) -> dict:
        """Run all available live specialist models (Jev, ScaleDown Classify & Extract, Laya, Legal-BERT, GLiNER2) on `text`."""
        from pipeline.link.patterns import DEMO_TYPES
        from pipeline.models.systemone import SystemOneClassifier, get_client
        from pipeline.models.extract_local import ScaleDownExtractor

        labels = [*DEMO_TYPES, "Other / Unrelated"]
        capped = self.spend_cap_reached()

        def paid(fn):
            def go():
                if capped:
                    raise RuntimeError("skipped: monthly spend cap reached")
                return fn()
            return go

        def run_cls(fn):
            t0 = time.time()
            try:
                r = fn()
                return {**r, "ok": True, "seconds": round(time.time() - t0, 2)}
            except Exception as e:
                return {"ok": False, "error": type(e).__name__, "seconds": round(time.time() - t0, 2)}

        def run_ext(name, fn):
            t0 = time.time()
            try:
                r = fn()
                return {**r, "ok": True, "seconds": round(time.time() - t0, 2)}
            except Exception as e:
                return {"backend": name, "ok": False, "error": type(e).__name__, "seconds": round(time.time() - t0, 2)}

        def cls_jev():
            return SystemOneClassifier(get_client("jev")).classify(text, labels)

        def cls_sd():
            return SystemOneClassifier(get_client("scaledown-classify")).classify(text, labels)

        def cls_laya():
            laya = self._get_laya()
            if not laya:
                raise RuntimeError("Laya weights not available")
            return SystemOneClassifier(laya).classify(text, labels)

        def cls_enc():
            enc = self._get_encoder()
            if not enc:
                raise RuntimeError("legal-bert-base-cuad weights not found")
            return enc.classify(self._strip_heading(text))

        def cls_rob():
            rob = self._get_roberta_encoder()
            if not rob:
                raise RuntimeError("roberta-large-cuad weights not found")
            return rob.classify(self._strip_heading(text))

        def ext_sd():
            return ScaleDownExtractor().extract(text)

        def ext_gliner():
            g = self._get_gliner()
            if not g:
                raise RuntimeError("GLiNER2 weights not available")
            return g.extract(text)

        from concurrent.futures import wait

        pool = ThreadPoolExecutor(max_workers=4)
        try:
            with spend.stage_scope("specialists"):
                _, f_jev = spend.submit(pool, "jev", run_cls, paid(cls_jev))
                _, f_sd_c = spend.submit(pool, "scaledown-classify", run_cls, paid(cls_sd))
                _, f_sd_e = spend.submit(pool, "scaledown-extract", run_ext, "scaledown-extract", paid(ext_sd))
                # Local PyTorch models run sequentially on the main thread to avoid CUDA contention.
                enc_res = run_cls(cls_enc)
                rob_res = run_cls(cls_rob)
                laya_res = run_cls(cls_laya)
                gliner_res = run_ext("gliner2", ext_gliner)
                done, _ = wait([f_jev, f_sd_c, f_sd_e], timeout=_SPECIALISTS_WAIT_S)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

        def _take(fut, default):
            if fut.cancelled():
                return {**default, "ok": False, "error": "Cancelled", "seconds": 0.0}
            if fut in done:
                try:
                    return fut.result()
                except spend.AdmissionClosed:
                    return {**default, "ok": False, "error": "Cancelled", "seconds": 0.0}
            return {**default, "ok": False, "error": f"Timed out (>{_SPECIALISTS_WAIT_S:g}s)", "seconds": float(_SPECIALISTS_WAIT_S)}

        classifications = [
            {"model": "jev:jev-1.14.0", **_take(f_jev, {})},
            {"model": "scaledown-classify:scaledown/classify-1", **_take(f_sd_c, {})},
            {"model": "encoder:legal-bert-base-cuad", **enc_res},
            {"model": "encoder:roberta-large-cuad", **rob_res},
            {"model": "laya:laya-typed-decisions", **laya_res},
        ]
        extractions = [_take(f_sd_e, {"backend": "scaledown-extract"}), gliner_res]

        ok_cls = [c for c in classifications if c.get("ok") and c.get("label")]
        votes: dict[str, int] = {}
        for c in ok_cls:
            votes[c["label"]] = votes.get(c["label"], 0) + 1
        top_label, top_count = max(votes.items(), key=lambda kv: kv[1]) if votes else (None, 0)

        amt_total, amt_ok = 0, 0
        date_total, date_ok = 0, 0
        for ex in extractions:
            if not ex.get("ok"):
                continue
            for a in ex.get("amounts") or []:
                amt_total += 1
                if a.get("in_source"):
                    amt_ok += 1
            for d in ex.get("dates") or []:
                date_total += 1
                if d.get("verbatim"):
                    date_ok += 1

        return {
            "classifications": classifications,
            "extractions": extractions,
            "consensus": {
                "top_label": top_label,
                "agreement_count": top_count,
                "active_models": len(ok_cls),
                "total_models": len(classifications),
                "amounts_verified": amt_ok,
                "amounts_total": amt_total,
                "dates_verified": date_ok,
                "dates_total": date_total,
            },
        }

    def patterns(self, clause_type: str | None = None) -> list[dict]:
        ests = self._estimates()
        if not ests:
            return super().patterns(clause_type)
        sql = """SELECT p.pattern_id, p.label, p.clause_type, count(m.clause_instance_id) AS member_count,
                        (SELECT c.text FROM clause_pattern_member cm
                         JOIN clause_instance c ON c.id = cm.clause_instance_id
                         WHERE cm.pattern_id = p.pattern_id AND cm.pattern_version = p.version
                         ORDER BY cm.similarity DESC LIMIT 1) AS exemplar
                 FROM clause_pattern p
                 LEFT JOIN clause_pattern_member m ON m.pattern_id = p.pattern_id AND m.pattern_version = p.version
                 WHERE p.version = %s"""
        params: list = [self.version]
        if clause_type:
            sql += " AND p.clause_type = %s"
            params.append(clause_type)
        sql += " GROUP BY p.pattern_id, p.label, p.clause_type, p.version ORDER BY member_count DESC, p.pattern_id"
        rows = self.conn.execute(sql, params).fetchall()
        items = []
        for pid, label, ctype, cnt, exemplar in rows:
            f = ests.get(pid)
            if not f:
                continue
            items.append({
                "pattern_id": pid,
                "label": label,
                "clause_type": ctype,
                "member_count": cnt,
                "exemplar": exemplar,
                "model_run": f["model_run"],
                "rate": {
                    "per_contract_year": f["rate_per_contract_year"],
                    "interval_90": f["rate_interval_90"],
                    "interval_95": f["rate_interval_95"],
                },
                "severity": {
                    "median": f["severity_median"],
                    "interval_90": f["severity_interval_90"],
                },
                "sources": f["sources"],
                "caveats": f["caveats"],
            })
        return items

    def pattern_detail(self, pattern_id: int | str) -> dict | None:
        try:
            pid = int(pattern_id)
        except ValueError:
            return None
        pats = self.patterns()
        p = next((x for x in pats if x["pattern_id"] == pid), None)
        if not p:
            return None
        members_rows = self.conn.execute(
            """SELECT c.id, ct.title, ct.external_id, ct.governing_law, c.heading, c.text, m.similarity
               FROM clause_pattern_member m
               JOIN clause_instance c ON c.id = m.clause_instance_id
               JOIN contract ct ON ct.id = c.contract_id
               WHERE m.pattern_id = %s AND m.pattern_version = %s
               ORDER BY m.similarity DESC LIMIT 25""",
            (pid, self.version),
        ).fetchall()
        members = [
            {
                "clause_id": r[0],
                "contract_title": r[1] or r[2],
                "external_id": r[2],
                "governing_law": r[3],
                "heading": r[4],
                "text": r[5],
                "similarity": round(float(r[6]), 3),
            }
            for r in members_rows
        ]
        alts = [x for x in pats if x["clause_type"] == p["clause_type"] and x["pattern_id"] != pid][:5]
        return {"pattern": p, "members": members, "alternatives": alts}

    def _corpus_stats(self) -> dict[str, object]:
        try:
            rows = self.conn.execute("SELECT key, value FROM corpus_stats").fetchall()
            return {k: v for k, v in rows}
        except Exception:
            return {}

    def graph(self) -> dict:
        g = super().graph()
        fams = {n["id"] for n in g["nodes"] if n["kind"] == "family"}
        if not self._estimates():
            from .litigation import enrich_graph
            return enrich_graph(self.conn, g)
        # One edge per (family, contract): how many of the contract's clauses sit in the family.
        seen = set()
        for pid, cid, title, ext, law, src, corpus, n, sim in self.conn.execute(
                """SELECT m.pattern_id, ct.id, ct.title, ct.external_id, ct.governing_law, s.kind, ct.is_corpus,
                          count(*), max(m.similarity)
                   FROM clause_pattern_member m JOIN clause_instance c ON c.id = m.clause_instance_id
                   JOIN contract ct ON ct.id = c.contract_id JOIN source s ON s.id = ct.source_id
                   WHERE m.pattern_version = %s GROUP BY m.pattern_id, ct.id, s.kind ORDER BY ct.id, m.pattern_id""",
                (self.version,)).fetchall():
            if f"f:{pid}" not in fams:
                continue
            if cid not in seen:
                seen.add(cid)
                g["nodes"].append({"id": f"c:{cid}", "kind": "contract", "label": title or ext, "governing_law": law,
                                   "source": src, "is_corpus": corpus})
            g["edges"].append({"source": f"f:{pid}", "target": f"c:{cid}", "kind": "member", "clauses": n,
                               "similarity": round(float(sim), 3)})
        # Wording-similarity proposals remain distinct from independently checked actual-contract litigation.
        seen, pairs = set(), set()
        for did, docket, forum, pid, status, role, conf, ev, judge in self.conn.execute(
                """SELECT d.id, d.docket, d.forum, m.pattern_id, a.status, a.role, a.confidence, a.evidence_text, a.judge_type
                   FROM attribution a JOIN dispute d ON d.id = a.dispute_id
                   JOIN clause_pattern_member m ON m.clause_instance_id = a.clause_instance_id AND m.pattern_version = %s
                   WHERE a.status <> 'rejected' AND a.role <> 'none'
                   ORDER BY (a.status IN ('approved','edited')) DESC, a.confidence DESC NULLS LAST, a.id""",
                (self.version,)).fetchall():
            # One edge per (dispute, family): the reviewed row if there is one, else the most confident.
            if f"f:{pid}" not in fams or (did, pid) in pairs:
                continue
            pairs.add((did, pid))
            if did not in seen:
                seen.add(did)
                g["nodes"].append({"id": f"d:{did}", "kind": "dispute", "label": docket, "forum": forum})
            g["edges"].append({"source": f"d:{did}", "target": f"f:{pid}", "kind": "attribution", "status": status,
                               "role": role, "confidence": conf, "judge": judge, "evidence": (ev or "")[:300]})
        # The hosted database holds only a subset of disputes; corpus_stats carries the full-corpus count.
        g["meta"]["disputes_total"] = ((self._corpus_stats().get("counts") or {}).get("disputes")
                                        or self.conn.execute("SELECT count(*) FROM dispute").fetchone()[0])
        from .litigation import enrich_graph
        return enrich_graph(self.conn, g)

    def overview(self) -> dict:
        from pipeline.link import patterns
        stats = self._corpus_stats()
        sc = stats.get("counts") or {}
        c_cnt = sc.get("contracts") or self.conn.execute("SELECT count(*) FROM contract").fetchone()[0]
        cl_cnt = sc.get("clauses") or self.conn.execute("SELECT count(*) FROM clause_instance").fetchone()[0]
        p_cnt = self.conn.execute("SELECT count(*) FROM clause_pattern WHERE version = %s", (self.version,)).fetchone()[0]
        d_cnt = sc.get("disputes") or self.conn.execute("SELECT count(*) FROM dispute").fetchone()[0]
        a_rows = self.conn.execute("SELECT status, count(*) FROM attribution GROUP BY status").fetchall()
        by_status = {r[0]: r[1] for r in a_rows}
        sev_cnt = self.conn.execute("SELECT count(DISTINCT dispute_id) FROM dispute_severity").fetchone()[0]
        ct_rows = self.conn.execute(
            """SELECT p.clause_type, count(DISTINCT p.pattern_id), count(m.clause_instance_id)
               FROM clause_pattern p
               LEFT JOIN clause_pattern_member m ON m.pattern_id = p.pattern_id AND m.pattern_version = p.version
               WHERE p.version = %s
               GROUP BY p.clause_type ORDER BY count(m.clause_instance_id) DESC""",
            (self.version,),
        ).fetchall()
        if stats.get("dispute_forums"):
            forums = stats["dispute_forums"]
        else:
            forum_rows = self.conn.execute(
                """SELECT CASE WHEN forum LIKE 'D:%' THEN 'FJC Federal District Courts' ELSE forum END AS grp, count(*)
                   FROM dispute GROUP BY grp ORDER BY count(*) DESC LIMIT 10"""
            ).fetchall()
            forums = [{"forum": r[0], "count": r[1]} for r in forum_rows]
        return {
            "repo": self.name,
            "embed_model": os.getenv("LOCAL_EMBED_MODEL", "Qwen/Qwen3-Embedding-0.6B"),
            "pattern_version": self.version,
            "min_similarity": float(os.getenv("MATCH_MIN_SIM", patterns.MIN_SIM)),
            "counts": {
                "contracts": c_cnt,
                "clauses": cl_cnt,
                "patterns": p_cnt,
                "disputes": d_cnt,
                "attributions_total": sum(by_status.values()),
                "attributions_by_status": by_status,
                "severity_scored": sev_cnt,
            },
            "clause_types": [{"clause_type": r[0], "pattern_count": r[1], "clause_count": r[2]} for r in ct_rows],
            "dispute_forums": forums,
            "models": _model_inventory(),
        }

    _SEL = """SELECT a.id, d.docket, a.role, a.status, a.confidence, c.text, a.evidence_text, a.evidence_start, a.evidence_end,
                     s.band, s.confidence, s.model, d.forum, d.decision_text,
                     COALESCE(ct.title, ct.external_id), c.clause_type, a.created_by, cp.pattern_id, cp.label
              FROM attribution a JOIN dispute d ON d.id = a.dispute_id
              LEFT JOIN clause_instance c ON c.id = a.clause_instance_id
              LEFT JOIN contract ct ON ct.id = c.contract_id
              LEFT JOIN clause_pattern_member m ON m.clause_instance_id = c.id AND m.pattern_version = %s
              LEFT JOIN clause_pattern cp ON cp.pattern_id = m.pattern_id AND cp.version = m.pattern_version
              LEFT JOIN LATERAL (SELECT band, confidence, model FROM dispute_severity WHERE dispute_id = a.dispute_id
                                 ORDER BY id DESC LIMIT 1) s ON true"""
    _KEYS = ("id", "dispute", "role", "status", "confidence", "clause_text", "evidence_text", "evidence_start", "evidence_end")

    def review(self, status="proposed"):
        from pipeline.link.severity import LABELS, MIN_CONF
        if status == "all":
            rows = self.conn.execute(self._SEL + " ORDER BY a.id", (self.version,)).fetchall()
        else:
            rows = self.conn.execute(self._SEL + " WHERE a.status = %s ORDER BY a.id", (self.version, status)).fetchall()
        return [{
            **dict(zip(self._KEYS, r)),
            "severity_band": None if r[9] is None else LABELS[r[9]],
            "severity_confidence": r[10],
            "severity_model": r[11],
            "severity_uncertain": r[10] is not None and r[10] < MIN_CONF,
            "forum": r[12],
            "decision_excerpt": _excerpt(r[13], r[6]),
            "contract_title": r[14],
            "clause_type": r[15],
            "created_by": r[16],
            "pattern_id": r[17],
            "pattern_label": r[18],
        } for r in rows]

    def review_summary(self) -> dict[str, int]:
        counts = {"proposed": 0, "approved": 0, "rejected": 0, "edited": 0}
        for st, cnt in self.conn.execute("SELECT status, count(*) FROM attribution GROUP BY status").fetchall():
            counts[st] = cnt
        return counts

    def update(self, id, status, edit=None):
        edit = edit or {}
        row = self.conn.execute(
            "UPDATE attribution SET status=%s, role=coalesce(%s, role), evidence_text=coalesce(%s, evidence_text),"
            " evidence_start=coalesce(%s, evidence_start), evidence_end=coalesce(%s, evidence_end) WHERE id=%s RETURNING id",
            (status, edit.get("role"), edit.get("evidence_text"), edit.get("evidence_start"), edit.get("evidence_end"), id)).fetchone()
        # no commit: get_repo's connection is autocommit, and tests own their transaction
        return next((r for r in self.review(status) if r["id"] == id), None) if row else None


def get_repo():
    try:
        import psycopg
        conn = psycopg.connect(config.DATABASE_URL, connect_timeout=5, autocommit=True, prepare_threshold=None)
        return PgRepo(conn, spend_ledger=spend.Ledger.postgres(config.DATABASE_URL))
    except Exception as e:  # no DB: run on SYNTHETIC seed; /health reports which repo is live
        logging.getLogger(__name__).warning("Postgres unavailable (%s); using in-memory SYNTHETIC repo", type(e).__name__)
        return MemoryRepo()
