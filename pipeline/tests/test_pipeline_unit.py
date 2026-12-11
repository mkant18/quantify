"""Unit tests for pipeline pieces with no prior coverage: ONNX encoder, clause splitting edges, text normalisation,
severity/estimate/report helpers. No network, no Postgres."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.extract.parse import split_clauses
from pipeline.link import patterns, severity
from pipeline.models import encoder_onnx
from pipeline.models.encoder_onnx import OnnxEncoderClassifier
from pipeline.stats import estimates
from pipeline.stats.report import build_flags

ROOT = Path(__file__).resolve().parents[2]


# ---- encoder_onnx ----
class _Enc:
    def __init__(self, ids, mask=None, types=None):
        self.ids, self.attention_mask, self.type_ids = ids, mask or [1] * len(ids), types or [0] * len(ids)


class _Tok:
    def __init__(self):
        self.max_len = None

    def enable_truncation(self, n):
        self.max_len = n

    def encode_batch(self, texts):
        return [_Enc(list(range(1, len(t.split()) + 1))) for t in texts]


class _Sess:
    def __init__(self, logits):
        self.logits, self.feeds = np.asarray(logits, dtype=np.float32), None

    def run(self, names, feeds):
        assert names == ["logits"]
        self.feeds = feeds
        return [np.tile(self.logits, (len(feeds["input_ids"]), 1))]


def _clf(logits, labels=("A", "B", "C")):
    c = OnnxEncoderClassifier.__new__(OnnxEncoderClassifier)
    c.labels, c.max_len, c.name, c.tok, c.sess = list(labels), 512, "stub", _Tok(), _Sess(logits)
    return c


def test_onnx_classify_softmax_label_score_backend():
    r = _clf([0.0, 2.0, 1.0]).classify("one two three")
    p = np.exp([0, 2, 1]) / np.exp([0, 2, 1]).sum()
    assert r["label"] == "B" and r["backend"] == "encoder:stub" and r["score"] == pytest.approx(float(p[1]))


def test_onnx_classify_restricted_labels_renormalises_and_ignores_unknown():
    c = _clf([0.0, 2.0, 1.0])
    r = c.classify("x y", labels=["A", "C", "Nope"])  # unknown labels are dropped; B is not a candidate
    assert r["label"] == "C" and r["score"] == pytest.approx(float(np.exp(1) / (np.exp(1) + 1)))
    with pytest.raises(ValueError, match="none of the requested labels"):
        c.classify("x", labels=["Nope"])


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_onnx_classify_rejects_non_finite_logits(bad):
    with pytest.raises(ValueError, match="non-finite"):  # a NaN softmax would otherwise answer the first label
        _clf([0.0, bad, 1.0]).classify("x y")


def test_onnx_logits_pads_batch_and_feeds_three_int64_inputs():
    c = _clf([1.0, 0.0, 0.0])
    out = c.logits(["a b c", "a"])
    f = c.sess.feeds
    assert out.shape == (2, 3) and set(f) == {"input_ids", "attention_mask", "token_type_ids"}
    assert f["input_ids"].shape == (2, 3) and f["input_ids"].dtype == np.int64
    assert f["input_ids"].tolist() == [[1, 2, 3], [1, 0, 0]] and f["attention_mask"].tolist() == [[1, 1, 1], [1, 0, 0]]


@pytest.mark.legacy_local
def test_onnx_init_reads_meta_json_labels(monkeypatch):
    import onnxruntime
    import tokenizers
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "meta.json").write_text(json.dumps({"labels": ["X", "Y"], "max_len": 256, "name": "demo"}), "utf-8")
        tok = _Tok()
        monkeypatch.setattr(tokenizers.Tokenizer, "from_file", staticmethod(lambda p: tok))
        monkeypatch.setattr(onnxruntime, "InferenceSession", lambda path, opts, providers: ("session", Path(path).name, providers))
        c = OnnxEncoderClassifier(d)
    assert c.labels == ["X", "Y"] and c.max_len == 256 and c.name == "demo" and tok.max_len == 256
    assert c.sess == ("session", "model.onnx", ["CPUExecutionProvider"])


@pytest.mark.legacy_local
def test_onnx_missing_meta_json_fails_loudly():
    with tempfile.TemporaryDirectory() as d, pytest.raises(FileNotFoundError):
        OnnxEncoderClassifier(d)


@pytest.mark.legacy_local
def test_bundled_model_types_a_liability_cap_clause():
    d = ROOT / "api" / "models" / "legal-bert-cuad-int8"
    if not (d / "model.onnx").exists():
        pytest.fail("bundled ONNX model missing from api/models/legal-bert-cuad-int8")
    clf = encoder_onnx.OnnxEncoderClassifier(d)
    meta = json.loads((d / "meta.json").read_text("utf-8"))
    assert clf.labels == meta["labels"] and "Cap On Liability" in clf.labels
    r = clf.classify("In no event shall either party's aggregate liability exceed the fees paid in the twelve months preceding the claim.")
    assert r["label"] == "Cap On Liability" and 0.0 < r["score"] <= 1.0


# ---- split_clauses edges ----
def test_split_empty_and_whitespace_only():
    assert split_clauses("") == [] and split_clauses("  \n\t ") == []


def test_split_unnumbered_single_paragraph_and_paragraph_fallback():
    one = split_clauses("  Just one paragraph with no numbering.  ")
    assert len(one) == 1 and one[0]["text"] == "Just one paragraph with no numbering." and one[0]["heading"] is None
    t = "Governing Law. Ontario applies.\n\nThe parties agree to arbitrate disputes."
    cs = split_clauses(t)
    assert [c["position"] for c in cs] == [0, 1] and cs[0]["heading"] == "Governing Law" and cs[1]["heading"] == "The parties agree to arbitrate disputes"  # a lone sentence doubles as its own heading
    assert t[cs[1]["start"]:cs[1]["end"]].strip() == cs[1]["text"]


def test_split_section_and_article_headings_and_offsets():
    t = "Section 3 - Notices\nGive written notice.\nARTICLE IV: Fees\nPay monthly.\n"
    cs = split_clauses(t)
    assert [c["heading"] for c in cs] == ["Section 3 - Notices", "ARTICLE IV: Fees"]
    assert cs[0]["text"].startswith("Section 3") and cs[1]["text"].startswith("ARTICLE IV")
    assert "".join(t[c["start"]:c["end"]] for c in cs) == t  # spans tile the text


def test_split_leading_preamble_is_kept_out_of_the_first_clause():
    cs = split_clauses("Preamble text.\n1. Term\nOne year.\n")
    assert len(cs) == 1 and cs[0]["text"].startswith("1. Term") and cs[0]["start"] == len("Preamble text.\n")


def test_split_markdown_headings_and_dotted_numbers():
    cs = split_clauses("## 2.1 Fees\nPaid monthly.\n2.2) Late fees\nOne percent.\n")
    assert len(cs) == 2 and cs[0]["heading"].startswith("2.1 Fees") and cs[1]["text"].startswith("2.2)")


def test_split_year_in_prose_is_not_a_heading():
    cs = split_clauses("1. Revenue. Sales in 2019. 2020 Revenue grew strongly.")
    assert len(cs) == 1


# ---- patterns.normalise / nearest ----
def test_normalise_quotes_and_whitespace():
    assert patterns.normalise("  “Fees”   are\n\tdue — it’s ‘final’  ") == "\"Fees\" are due — it's 'final'"
    assert patterns.normalise("") == ""


def test_thresholds_are_ordered():
    assert 0 < patterns.FLOOR_SIM < patterns.MIN_SIM < 1


def test_nearest_picks_best_centroid_and_cosine():
    cents = np.array([[1.0, 0.0], [0.0, 1.0]])
    assert patterns.nearest(np.array([0.1, 0.99]), cents) == (1, pytest.approx(0.99))
    assert patterns.nearest(np.array([0.1, 0.99]), cents, min_sim=0.995) is None


def test_cluster_numbering_follows_first_appearance():
    v = np.array([[0.0, 1.0], [1.0, 0.0], [0.0, 1.0], [1.0, 0.0]])
    assert list(patterns.cluster(v, threshold=0.1)) == [0, 1, 0, 1]


# ---- severity ----
def test_dollars_units_and_bands():
    assert severity.dollars("$1,250,000") == 1_250_000 and severity.dollars("$2.5 million") == 2_500_000
    assert severity.dollars("$3 Billion") == 3e9 and severity.dollars("$40 thousand") == 40_000
    assert [severity.band_of(x) for x in (None, 0, 99_999, 100_000, 999_999, 1e6, 9_999_999, 1e7)] == [None, 0, 0, 1, 1, 2, 2, 3]
    assert len(severity.LABELS) == len(severity.LEVELS) == 4


def test_excerpt_short_text_unchanged():
    assert severity.excerpt("short") == "short"


# ---- estimates rows ----
_FLAG = {"pattern_id": 7, "clause_type": "efforts", "n_contracts": 10, "n_disputes": 2, "exposure_years": 5.0, "n_amounts_disclosed": 1,
         "n_amounts_missing": 1, "caveats": ["c"], "sources": {"disputes": 2}, "rate_per_contract_year": 0.2,
         "rate_interval_90": (0.1, 0.3), "rate_interval_95": (0.05, 0.4), "severity_median": 100.0, "severity_interval_90": (10.0, 900.0),
         "covariates_adjusted": ["industry"]}


def test_estimate_rows_levels_and_metrics():
    rows = estimates.to_rows(_FLAG, "run1")
    assert sorted(r["interval_level"] for r in rows) == [0.9, 0.9, 0.95] and len(rows) == 3
    assert {r["model_run"] for r in rows} == {"run1"}
    back = estimates.from_rows(rows)
    assert back["rate_interval_95"] == (0.05, 0.4) and back["severity_interval_90"] == (10.0, 900.0) and back["covariates_adjusted"] == ["industry"]


# ---- stats.report.build_flags ----
def _freq(n_disputes):
    return pd.DataFrame([{"pattern_id": 1, "clause_type": "efforts", "n_contracts": 50, "n_disputes": n_disputes, "exposure_years": 80.0,
                          "rate_mean": 0.05, "rate_lo90": 0.02, "rate_hi90": 0.09, "rate_lo95": 0.01, "rate_hi95": 0.1,
                          "covariates_adjusted": ["industry"]}])


def _sev(n_disclosed, n_missing, pid=1):
    return pd.DataFrame([{"pattern_id": pid, "median_loss": 1e6, "loss_lo90": 1e5, "loss_hi90": 1e7, "n_disclosed": n_disclosed,
                          "n_missing": n_missing, "caveats": ["sev caveat"], "covariates_adjusted": ["deal_size_band"]}])


def test_build_flags_caveats_and_shape():
    f = build_flags(_freq(3), _sev(2, 5), extra_caveats=["extra"])[0]
    assert f["caveats"][0].startswith("Association, not causation") and "extra" in f["caveats"]
    assert "Small sample: fewer than 5 disputes." in f["caveats"] and "sev caveat" in f["caveats"]
    assert "Most disputes have no disclosed amount." in f["caveats"]
    assert f["covariates_adjusted"] == ["deal_size_band", "industry"] and f["severity_median"] == 1e6
    assert f["rate_interval_90"] == (0.02, 0.09) and f["sources"] == {"disputes": 3, "contracts": 50}


def test_build_flags_without_severity_and_large_sample():
    f = build_flags(_freq(9), _sev(1, 0, pid=99))[0]  # severity exists only for another pattern
    assert f["severity_median"] is None and f["severity_interval_90"] is None
    assert "No severity estimate: no disputes with amount data." in f["caveats"] and not any("Small sample" in c for c in f["caveats"])
    g = build_flags(_freq(9), _sev(6, 1))[0]
    assert not any("Most disputes" in c for c in g["caveats"])
