import pytest

from pipeline.models import extract_local as x
from pipeline.models.interfaces import BackendUnavailable


def test_names_match():
    assert x.names_match("Electric City Corp.", "ELECTRIC CITY CORP")
    assert x.names_match("Acme  Inc", "Acme, Inc., a Delaware corporation")
    assert not x.names_match("Acme Inc", "Beta Inc")
    assert not x.names_match("", "Acme")


def test_prf_counts():
    assert x.prf(["Acme Inc", "Foo"], ["ACME INC.", "Beta LLC"]) == (1, 2, 1)


@pytest.mark.parametrize("s,iso", [
    ("7th day of September, 1999.", "1999-09-07"), ("September 7, 1999", "1999-09-07"), ("Sept. 7th, 1999", "1999-09-07"),
    ("2001-02-03", "2001-02-03"), ("12/31/2004", "2004-12-31"), ("February 30, 2000", None), ("the Closing Date", None)])
def test_iso_date(s, iso):
    assert x.iso_date(s) == iso


GOOD = '{"parties": ["Acme"], "dates": [{"value": "May 1, 2020", "kind": "agreement date"}], "amounts": [{"value": 1500, "context": "fee"}], "outcome": null}'


def test_parse_json_reply():
    p = x.parse_json_reply("```json\n" + GOOD + "\n```")
    assert p["amounts"] == [{"value": "1500", "context": "fee"}] and p["outcome"] is None
    for bad in ("not json", '{"parties": "Acme"}', GOOD.replace('"outcome": null', '"outcome": 5'), GOOD[:-5], "",
                GOOD.replace('"parties": ["Acme"]', '"parties": [1]')):
        assert x.parse_json_reply(bad) is None


def test_check_flags():
    text = "Acme Corp agrees to pay $1,500.00 on May 1, 2020."
    p = x.parse_json_reply(GOOD.replace("Acme", "Acme Corp").replace("1500", "\"$1,500.00\"").replace("May 1", "1 May"))
    p["amounts"].append({"value": "$9,999", "context": ""})
    r = x.check(p, text, "t")
    assert r["parties_verbatim"] == [True] and r["dates"][0]["verbatim"] is False
    assert [a["in_source"] for a in r["amounts"]] == [True, False] and r["valid_json"] is True


def test_failed_shape():
    assert x.failed("t")["valid_json"] is False


def test_nuextract_nulls():
    p = x._nuextract_payload('{"parties": null, "dates": [], "amounts": [], "outcome": "denied"}')
    assert p["parties"] == [] and p["outcome"] == "denied"
    assert x._nuextract_payload("garbage") is None


def test_missing_weights(monkeypatch):
    monkeypatch.setattr(x, "_cached", lambda repo: False)
    with pytest.raises(BackendUnavailable):
        x.get("qwen3-1.7b-json")
