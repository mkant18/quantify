from types import SimpleNamespace

import numpy as np
import pytest

from api import reference_index as ri


def unit(score):
    result = np.zeros(1024, dtype=np.float32)
    result[:2] = [score, np.sqrt(1.0 - score ** 2)]
    return result


def item(case, cid):
    return {"case_key": case, "clause_id": cid, "clause_type": "X", "issue": "i", "clause_quote": "q",
            "similarity_basis": "b", "material_differences": "d", "embedding": unit(0.5).tolist(),
            "sources": [{"kind": "opinion", "url": "https://example.invalid/source"}],
            "reviewed_source_url": "https://example.invalid/source", "reviewed_record_sha256": "1" * 64,
            "reference_clause": {"clause_id": cid, "text": "q"}}


def test_reference_rank_keeps_alternatives_and_unknown_differences():
    a, b, c = item("a", 1), item("a", 2), item("b", 3)
    rows, identity = ri.inventory([c, b, a, dict(c, reviewed_source_url=None)])
    assert len(rows) == 3
    assert identity == ri.inventory([a, b, c])[1]
    assert identity != ri.inventory([a, dict(b, material_differences="d2"), c])[1]
    vectors = np.array([[unit(s) for s in values] for values in
                        ((0.9, 0.8, 0.6, 0.8, 0.8), (0.8, 0.7, 0.8, 0.9, 0.4), (0.7, 0.8, 0.8, 0.8, 0.5))])
    ranked, _ = ri.rank(rows, ri.LoadedIndex({}, vectors), unit(1.0), "X")
    assert [key for _, key, _, evidence in ranked if evidence["accepted"]] == [("a", 2), ("b", 3)]
    assert [e["typed_rank"] for _, _, _, e in ranked] == [1, 2, 3]
    with pytest.raises(ValueError, match="reference_vectors_invalid"):
        ri.rank(rows, ri.LoadedIndex({}, vectors), np.zeros(1024))


def test_reranker_uses_independent_evidence_and_abstains_on_truncation(monkeypatch):
    class Model:
        def pair_lengths(self, query, docs):
            return [513 if doc == "long" else 10 for doc in docs]

        def logits(self, query, docs):
            return np.array([0.6 if "Reviewed similarity basis" in doc else
                             (0.7 if doc == "confounder" else -1.0) for doc in docs])

    ranker = ri.ReferenceReranker()
    ranker.model = Model()
    entries = [item("a", 1), item("b", 2), item("c", 3)]
    entries[1]["material_differences"] = "confounder"
    entries[2]["material_differences"] = "long"
    candidates = [(0.7, ri.reference_key(it), it, {"accepted": True}) for it in entries]
    assert ranker.assess("0", candidates, None) == ["reference_reranker_truncated"]
    outcomes = [r[3] for r in candidates]
    assert [r["accepted"] for r in outcomes] == [True, False, False]
    assert outcomes[-1]["bge_gap"] is None and outcomes[-1]["difference_tokens_capped"] == 513
    assert outcomes[0]["bge_support"] == outcomes[1]["bge_support"]


def test_browser_parts_share_bounded_work():
    for limit in (ri.MAX_CLAUSES, ri.RERANKER_MAX_CLAUSES):
        seen = 0
        for part in range(1, 10):
            run = SimpleNamespace(trace=SimpleNamespace(contract={"part": part, "parts": 9}))
            seen += sum(ri.admit_clause(run, limit) for _ in range(40))
        assert seen == limit


def test_qwen_pair_keeps_comparisons_thresholds_and_actual_token_guard():
    class Model:
        device, dtype = "cpu", "float32"

        def pair_inputs(self, query, docs):
            for doc in docs:
                prefix = [2] if "Reviewed similarity basis" in doc else [3] if doc == "equal" else [4]
                yield prefix * (1025 if doc == "long" else 1024)

        def pair_logits(self, pairs):
            assert len(pairs) <= 2 and all(len(seq) == 1024 for seq in pairs)
            return np.array([0.0 if seq[0] in (2, 3) else -0.1 for seq in pairs])

    ranker = ri.ReferenceReranker("qwen_pair")
    ranker.model = Model()
    entries = [dict(item("a", 1), material_differences="short"),
               dict(item("b", 2), material_differences="equal"),
               dict(item("c", 3), material_differences="long")]
    candidates = [(0.7, ri.reference_key(it), it, {"accepted": True}) for it in entries]
    timing = {}
    assert ranker.assess("0", candidates, None, timing) == ["reference_reranker_truncated"]
    outcomes = [r[3] for r in candidates]
    assert [r["accepted"] for r in outcomes] == [True, False, False]
    assert outcomes[0]["qwen_support"] == 0 and outcomes[0]["qwen_gap"] == pytest.approx(0.1)
    assert outcomes[1]["qwen_gap"] == 0
    assert outcomes[2]["qwen_gap"] is None and outcomes[2]["difference_tokens"] == 1025
    assert timing == {"pairs": 4, "scored_pairs": 3, "longest_pair_tokens": 1025, "oversize_pairs": 1,
                      "device": "cpu", "dtype": "float32"}



def test_qwen_joint_uses_one_exact_card_prompt_per_document_and_raw_margin():
    from pipeline.models import qwen_reranker_config as qc
    from pipeline.models.rerank import QwenReranker

    class Tokenizer:
        def __init__(self):
            self.bodies = []

        def __call__(self, bodies, *, add_special_tokens, padding, truncation, return_attention_mask):
            assert len(bodies) <= 2
            assert not any((add_special_tokens, padding, truncation, return_attention_mask))
            start = len(self.bodies)
            self.bodies.extend(bodies)
            return {"input_ids": [[index] * (1020 if index < 3 else 1021)
                                  for index in range(start, start + len(bodies))]}

    tokenizer = Tokenizer()
    model = QwenReranker.__new__(QwenReranker)
    model.tok, model.pre, model.suf, model.batch = tokenizer, [8, 9], [10, 11], 2
    model.device, model.dtype = "cpu", "float32"
    margins, seen = [1e-9, 0.0, -1e-9], []

    def logits(pairs):
        assert len(pairs) <= 2
        assert all(len(ids) == 1024 and ids[:2] == [8, 9] and ids[-2:] == [10, 11] for ids in pairs)
        seen.extend(ids[2] for ids in pairs)
        return np.array([margins[ids[2]] for ids in pairs])

    model.pair_logits = logits
    ranker = ri.ReferenceReranker("qwen_joint")
    ranker.model = model
    original = dict(item("a", 1), issue=" Scope?  ", clause_quote="Exact text\nwith {braces}",
                    reference_clause={"clause_id": 1, "text": "Exact text\nwith {braces}"},
                    similarity_basis=" Similarity. ", material_differences=" Difference. ")
    entries = [original,
               dict(original, case_key="a2"),
               dict(original, case_key="b", material_differences="zero"),
               dict(original, case_key="c", material_differences="negative"),
               dict(original, case_key="d", material_differences="oversized")]
    candidates = [(0.7, ri.reference_key(it), it, {"accepted": True}) for it in entries]
    timing = {}
    assert ranker.assess("Only the draft\nwith a line break.", candidates, None, timing) == [
        "reference_reranker_truncated",
    ]

    assert qc.PREFIX + tokenizer.bodies[0] + qc.SUFFIX == (
        '<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the Instruct provided. '
        'Note that the answer can only be "yes" or "no".<|im_end|>\n<|im_start|>user\n'
        '<Instruct>: Decide whether the draft provides affirmative evidence that the reviewed case issue applies by analogy. '
        'Compare the object, actor, trigger, operative effect and exceptions where stated. '
        'Treat unstated draft facts as unknown. '
        'The similarity and differences describe the stored reference clause compared with the case. '
        'Answer yes only when the draft itself supports the material connection. '
        'Answer no for topic overlap alone, a material conflict, or insufficient evidence.\n\n'
        '<Query>: Only the draft\nwith a line break.\n\n'
        '<Document>: Reviewed case issue:  Scope?  \n'
        'Stored reference clause: Exact text\nwith {braces}\n'
        'Reviewed similarity of stored reference clause to case:  Similarity. \n'
        'Reviewed material differences between stored reference clause and case:  Difference. '
        '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
    )
    assert len(set(tokenizer.bodies)) == len(tokenizer.bodies) == 4
    assert seen == [0, 1, 2]
    outcomes = [r[3] for r in candidates]
    assert [r["accepted"] for r in outcomes] == [True, True, False, False, False]
    assert [r["qwen_joint_margin"] for r in outcomes] == [1e-9, 1e-9, 0.0, -1e-9, None]
    assert [r["joint_prompt_tokens"] for r in outcomes] == [1024, 1024, 1024, 1024, 1025]
    assert all(set(r) == {"accepted", "qwen_joint_margin", "joint_prompt_tokens"} for r in outcomes)
    assert timing == {"pairs": 4, "scored_pairs": 3, "longest_pair_tokens": 1025, "oversize_pairs": 1,
                      "device": "cpu", "dtype": "float32"}


@pytest.mark.parametrize(("failure", "reason"), [
    (None, None),
    ("dependency", "reference_reranker_unavailable"),
    ("nonfinite", "reference_reranker_invalid"),
    ("deadline", "reference_reranker_time_limit"),
])
def test_qwen_joint_real_routes_keep_control_hit_and_fill_remaining_cases(monkeypatch, failure, reason):
    from fastapi.testclient import TestClient
    from api import main
    from api.repo import PgRepo
    from pipeline import spend
    from pipeline.link import patterns
    from pipeline.models import embed
    from pipeline.models.interfaces import BackendUnavailable

    class Local:
        name = "qwen3-0.6b"

        def embed(self, texts, kind="doc"):
            return np.stack([unit(1.0) for _ in texts])

    text = "0 1 2 3 4 5 6"
    margins = [3e-9, 4e-9, 4e-9, 4e-9, 4e-9, -1.0]
    loads = []

    class JointModel:
        device, dtype = "cpu", "float32"

        def pair_inputs(self, query, docs, instruction):
            assert query == text
            return [[int(doc.rsplit(": ", 1)[-1])] for doc in docs]

        def pair_logits(self, pairs):
            ids = [p[0] for p in pairs]
            if 2 in ids and failure == "dependency":
                raise BackendUnavailable("structural simulation")
            if 2 in ids and failure == "nonfinite":
                return np.array([float("nan")] * len(ids))
            if 1 in ids and failure == "deadline":
                spend._RUN.get().started -= ri.RERANKER_DEADLINE_S + 1
            return np.array([margins[i] for i in ids])

    def load():
        loads.append(True)
        return JointModel()

    monkeypatch.setattr(embed, "Local", Local)
    monkeypatch.delenv("QUANTIFY_RETRIEVAL_POLICY", raising=False)
    assert PgRepo(None, embedder=Local())._reference_policy == "frozen"
    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", "qwen_joint")
    repo = PgRepo(None, embedder=Local())
    assert PgRepo(None, embedder=Local())._reference_reranker is repo._reference_reranker
    monkeypatch.setattr(repo._reference_reranker, "model", None)
    monkeypatch.setattr(repo._reference_reranker, "_load", load)
    records = [item(case, cid) for cid, case in enumerate(("a", "b", "b", "b", "c", "z"))]
    records[-1]["embedding"] = unit(0.98).tolist()
    for i, record in enumerate(records):
        record.update({k: "fixture" for k in ("case_name", "court", "docket", "decision_date", "holding", "limitations")})
        record["amounts"] = []
        record["material_differences"] = str(i)
    monkeypatch.setattr(repo, "_published_analogies", lambda: records)
    monkeypatch.setattr(repo, "_classify_encoder", lambda text: {"label": "X", "score": 0.9})
    monkeypatch.setattr(repo, "_estimates", lambda: {1: {}})
    monkeypatch.setattr(repo, "spend_cap_reached", lambda: True)
    monkeypatch.setattr(repo, "trace_context", lambda: {})
    monkeypatch.setattr(patterns, "match", lambda *args, **kwargs: None)
    vectors = np.array([[unit(s) for s in (composite, 0.8, 0.7, 0.7, 0.5)]
                        for composite in (0.96, 0.85, 0.9, 0.9, 0.9, 0.98)])
    monkeypatch.setattr(repo._reference_index, "get", lambda *args: ri.LoadedIndex({}, vectors))
    monkeypatch.setattr(main, "_repo", repo)
    with TestClient(main.app) as client:
        for route in ("/score", "/analyze"):
            response = client.post(route, json={"text": text})
            assert response.status_code == 200
            body = response.json()
            result = body if route == "/score" else body["clauses"][0]
            assert not result["matched"]
            hits = result["precedents"]
            # Vetted candidate hits lead; the legacy 0.72-cosine hit ("z", 5) only fills the remainder, so it
            # drops out entirely once three accepted candidates fit under limit. Candidates sort by margin,
            # so the 3e-9 hit ("a", 0) follows the 4e-9 ties (b before c, then clause_id).
            assert [(r["case_key"], r["clause_id"]) for r in hits] == (
                [("b", 2), ("c", 4), ("a", 0)] if reason is None else [("z", 5)]
            )
            assert hits[0]["retrieval_basis"] == ("reviewed_reference_cross_encoder" if reason is None else "clause_embedding")
            assert all(r["sources"] == records[r["clause_id"]]["sources"] for r in hits)
            assert all(r["reference_clause"] == records[r["clause_id"]]["reference_clause"] for r in hits)
            if reason is None:
                assert [r["reranker_margin"] for r in hits] == [4e-9, 4e-9, 3e-9]
            else:
                assert all(r["reranker_margin"] == 4e-9 for r in hits[1:])
            assert all("reranker_evidence_gap" not in r and "reranker_logit" not in r for r in hits)
            assert result["retrieval_status"] == {
                "result": "found", "coverage": "partial" if reason else "complete", "reasons": [reason] if reason else [],
            }
            steps = body["trace"]["clauses"][0]["steps"]
            timing = next(s for s in steps if s["step"] == "reference_reranker")
            assert timing["activation"] == "yes_minus_no" and timing["ms"] >= 0
            assert (timing["device"], timing["dtype"], timing["batch"]) == ("cpu", "float32", 2)
            assert timing["pairs"] == 6 and timing["oversize_pairs"] == 0
            assert timing["scored_pairs"] == (2 if failure in {"dependency", "nonfinite"} else 6)
            assert timing["partial_reasons"] == ([reason] if reason else [])
            candidates = next(s["rows"] for s in steps if s["step"] == "reviewed_reference_candidates")
            by_id = {r["clause_id"]: r for r in candidates}
            assert all(r["joint_prompt_tokens"] == 1 for r in candidates)
            assert by_id[0]["qwen_joint_margin"] == 3e-9 and by_id[5]["qwen_joint_margin"] == -1.0
            assert by_id[0]["accepted"] is (reason is None) and not by_id[5]["accepted"]
            assert by_id[0]["support"] == 0.7 and by_id[0]["differences"] == 0.5
            assert all("qwen_support" not in r and "qwen_gap" not in r for r in candidates)
    assert loads == [True]


def test_index_round_trip_checks_bytes_source_and_order(tmp_path, monkeypatch):
    from pipeline.models import embed
    class Local:
        name = "qwen3-0.6b"
        def embed(self, texts, kind):
            assert kind == "doc"
            return np.stack([unit(0.6) for _ in texts])
    monkeypatch.setattr(embed, "Local", Local)
    monkeypatch.setattr(ri, "model_revision", lambda: "snapshot")
    path = tmp_path / "index.npz"
    a, b = item("a", 1), item("b", 1)
    metadata = ri.build([b, a], Local(), path)
    import hashlib
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    rows, source = ri.inventory([a, b])
    cache = ri.IndexCache()
    assert cache.get(path, sha, rows, source).metadata == metadata
    with pytest.raises(ValueError, match="digest_mismatch"):
        cache.get(path, "0" * 64, rows, source)
    with pytest.raises(ValueError, match="identity_mismatch"):
        cache.get(path, sha, rows, "stale")
    with pytest.raises(FileExistsError):
        ri.build([a, b], Local(), path)


@pytest.mark.parametrize("policy", ["simple", "bge", "qwen_pair"])
def test_real_routes_return_multiple_reviewed_candidates_even_after_family_abstains(monkeypatch, policy):
    from fastapi.testclient import TestClient
    from api import main
    from api.repo import PgRepo
    from pipeline.models import embed
    from pipeline.link import patterns

    class Local:
        name = "qwen3-0.6b"
        def embed(self, texts, kind="doc"):
            return np.stack([unit(1.0) for _ in texts])

    monkeypatch.setattr(embed, "Local", Local)
    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", policy)
    repo = PgRepo(None, embedder=Local())
    records = [item("a", 1), item("a", 2), item("b", 3)]
    records[0]["material_differences"] = "confounder"
    if policy == "bge":
        class CrossEncoder:
            def pair_lengths(self, query, docs):
                return [10] * len(docs)

            def logits(self, query, docs):
                return np.array([1.0 if "Issue:" in doc else 2.0 if doc == "confounder" else 0.0 for doc in docs])
        repo._reference_reranker.model = CrossEncoder()
    if policy == "qwen_pair":
        class PairModel:
            device, dtype = "cpu", "float32"

            def pair_inputs(self, query, docs):
                return [[1 if "Issue:" in doc else 2 if doc == "confounder" else 0] for doc in docs]

            def pair_logits(self, pairs):
                return np.array([seq[0] for seq in pairs])

        monkeypatch.setattr(repo._reference_reranker, "model", PairModel())
    for record in records:
        record.update({k: "fixture" for k in ("case_name", "court", "docket", "decision_date", "holding", "limitations")})
        record["amounts"] = []
    monkeypatch.setattr(repo, "_published_analogies", lambda: records)
    monkeypatch.setattr(repo, "_classify_encoder", lambda text: {"label": "Y", "score": 0.9})
    monkeypatch.setattr(repo, "_estimates", lambda: {1: {}})
    monkeypatch.setattr(repo, "spend_cap_reached", lambda: True)
    monkeypatch.setattr(repo, "trace_context", lambda: {})
    monkeypatch.setattr(patterns, "match", lambda *args, **kwargs: None)
    vectors = np.array([[unit(s) for s in v] for v in
                        ((0.9, 0.8, 0.6, 0.8, 0.8), (0.8, 0.7, 0.8, 0.9, 0.4), (0.7, 0.8, 0.8, 0.8, 0.5))])
    monkeypatch.setattr(repo._reference_index, "get", lambda *args: ri.LoadedIndex({}, vectors))
    monkeypatch.setattr(main, "_repo", repo)
    with TestClient(main.app) as client:
        for route in ("/score", "/analyze"):
            response = client.post(route, json={"text": "0 1 2 3 4 5 6"})
            assert response.status_code == 200
            body = response.json()
            result = body if route == "/score" else body["clauses"][0]
            assert not result["matched"]
            assert {(r["case_key"], r["clause_id"]) for r in result["precedents"]} == {("a", 2), ("b", 3)}
            assert result["retrieval_status"] == {"result": "found", "coverage": "complete", "reasons": []}
            steps = body["trace"]["clauses"][0]["steps"]
            assert sum(s["step"] == "retrieval_status" for s in steps) == 1
            if policy == "qwen_pair":
                timing = next(s for s in steps if s["step"] == "reference_reranker")
                assert timing["activation"] == "yes_minus_no" and timing["scored_pairs"] == 3
                assert all(r["reranker_logit"] == 1 and r["reranker_evidence_gap"] == 1 for r in result["precedents"])


def test_score_short_segments_skip_match_and_search_up_to_six_word_boundary(monkeypatch):
    from fastapi.testclient import TestClient
    from api import main
    from api.repo import MemoryRepo

    repo = MemoryRepo()
    calls = []
    monkeypatch.setattr(repo, "match", lambda text: calls.append(("match", text)))
    monkeypatch.setattr(repo, "search_precedents", lambda text, **kw: calls.append(("search", text)) or {
        "precedents": [], "retrieval_status": {"result": "none", "coverage": "complete", "reasons": []},
    })
    monkeypatch.setattr(main, "_repo", repo)
    with TestClient(main.app) as client:
        for text in ("1.", "0 1 2 3 4"):
            response = client.post("/score", json={"text": text})
            assert response.status_code == 200
            result = response.json()
            assert result["retrieval_status"] == {"result": "none", "coverage": "not_checked", "reasons": ["too_short"]}
            assert result["trace"]["clauses"][0]["outcome"]["abstain_reason"] == "too_short"
            assert result["spend"]["attempts"] == 0
            assert not calls
        text = "0 1 2 3 4 5"
        result = client.post("/score", json={"text": text}).json()
        assert result["retrieval_status"]["coverage"] == "complete"
        assert calls == [("match", text), ("search", text)]


@pytest.mark.parametrize("index_missing", [False, True])
@pytest.mark.parametrize("policy", ["grounded", "span_relation"])
def test_evidence_routes_send_only_vetted_hits(monkeypatch, index_missing, policy):
    import json

    from fastapi.testclient import TestClient

    from api import main
    from api.repo import PgRepo
    from pipeline.link import patterns
    from pipeline.models import embed, grounded_reference as gr, span_relation as sr

    class Local:
        name = "qwen3-0.6b"

        def embed(self, texts, kind="doc"):
            return np.stack([unit(1.0) for _ in texts])

    calls = []
    legacy_calls = []

    class Model:
        def reply(self, payload, deadline):
            # Only supplied evidence fields, with no case IDs or endpoint metadata.
            assert set(payload) == {"draft", "quote", "basis", "issue", "differences"}
            assert payload["quote"] == [("Q1", "q")] and payload["issue"] == [("I1", "i")]
            assert payload["basis"] == [("B1", "b")]
            fixture = int(payload["differences"][0][1])
            calls.append(fixture)
            if fixture == 1:
                result = [["C", ["D1"], ["Q1"]]] * 5
            elif fixture == 2:
                result = [["U"]] * 5
            else:
                result = [["S", ["D1"], ["Q1"]]] * 5
            raw = json.dumps(result)
            return (raw, raw), 40, None

    class Native:
        def reset_batch(self):
            pass

        def inspect(self, text):
            return {"prompt_tokens": 400}, None

        def extract(self, texts, *, deadline):
            assert 1 <= len(texts) <= sr.cfg.BATCH
            rows = []
            for text in texts:
                fixture = int(text.split("[M]\n")[1].split("\n[/M]")[0])
                calls.append(fixture)
                fields = {"D": "A placeholder draft has enough words for processing.",
                          "Q": "q", "B": "b", "I": "i", "M": str(fixture)}
                expected, offsets = sr.serialize(fields)
                assert text == expected
                raw = {prompt: [] for prompt in sr.cfg.NATIVE_PROMPTS.values()}
                if fixture != 2:
                    link = {}
                    for side, field in (("head", "draft"), ("tail", "quote")):
                        start, end = offsets[field]
                        link[side] = {"start": start, "end": end, "text": text[start:end]}
                    for facet in sr.cfg.FACETS:
                        label = f"{'conflicts' if fixture == 1 else 'supports'}_{facet}"
                        raw[sr.cfg.NATIVE_PROMPTS[label]].append(link)
                rows.append(raw)
            return rows

    monkeypatch.setattr(embed, "Local", Local)
    monkeypatch.setattr(gr, "GROUNDED_ASSESSOR", gr.GroundedAssessor(Model))
    monkeypatch.setattr(sr, "SPAN_RELATION_ASSESSOR", sr.SpanRelationAssessor(lambda *a, **kw: Native()))
    monkeypatch.setenv("QUANTIFY_RETRIEVAL_POLICY", policy)
    repo = PgRepo(None, embedder=Local())
    records = [item(case, cid) for cid, case in enumerate(("a", "b", "b", "b", "c", "d", "z", "z"))]
    for i, record in enumerate(records):
        record.update({k: "placeholder" for k in ("case_name", "court", "docket", "decision_date", "holding", "limitations")})
        record.update(amounts=[], material_differences=str(i))
    # An assessor policy skips the legacy retrievals entirely: their hits would be discarded anyway.
    monkeypatch.setattr(repo, "_retrieve_precedents", lambda *a: legacy_calls.append("precedents") or ([], True, []))
    monkeypatch.setattr(repo, "_retrieve_reviewed_mechanisms", lambda *a: legacy_calls.append("mechanisms") or ([], True, []))
    monkeypatch.setattr(repo, "_published_analogies", lambda: records)
    monkeypatch.setattr(repo, "_classify_encoder", lambda text: {"label": "X", "score": 0.9})
    monkeypatch.setattr(repo, "_estimates", lambda: {1: {}})
    monkeypatch.setattr(repo, "spend_cap_reached", lambda: True)
    monkeypatch.setattr(repo, "trace_context", lambda: {})
    monkeypatch.setattr(patterns, "match", lambda *args, **kwargs: None)
    vectors = np.array([[unit(s) for s in (0.96 - i * 0.03, 0.8, 0.7, 0.7, 0.5)] for i in range(len(records))])

    def index(*args):
        if index_missing:
            raise ValueError("reference_index_unconfigured")
        return ri.LoadedIndex({}, vectors)

    monkeypatch.setattr(repo._reference_index, "get", index)
    monkeypatch.setattr(main, "_repo", repo)
    with TestClient(main.app) as client:
        for route in ("/score", "/analyze"):
            response = client.post(route, json={"text": "A placeholder draft has enough words for processing."})
            assert response.status_code == 200
            body = response.json()
            result = body if route == "/score" else body["clauses"][0]
            assert not result["matched"]
            hits = result["precedents"]
            assert [(r["case_key"], r["clause_id"]) for r in hits] == ([] if index_missing else [("a", 0), ("b", 3), ("c", 4)])
            assert all(r["retrieval_basis"] == f"reviewed_reference_{policy}" for r in hits)
            assert all(r["reference_clause"] == records[r["clause_id"]]["reference_clause"] for r in hits)
            assert result["retrieval_status"]["coverage"] == ("unavailable" if index_missing else "complete")
            assert "raw_model_output" not in response.text
    assert legacy_calls == []
    assert calls == ([] if index_missing else list(range(6)) * 2)
