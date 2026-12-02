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


class _FakeChat:
    """Stands in for HttpTransport: returns chat-completions bodies in order and records requests."""

    def __init__(self, *contents):
        self.contents, self.bodies = list(contents), []

    def post(self, body):
        self.bodies.append(body)
        return {"choices": [{"message": {"role": "assistant", "content": self.contents.pop(0)}}]}


def test_scaledown_extract_checks_every_value_against_source():
    text = "This Agreement is made on March 3, 2020 between Acme Corp. and Beta LLC. Fees are $12,500."
    inner = ('{"parties": ["Acme Corp.", "Gamma Inc."], "dates": [{"value": "March 3, 2020", "kind": "agreement date"}], '
             '"amounts": [{"value": "$12,500", "context": "Fees"}, {"value": "$99,000", "context": "made up"}], "outcome": null}')
    envelope = f'{{"entities": [], "structured_result": {inner}, "ocr_text": null, "input_tokens": 120}}'
    t = _FakeChat(envelope)
    r = x.ScaleDownExtractor(transport=t).extract(text)
    assert r["backend"] == "scaledown-extract" and r["valid_json"]
    assert r["parties_verbatim"] == [True, False] and r["dates"][0]["verbatim"]
    assert [a["in_source"] for a in r["amounts"]] == [True, False]
    msgs = t.bodies[0]["messages"]
    assert msgs[0]["role"] == "system" and msgs[1] == {"role": "user", "content": text}
    rf = t.bodies[0]["response_format"]
    assert rf["type"] == "json_schema"
    assert {"parties", "dates", "amounts", "outcome"} <= rf["json_schema"]["schema"]["properties"].keys()


def test_scaledown_payload_unwraps_structured_result_and_nulls():
    p = x._scaledown_payload('{"structured_result": {"parties": null, "dates": [], "amounts": [], "outcome": "denied"}}')
    assert p == {"parties": [], "dates": [], "amounts": [], "outcome": "denied"}
    assert x._scaledown_payload('{"structured_result": "bad"}') is None


def test_scaledown_extract_retries_once_then_fails_cleanly():
    t = _FakeChat("not json", '{"parties": []}')
    r = x.ScaleDownExtractor(transport=t).extract("x")
    assert len(t.bodies) == 2 and r == x.failed("scaledown-extract")


def test_scaledown_extract_needs_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(x.BackendUnavailable, match="OPENROUTER_API_KEY"):
        x.get("scaledown-extract")
