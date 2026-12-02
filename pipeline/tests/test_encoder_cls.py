from pipeline.models.encoder_cls import CUAD_EXCLUDED, cuad_examples, label_maps, metrics, split_titles


def _doc(title, qas):
    return {"title": title, "paragraphs": [{"context": "", "qas": [
        {"id": f"{title}__{lab}", "answers": [{"text": t, "answer_start": 0} for t in texts]} for lab, texts in qas]}]}


def test_label_maps_roundtrip_and_duplicates():
    l2i, i2l = label_maps(["a", "b", "c"])
    assert l2i["b"] == 1 and i2l[2] == "c"
    try:
        label_maps(["a", "a"])
        assert False
    except ValueError:
        pass


def test_cuad_examples_excludes_metadata_dedupes_and_skips_empty():
    d = _doc("T1", [("Governing Law", ["NY law", "NY law"]), ("Parties", ["Acme"]), ("Cap On Liability", ["", "cap 5"])])
    ex = cuad_examples([d])
    assert [(e["label"], e["text"]) for e in ex] == [("Governing Law", "NY law"), ("Cap On Liability", "cap 5")]
    assert "Parties" in CUAD_EXCLUDED and "Governing Law" not in CUAD_EXCLUDED


def test_split_has_no_leakage_is_deterministic_and_sized():
    titles = [f"c{i}" for i in range(50)]
    a, b = split_titles(titles), split_titles(titles[::-1])
    assert a == b
    assert not set(a["train"]) & set(a["test"])
    assert set(a["train"]) | set(a["test"]) == set(titles)
    assert len(a["test"]) == 10
    assert split_titles(titles, seed=1)["test"] != a["test"]


def test_metrics():
    m = metrics([0, 0, 1, 1], [0, 1, 1, 1])
    assert m["accuracy"] == m["micro_f1"] == 0.75 and m["n"] == 4
    assert abs(m["macro_f1"] - (2 / 3 + 0.8) / 2) < 1e-9
    assert metrics([], [])["n"] == 0
