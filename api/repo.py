"""Repository layer: in-memory (synthetic seed) fallback and a Postgres implementation."""
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import os
import time
from copy import deepcopy

from pipeline import config
from pipeline.extract.parse import split_clauses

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
    "efforts": ("best efforts", "reasonable efforts", "reasonable endeavours"),
    "indemnity": ("indemnif", "hold harmless"),
    "termination": ("terminat",),
}


def _format_flag(f: dict) -> dict:
    return {
        "matched": True,
        "pattern_id": f["pattern_id"],
        "clause_type": f["clause_type"],
        **{k: f[k] for k in ("pattern_label", "similarity", "margin", "exemplar", "explanation", "model_run", "alternatives", "encoder_classification", "verification") if k in f},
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


def _model_inventory() -> list[dict]:
    from pipeline.models.embed import _cached
    cuad_bert = config.DATA_DIR / "derived" / "models" / "legal-bert-base-cuad"
    cuad_rob = config.DATA_DIR / "derived" / "models" / "roberta-large-cuad"
    laya_dir = config.DATA_DIR / "hf_cache" / "hub" / "models--convaiinnovations--laya"
    return [
        {"id": "qwen3-embed", "name": os.getenv("LOCAL_EMBED_MODEL", "Qwen/Qwen3-Embedding-0.6B"), "role": "Clause embedding & pattern matching", "kind": "local", "status": "active" if _cached("Qwen/Qwen3-Embedding-0.6B") else "missing"},
        {"id": "legal-bert-cuad", "name": "legal-bert-base-cuad (fine-tuned)", "role": "CUAD clause-type classifier", "kind": "local", "status": "active" if cuad_bert.exists() else "missing"},
        {"id": "roberta-cuad", "name": "roberta-large-cuad (fine-tuned)", "role": "CUAD clause-type classifier", "kind": "local", "status": "active" if cuad_rob.exists() else "missing"},
        {"id": "jev", "name": f"jev:{os.getenv('JEV_MODEL', 'jev-1.14.0')} (TypeSafe)", "role": "Typed decisions, linking & severity", "kind": "keyed (TYPESAFE_API_KEY)", "status": "active" if config.key("TYPESAFE_API_KEY") else "missing key"},
        {"id": "scaledown-classify", "name": "scaledown/classify-1 (OpenRouter)", "role": "Hosted typed clause classification", "kind": "keyed (OPENROUTER_API_KEY)", "status": "active" if config.key("OPENROUTER_API_KEY") else "missing key"},
        {"id": "scaledown-extract", "name": "scaledown/extract (OpenRouter)", "role": "Hosted structured fact extraction", "kind": "keyed (OPENROUTER_API_KEY)", "status": "active" if config.key("OPENROUTER_API_KEY") else "missing key"},
        {"id": "laya", "name": "laya-typed-decisions", "role": "Local typed-decision fallback", "kind": "local", "status": "active" if laya_dir.exists() else "missing"},
        {"id": "gliner2", "name": "fastino/gliner2-base-v1", "role": "Local entity extraction (parties/dates)", "kind": "local", "status": "active" if _cached("fastino/gliner2-base-v1") else "missing"},
    ]


class MemoryRepo:
    name = "memory (SYNTHETIC seed)"

    def __init__(self):
        self._flags = _load_flags()
        self._review = deepcopy(_SAMPLE_REVIEW)

    def flags(self) -> list[dict]:
        return self._flags

    def match(self, text: str) -> dict | None:
        """No-DB fallback: keyword match to a SYNTHETIC flag of the type, or a synthetic fallback template."""
        t = text.lower()
        for ctype, words in _KEYWORDS.items():
            if any(w in t for w in words):
                found = next((f for f in self._flags if f["clause_type"] == ctype), None)
                if found:
                    return found
                base = deepcopy(self._flags[0] if self._flags else _SAMPLE_FLAG)
                base.update({
                    "pattern_id": f"{ctype.lower().replace(' ', '_')}_0",
                    "clause_type": ctype,
                    "pattern_label": f"{ctype}: wording family (synthetic fallback)",
                    "similarity": 0.75,
                    "model_run": "SYNTHETIC-fallback",
                    "verification": {
                        "status": "single_model",
                        "summary": "Keyword fallback match (Postgres offline).",
                    },
                })
                return base
        return None

    def analyze(self, text: str) -> dict:
        clauses = split_clauses(text)
        out = []
        flagged = 0
        for c in clauses:
            m = self.match(c["text"])
            if m:
                flagged += 1
                flag = _format_flag(m)
            else:
                flag = {"matched": False, "message": "No known clause pattern matched this text closely enough."}
            out.append({
                "position": c["position"],
                "heading": c["heading"],
                "text": c["text"],
                "matched": bool(m),
                "flag": flag,
            })
        return {
            "total_clauses": len(out),
            "flagged_count": flagged,
            "abstained_count": len(out) - flagged,
            "clauses": out,
        }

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

    def graph(self, clause_type: str | None = None, limit: int = 60) -> dict:
        """Build a node-and-edge view of clause types -> wording families -> disputes (in-memory fallback)."""
        pats = self.patterns(clause_type=clause_type)[:limit]
        nodes: dict[str, dict] = {}
        edges: list[dict] = []

        for p in pats:
            ct = p["clause_type"]
            ct_id = f"ct:{ct}"
            if ct_id not in nodes:
                nodes[ct_id] = {
                    "id": ct_id,
                    "kind": "clause_type",
                    "label": ct,
                    "meta": {"pattern_count": 0, "clause_count": 0},
                }
            nodes[ct_id]["meta"]["pattern_count"] += 1
            nodes[ct_id]["meta"]["clause_count"] += p["member_count"]

            pid = f"pat:{p['pattern_id']}"
            nodes[pid] = {
                "id": pid,
                "kind": "pattern",
                "label": p["label"],
                "meta": {
                    "pattern_id": p["pattern_id"],
                    "clause_type": ct,
                    "member_count": p["member_count"],
                    "rate": p["rate"]["per_contract_year"],
                    "severity_median": p["severity"]["median"],
                    "exemplar": p.get("exemplar"),
                },
            }
            edges.append({"source": ct_id, "target": pid, "kind": "HAS_PATTERN"})

        for r in self._review:
            if clause_type and r.get("clause_type") != clause_type:
                continue
            did = f"disp:{r['id']}"
            nodes[did] = {
                "id": did,
                "kind": "dispute",
                "label": r["dispute"],
                "meta": {
                    "forum": r.get("forum"),
                    "role": r["role"],
                    "status": r.get("status"),
                    "confidence": r.get("confidence"),
                    "evidence_text": r.get("evidence_text"),
                    "severity_band": r.get("severity_band"),
                },
            }
            pat_id = f"pat:{r['pattern_id']}" if r.get("pattern_id") is not None else None
            if pat_id and pat_id in nodes:
                edges.append({"source": did, "target": pat_id, "kind": "ATTRIBUTED_TO", "label": r["role"]})

        return {
            "nodes": list(nodes.values()),
            "edges": edges,
            "summary": {
                "clause_types": sum(1 for n in nodes.values() if n["kind"] == "clause_type"),
                "patterns": sum(1 for n in nodes.values() if n["kind"] == "pattern"),
                "contracts": sum(1 for n in nodes.values() if n["kind"] == "contract"),
                "disputes": sum(1 for n in nodes.values() if n["kind"] == "dispute"),
                "edges": len(edges),
            },
        }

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


class PgRepo(MemoryRepo):
    """Review queue from `attribution`; patterns and estimates from Postgres once pipeline.link.patterns and
    pipeline.stats.estimates have run (until then, the SYNTHETIC seed flags and keyword match)."""
    name = "postgres"

    def __init__(self, conn, embedder=None):
        super().__init__()
        self.conn, self._embedder = conn, embedder
        self.version = int(os.getenv("PATTERN_VERSION", "1"))
        self._est = None
        self._encoder = None
        self._roberta_encoder = None
        self._gliner = None
        self._laya = None

    def _get_embedder(self):
        if self._embedder is None:
            from pipeline.models.embed import get_embedder
            self._embedder = get_embedder(os.getenv("LOCAL_EMBED_MODEL", "qwen3-0.6b"))
        return self._embedder

    def _get_encoder(self):
        if self._encoder is None:
            d = config.DATA_DIR / "derived" / "models" / "legal-bert-base-cuad"
            if d.exists():
                from pipeline.models.encoder_cls import EncoderClassifier
                self._encoder = EncoderClassifier(d)
            else:
                self._encoder = False
        return self._encoder or None

    def _get_roberta_encoder(self):
        if self._roberta_encoder is None:
            d = config.DATA_DIR / "derived" / "models" / "roberta-large-cuad"
            if d.exists():
                from pipeline.models.encoder_cls import EncoderClassifier
                self._roberta_encoder = EncoderClassifier(d)
            else:
                self._roberta_encoder = False
        return self._roberta_encoder or None

    def _get_gliner(self):
        if self._gliner is None:
            try:
                from pipeline.models.extract_local import GLiNER2Extractor
                self._gliner = GLiNER2Extractor()
            except Exception:
                self._gliner = False
        return self._gliner or None

    def _get_laya(self):
        if self._laya is None:
            try:
                from pipeline.models.systemone import get_client
                self._laya = get_client("laya")
            except Exception:
                self._laya = False
        return self._laya or None

    def _estimates(self) -> dict[int, dict]:
        from pipeline.stats import estimates
        if self._est is None:
            self._est = estimates.read(self.conn, self.version)
        return self._est

    def flags(self):
        return list(self._estimates().values()) or super().flags()

    def _alternatives_for(self, clause_type: str, exclude_id: int, limit: int = 3) -> list[dict]:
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
        body = re.sub(r"^\s*(?:#+\s*)?(?:(?:section|article)\s+[\dIVXivx]+|\d+(?:\.\d+)*[.)]?)\s+[^.\n:]{2,80}[.:]\s*", "", text, flags=re.I)
        return body or text

    def _classify_encoder(self, text: str) -> dict | None:
        enc = self._get_encoder()
        if not enc:
            return None
        from pipeline.link.patterns import DEMO_TYPES
        res = enc.classify(self._strip_heading(text), labels=DEMO_TYPES)
        return {"label": res["label"], "score": round(res["score"], 3), "backend": res["backend"]}

    def _match_vec(self, text: str, vec) -> dict | None:
        from pipeline.link import patterns
        from pipeline.models.explain import TemplateExplainer
        min_sim = float(os.getenv("MATCH_MIN_SIM", patterns.MIN_SIM))
        m = patterns.match(self.conn, vec, self.version, min_sim=min_sim)
        enc_cls = self._classify_encoder(text)
        corroborated = False
        if m is None and enc_cls and enc_cls["score"] >= 0.65:
            soft_min = 0.48 if enc_cls["score"] >= 0.85 else 0.52
            m_soft = patterns.match(self.conn, vec, self.version, min_sim=min(soft_min, min_sim))
            if m_soft and m_soft["clause_type"] == enc_cls["label"]:
                m = m_soft
                corroborated = True
            elif enc_cls["score"] >= 0.85:
                m_typed = patterns.match(self.conn, vec, self.version, min_sim=0.48, clause_type=enc_cls["label"])
                if m_typed:
                    m = m_typed
                    corroborated = True
        f = m and self._estimates().get(m["pattern_id"])
        if not f:
            return None
        # Guard against Force Majeure boilerplate falsely matching Cap On Liability ("neither party shall be liable for delay...")
        low = text.lower()
        if m["clause_type"] == "Cap On Liability" and (
            "force majeure" in low or "beyond its reasonable control" in low or "beyond the reasonable control" in low
        ) and not any(k in low for k in ("fees paid", "aggregate liability", "maximum liability", "shall not exceed")):
            return None
        out = {
            **f,
            "pattern_label": m["label"],
            "similarity": round(m["similarity"], 3),
            "margin": m.get("margin"),
            "exemplar": m["exemplar"],
            "explanation": TemplateExplainer().explain(text, m["exemplar"] or "")["text"],
            "alternatives": self._alternatives_for(m["clause_type"], m["pattern_id"], limit=2),
        }
        if enc_cls:
            out["encoder_classification"] = enc_cls
            agrees = enc_cls["label"] == m["clause_type"]
            out["verification"] = {
                "status": "verified" if agrees else "divergent",
                "summary": (
                    f"Corroborated match: embedding similarity ({m['similarity']:.2f}) was below {min_sim:.2f}, but legal-bert-base-cuad strongly confirmed {m['clause_type']} ({enc_cls['score']:.0%})."
                    if corroborated
                    else f"Verified: Embedding match and legal-bert-base-cuad both agree on {m['clause_type']}."
                    if agrees
                    else f"Cross-check needed: Embedding matched {m['clause_type']}, while legal-bert-base-cuad predicted {enc_cls['label']} ({enc_cls['score']:.0%})."
                ),
            }
        else:
            out["verification"] = {
                "status": "single_model",
                "summary": "Matched by Qwen3-Embedding-0.6B (local CUAD encoder unavailable for cross-check).",
            }
        return out

    def match(self, text):
        if not self._estimates():
            return super().match(text)
        from pipeline.link import patterns
        vec = self._get_embedder().embed([patterns.normalise(text)])[0]
        return self._match_vec(text, vec)

    def analyze(self, text: str) -> dict:
        if not self._estimates():
            return super().analyze(text)
        from pipeline.link import patterns
        clauses = split_clauses(text)
        if not clauses:
            return {"total_clauses": 0, "flagged_count": 0, "abstained_count": 0, "clauses": []}
        vecs = self._get_embedder().embed([patterns.normalise(c["text"]) for c in clauses])
        out = []
        flagged = 0
        for c, vec in zip(clauses, vecs):
            m = self._match_vec(c["text"], vec)
            if m:
                flagged += 1
                flag = _format_flag(m)
            else:
                flag = {"matched": False, "message": "No known clause pattern matched this text closely enough."}
            out.append({
                "position": c["position"],
                "heading": c["heading"],
                "text": c["text"],
                "matched": bool(m),
                "flag": flag,
            })
        return {
            "total_clauses": len(out),
            "flagged_count": flagged,
            "abstained_count": len(out) - flagged,
            "clauses": out,
        }

    def specialists(self, text: str) -> dict:
        """Run all available live specialist models (Jev, ScaleDown Classify & Extract, Laya, Legal-BERT, GLiNER2) on `text`."""
        from pipeline.link.patterns import DEMO_TYPES
        from pipeline.models.systemone import SystemOneClassifier, get_client
        from pipeline.models.extract_local import ScaleDownExtractor

        labels = [*DEMO_TYPES, "Other / Unrelated"]

        def run_cls(fn):
            t0 = time.time()
            try:
                r = fn()
                return {**r, "ok": True, "seconds": round(time.time() - t0, 2)}
            except Exception as e:
                return {"ok": False, "error": str(e), "seconds": round(time.time() - t0, 2)}

        def run_ext(name, fn):
            t0 = time.time()
            try:
                r = fn()
                return {**r, "ok": True, "seconds": round(time.time() - t0, 2)}
            except Exception as e:
                return {"backend": name, "ok": False, "error": str(e), "seconds": round(time.time() - t0, 2)}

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
            return enc.classify(self._strip_heading(text), labels=DEMO_TYPES)

        def cls_rob():
            rob = self._get_roberta_encoder()
            if not rob:
                raise RuntimeError("roberta-large-cuad weights not found")
            return rob.classify(self._strip_heading(text), labels=DEMO_TYPES)

        def ext_sd():
            return ScaleDownExtractor().extract(text)

        def ext_gliner():
            g = self._get_gliner()
            if not g:
                raise RuntimeError("GLiNER2 weights not available")
            return g.extract(text)

        with ThreadPoolExecutor(max_workers=4) as pool:
            f_jev = pool.submit(run_cls, cls_jev)
            f_sd_c = pool.submit(run_cls, cls_sd)
            f_sd_e = pool.submit(run_ext, "scaledown-extract", ext_sd)
            # Local PyTorch models run sequentially on the main/single thread to avoid CUDA contention
            enc_res = run_cls(cls_enc)
            rob_res = run_cls(cls_rob)
            laya_res = run_cls(cls_laya)
            gliner_res = run_ext("gliner2", ext_gliner)

        classifications = [
            {"model": "jev:jev-1.14.0", **f_jev.result()},
            {"model": "scaledown-classify:scaledown/classify-1", **f_sd_c.result()},
            {"model": "encoder:legal-bert-base-cuad", **enc_res},
            {"model": "encoder:roberta-large-cuad", **rob_res},
            {"model": "laya:laya-typed-decisions", **laya_res},
        ]
        extractions = [f_sd_e.result(), gliner_res]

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

    def graph(self, clause_type: str | None = None, limit: int = 60) -> dict:
        """Build a live graph of clause types -> wording families -> CUAD contracts & attributed disputes from Postgres."""
        if not self._estimates():
            return super().graph(clause_type=clause_type, limit=limit)
        pats = self.patterns(clause_type=clause_type)[:limit]
        nodes: dict[str, dict] = {}
        edges: list[dict] = []
        pat_ids = []

        for p in pats:
            ct = p["clause_type"]
            ct_id = f"ct:{ct}"
            if ct_id not in nodes:
                nodes[ct_id] = {
                    "id": ct_id,
                    "kind": "clause_type",
                    "label": ct,
                    "meta": {"pattern_count": 0, "clause_count": 0},
                }
            nodes[ct_id]["meta"]["pattern_count"] += 1
            nodes[ct_id]["meta"]["clause_count"] += p["member_count"]

            pid_num = int(p["pattern_id"])
            pat_ids.append(pid_num)
            pid = f"pat:{pid_num}"
            nodes[pid] = {
                "id": pid,
                "kind": "pattern",
                "label": p["label"],
                "meta": {
                    "pattern_id": pid_num,
                    "clause_type": ct,
                    "member_count": p["member_count"],
                    "rate": p["rate"]["per_contract_year"],
                    "severity_median": p["severity"]["median"],
                    "exemplar": p.get("exemplar"),
                },
            }
            edges.append({"source": ct_id, "target": pid, "kind": "HAS_PATTERN"})

        if pat_ids:
            contract_rows = self.conn.execute(
                """SELECT DISTINCT ON (m.pattern_id, ct.id)
                          m.pattern_id, ct.id, COALESCE(ct.title, ct.external_id), ct.governing_law, m.similarity
                   FROM clause_pattern_member m
                   JOIN clause_instance c ON c.id = m.clause_instance_id
                   JOIN contract ct ON ct.id = c.contract_id
                   WHERE m.pattern_version = %s AND m.pattern_id = ANY(%s)
                   ORDER BY m.pattern_id, ct.id, m.similarity DESC""",
                (self.version, pat_ids),
            ).fetchall()
            # Keep top 2 contracts per pattern so the graph stays legible while still showing real provenance
            per_pat: dict[int, int] = {}
            for pat_num, cid, title, gov_law, sim in contract_rows:
                if per_pat.get(pat_num, 0) >= 2:
                    continue
                per_pat[pat_num] = per_pat.get(pat_num, 0) + 1
                c_node_id = f"con:{cid}"
                if c_node_id not in nodes:
                    nodes[c_node_id] = {
                        "id": c_node_id,
                        "kind": "contract",
                        "label": title[:48] + ("…" if len(title) > 48 else ""),
                        "meta": {"contract_id": cid, "title": title, "governing_law": gov_law},
                    }
                edges.append({
                    "source": f"pat:{pat_num}",
                    "target": c_node_id,
                    "kind": "APPEARS_IN",
                    "label": f"sim {float(sim):.2f}",
                })

        # Add attributed disputes (ASBCA/etc.) linked to their clause_pattern or clause_type
        attr_rows = self.conn.execute(
            """SELECT a.id, d.docket, d.forum, a.role, a.status, a.confidence,
                      ci.clause_type, m.pattern_id, ct.id, COALESCE(ct.title, ct.external_id),
                      s.band
               FROM attribution a
               JOIN dispute d ON d.id = a.dispute_id
               LEFT JOIN clause_instance ci ON ci.id = a.clause_instance_id
               LEFT JOIN contract ct ON ct.id = ci.contract_id
               LEFT JOIN clause_pattern_member m ON m.clause_instance_id = ci.id AND m.pattern_version = %s
               LEFT JOIN LATERAL (SELECT band FROM dispute_severity WHERE dispute_id = a.dispute_id ORDER BY id DESC LIMIT 1) s ON true
               ORDER BY a.id""",
            (self.version,),
        ).fetchall()
        from pipeline.link.severity import LABELS as SEV_LABELS
        for aid, docket, forum, role, status, conf, ctype, m_pid, cid, ctitle, sev_band in attr_rows:
            if clause_type and ctype != clause_type:
                continue
            d_node_id = f"disp:{aid}"
            nodes[d_node_id] = {
                "id": d_node_id,
                "kind": "dispute",
                "label": docket,
                "meta": {
                    "attribution_id": aid,
                    "forum": forum,
                    "role": role,
                    "status": status,
                    "confidence": conf,
                    "clause_type": ctype,
                    "severity_band": None if sev_band is None else SEV_LABELS[sev_band],
                },
            }
            if m_pid is not None and f"pat:{m_pid}" in nodes:
                edges.append({"source": d_node_id, "target": f"pat:{m_pid}", "kind": "ATTRIBUTED_TO", "label": role})
            elif ctype and f"ct:{ctype}" in nodes:
                edges.append({"source": d_node_id, "target": f"ct:{ctype}", "kind": "ATTRIBUTED_TO", "label": role})

        return {
            "nodes": list(nodes.values()),
            "edges": edges,
            "summary": {
                "clause_types": sum(1 for n in nodes.values() if n["kind"] == "clause_type"),
                "patterns": sum(1 for n in nodes.values() if n["kind"] == "pattern"),
                "contracts": sum(1 for n in nodes.values() if n["kind"] == "contract"),
                "disputes": sum(1 for n in nodes.values() if n["kind"] == "dispute"),
                "edges": len(edges),
            },
        }

    def overview(self) -> dict:
        from pipeline.link import patterns
        c_cnt = self.conn.execute("SELECT count(*) FROM contract").fetchone()[0]
        cl_cnt = self.conn.execute("SELECT count(*) FROM clause_instance").fetchone()[0]
        p_cnt = self.conn.execute("SELECT count(*) FROM clause_pattern WHERE version = %s", (self.version,)).fetchone()[0]
        d_cnt = self.conn.execute("SELECT count(*) FROM dispute").fetchone()[0]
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
        forum_rows = self.conn.execute(
            """SELECT CASE WHEN forum LIKE 'D:%' THEN 'FJC Federal District Courts' ELSE forum END AS grp, count(*)
               FROM dispute GROUP BY grp ORDER BY count(*) DESC LIMIT 10"""
        ).fetchall()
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
            "dispute_forums": [{"forum": r[0], "count": r[1]} for r in forum_rows],
            "models": _model_inventory(),
        }

    _SEL = """SELECT a.id, d.docket, a.role, a.status, a.confidence, c.text, a.evidence_text, a.evidence_start, a.evidence_end,
                     s.band, s.confidence, s.model, d.forum, d.decision_text,
                     COALESCE(ct.title, ct.external_id), c.clause_type, a.created_by, cp.pattern_id, cp.label
              FROM attribution a JOIN dispute d ON d.id = a.dispute_id
              LEFT JOIN clause_instance c ON c.id = a.clause_instance_id
              LEFT JOIN contract ct ON ct.id = c.contract_id
              LEFT JOIN clause_pattern_member m ON m.clause_instance_id = c.id AND m.pattern_version = 1
              LEFT JOIN clause_pattern cp ON cp.pattern_id = m.pattern_id AND cp.version = m.pattern_version
              LEFT JOIN LATERAL (SELECT band, confidence, model FROM dispute_severity WHERE dispute_id = a.dispute_id
                                 ORDER BY id DESC LIMIT 1) s ON true"""
    _KEYS = ("id", "dispute", "role", "status", "confidence", "clause_text", "evidence_text", "evidence_start", "evidence_end")

    def review(self, status="proposed"):
        from pipeline.link.severity import LABELS, MIN_CONF
        if status == "all":
            rows = self.conn.execute(self._SEL + " ORDER BY a.id").fetchall()
        else:
            rows = self.conn.execute(self._SEL + " WHERE a.status = %s ORDER BY a.id", (status,)).fetchall()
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
        return PgRepo(psycopg.connect(config.DATABASE_URL, connect_timeout=2, autocommit=True))  # reads never hold a transaction open
    except Exception as e:  # no DB: run on SYNTHETIC seed; /health reports which repo is live
        logging.getLogger(__name__).warning("Postgres unavailable (%s); using in-memory SYNTHETIC repo", e)
        return MemoryRepo()
