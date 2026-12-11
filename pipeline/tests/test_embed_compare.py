"""Side-by-side embedder comparison: deterministic fake embedders, no DB, network or model weights."""
import json

import numpy as np
import pytest

from pipeline.eval import embed_compare as ec


class Grouped:
    """One-hot vectors by a caller-supplied key; identical keys cluster at cosine 1, different keys at 0."""

    def __init__(self, name, key):
        self.name, self.key = name, key

    def embed(self, texts):
        out = np.zeros((len(texts), 16), dtype=np.float32)
        for i, text in enumerate(texts):
            out[i, self.key(text) % 16] = 1.0
        return out


def first(text):
    return {"cap": 0, "uncap": 1, "term": 2, "noncompete": 3}[text.split()[0]]


def first_and_parity(text):
    return first(text) * 2 + int(text.split()[-1]) % 2


def clauses():
    out = []
    for group, clause_type in (("cap", "Cap On Liability"), ("uncap", "Cap On Liability"),
                               ("term", "Termination For Convenience"), ("noncompete", "Non-Compete")):
        for i in range(8):
            out.append({"id": f"{group}-{i}", "clause_type": clause_type, "text": f"{group} clause {i}",
                        "embedding": None})
    return out


def test_identical_sides_agree_exactly():
    report = ec.run(Grouped("a", first), Grouped("a", first), clauses(), threshold=0.5, holdout=0.25)
    assert report["ari"]["overall"] == pytest.approx(1.0)
    assert report["family_overlap"]["left_to_right"]["median"] == pytest.approx(1.0)
    assert report["heldout"]["agreement"]["chosen_family_jaccard"]["median"] == pytest.approx(1.0)
    assert report["heldout"]["a_left"]["coverage_at_floor"] == report["corpus"]["holdout"]
    assert report["sides"]["a_left"]["families"] == 4  # two Cap families, one Termination, one Non-Compete
    assert report["heldout"]["a_left"]["similarity"]["median"] == pytest.approx(1.0)


def test_different_groupings_are_less_similar():
    report = ec.run(Grouped("a", first), Grouped("b", first_and_parity), clauses(), threshold=0.5,
                    holdout=0.25, min_size=2)
    # The held-out slice is hash-based, so a parity family can drop under min_size; the split itself is
    # still the point: the same clauses form many more, smaller families on the b side.
    assert report["sides"]["a"]["families"] == 4 and report["sides"]["b"]["families"] >= 6
    assert report["ari"]["overall"] < 1.0
    assert report["heldout"]["agreement"]["chosen_family_jaccard"]["median"] < 1.0


def test_holdout_is_deterministic_and_kept_out_of_the_corpus():
    data = clauses()
    held = ec.heldout_indices(data, 0.25)
    assert held and held == ec.heldout_indices(data, 0.25) and len(held) < len(data)
    report = ec.run(Grouped("a", first), Grouped("a", first), data, threshold=0.5, holdout=0.25)
    assert report["corpus"]["clauses"] + report["corpus"]["holdout"] == len(data)


def test_stored_vectors_skip_that_side_s_embedder():
    data = clauses()
    vectors = Grouped("s", first).embed([r["text"] for r in data])
    report = ec.run(None, Grouped("b", first), data, left_vectors=vectors, threshold=0.5, holdout=0.25)
    assert report["sides"]["left"]["families"] == 4


def test_dimension_mismatch_is_rejected():
    class Other:
        name = "other"

        def embed(self, texts):
            return np.ones((len(texts), 8), dtype=np.float32)

    with pytest.raises(ValueError, match="different dimensions"):
        ec.run(Grouped("a", first), Other(), clauses(), threshold=0.5, holdout=0.25)


def test_markdown_lists_both_sides_and_the_ari():
    text = ec.markdown(ec.run(Grouped("a", first), Grouped("b", first), clauses(), threshold=0.5, holdout=0.25))
    assert "# Embedder comparison" in text and "ARI overall" in text
    assert "| | a | b |" in text and "abstain" not in text


def test_jsonl_rows_keep_an_optional_embedding(tmp_path):
    path = tmp_path / "rows.jsonl"
    path.write_text("\n".join(json.dumps({"id": i, "clause_type": "Cap On Liability", "text": "cap clause"})
                              for i in range(2)), "utf-8")
    loaded = ec.load_clauses_jsonl(path)
    assert [r["embedding"] for r in loaded] == [None, None] and loaded[0]["clause_type"] == "Cap On Liability"


def test_queries_are_compared_against_both_corpora():
    query = [{"text": "cap clause 0", "clause_type": "Cap On Liability", "embedding": None}]
    report = ec.run(Grouped("a", first), Grouped("b", first_and_parity), clauses(), threshold=0.5,
                    holdout=0.25, min_size=2, queries=query)
    row = report["queries"][0]
    assert row["clause_type"] == "Cap On Liability"
    assert row["a"]["family"] and row["b"]["family"]
    assert row["a"]["similarity"] == pytest.approx(1.0)
    assert "## Queries" in ec.markdown(report)
