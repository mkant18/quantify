"""POST /review: one deterministic pipeline; synthetic risk off by default (Decision 47); defect backend failures degrade, never fail."""
import pytest
from fastapi.testclient import TestClient

from api import main
from api.repo import MemoryRepo

TEXT = ("\n  1. Services. Supplier shall use best efforts to deliver the services on time.\r\n"
        "2. Definitions. \"Services\" means the work described in each order.\n"
        "3. Governing law. This agreement is governed by the laws of the State of New York.\n")


class FakeDetector:
    def __init__(self, text, status="completed"):
        start = text.index("Supplier shall use best efforts")
        self.span = {"start": start, "end": start + len("Supplier shall use best efforts")}
        self.status, self.payloads = status, []

    def analyze(self, payload):
        self.payloads.append(payload)
        findings = [
            {"rule_id": "R-effort", "clause_id": "c1", "status": "present", "probability": 0.91, "evidence": [self.span],
             "evidence_kind": "clause", "reason_code": "R-effort", "reason": "Efforts standard is undefined.", "authority_ids": ["a1"]},
            {"rule_id": "R-law", "clause_id": "c3", "status": "absent", "probability": None, "evidence": [], "reason": "n/a", "authority_ids": []},
        ]
        return {"status": self.status, "backend": "fake", "rule_version": "v-test", "findings": findings, "raw": [], "scope": "synthetic rules"}


@pytest.fixture
def client(monkeypatch):
    main._repo = MemoryRepo()
    monkeypatch.delenv("DEFECT_BUDGET_USD", raising=False)
    monkeypatch.setattr(main, "_defect_detector", None)
    return TestClient(main.app)


def review(client, **extra):
    r = client.post("/review", json={"text": TEXT, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def matched(result):
    found = [c for c in result["clauses"] if c["wording_match"]]
    assert found, "the keyword demo repo should match the efforts clause"
    return found[0]


def test_result_shape_and_exact_offsets(client):
    result = review(client, filename="deal.txt")
    assert result["schema_version"] == 1 and result["runtime_mode"] == "hosted_api"
    assert result["roadmap"] == {"local_only_edition": "planned", "word_addin": "planned"}
    assert set(result) >= {"summary", "clauses", "defects", "defect_status", "key_terms", "definitions", "warnings"}
    assert result["context"] == {"filename": "deal.txt", "client_side": "buyer", "jurisdiction": "NY"}
    assert len(result["clauses"]) == 3 == result["summary"]["clause_count"]
    for i, c in enumerate(result["clauses"]):
        assert list(c) == ["clause_id", "position", "heading", "section_number", "start", "end", "text", "defects",
                           "wording_match", "precedents", "retrieval_status", "actionable"]
        assert c["position"] == i and c["clause_id"] == f"clause-{i}"
        assert TEXT[c["start"]:c["end"]].strip() == c["text"]  # offsets address the submitted text, CRLF and leading blanks included
    assert result["clauses"][0]["start"] <= TEXT.index("Supplier") and result["clauses"][2]["end"] == len(TEXT)
    assert [d["term"] for d in result["definitions"]] == ["Services"]
    assert "spend" in result  # the metered wrapper still reports the run


def test_default_omits_synthetic_rates_and_severity(client):
    result = review(client)
    assert "synthetic_risk_notice" not in result
    m = matched(result)["wording_match"]
    assert set(m) == {"clause_type", "pattern_id", "pattern_label", "similarity", "unusual_wording", "exemplar", "explanation",
                      "verification", "synthetic_risk_omitted"}
    assert m["synthetic_risk_omitted"] is True and m["clause_type"] == "efforts"
    assert "rate" not in str(result["clauses"]) and "severity" not in str(result["clauses"])
    assert "synthetic_preview" not in str(result)


def test_opt_in_synthetic_risk_carries_caveats_and_a_banner(client):
    result = review(client, include_synthetic_risk=True)
    m = matched(result)["wording_match"]
    assert m["synthetic_preview"] is True and m["caveats"] and len(m["rate"]["interval_90"]) == 2 and "median" in m["severity"]
    assert "synthetic_risk_omitted" not in m
    assert result["synthetic_risk_notice"].startswith("SYNTHETIC PREVIEW") and result["synthetic_risk_notice"] in result["warnings"]


def test_synthetic_risk_fails_closed_without_caveats(client, monkeypatch):
    class NoCaveats(MemoryRepo):
        def analyze(self, text):
            out = super().analyze(text)
            for c in out["clauses"]:
                c["flag"] = {k: v for k, v in c["flag"].items() if k != "caveats"}
            return out

    main._repo = NoCaveats()
    m = matched(review(client, include_synthetic_risk=True))["wording_match"]
    assert m["synthetic_risk_omitted"] is True and "rate" not in m and "severity" not in m and "synthetic_preview" not in m


@pytest.mark.parametrize("setup,reason", [
    ({}, "missing_budget_or_key"),                                   # DEFECT_BUDGET_USD unset
    ({"DEFECT_BUDGET_USD": "0"}, "missing_budget_or_key"),
    ({"DEFECT_BUDGET_USD": "50"}, "missing_budget_or_key"),          # above the $5 ceiling
    ({"DEFECT_BUDGET_USD": "abc"}, "missing_budget_or_key"),
])
def test_unconfigured_defect_backend_degrades_without_failing(client, monkeypatch, setup, reason):
    for k, v in setup.items():
        monkeypatch.setenv(k, v)
    result = review(client)
    assert result["defect_status"]["status"] == "unavailable" and result["defect_status"]["reason"] == reason
    assert result["defect_status"]["detail"] and result["defects"] == []
    assert len(result["clauses"]) == 3 and matched(result) and result["definitions"]  # everything else is still returned
    assert any("Defect checks were not completed" in w for w in result["warnings"])
    assert result["summary"]["defects_checked"] is False


def test_missing_provider_key_reports_missing_budget_or_key(client, monkeypatch):
    monkeypatch.setenv("DEFECT_BUDGET_USD", "1")
    monkeypatch.setattr("pipeline.eval.budget.make_client", lambda *a, **k: (_ for _ in ()).throw(KeyError("TYPESAFE_API_KEY")))
    status = review(client)["defect_status"]
    assert status["status"] == "unavailable" and status["reason"] == "missing_budget_or_key" and "KeyError" in status["detail"]
    monkeypatch.setenv("TYPESAFE_API_KEY", "set")  # configured key but the backend still cannot start: a different reason
    assert review(client)["defect_status"]["reason"] == "backend_unavailable"


def test_defect_backend_crash_is_reported_by_class_only(client, monkeypatch):
    class Crash:
        def analyze(self, payload):
            raise RuntimeError("sk-or-secret exploded with document text")

    monkeypatch.setattr(main, "defect_detector", lambda: Crash())
    result = review(client)
    assert result["defect_status"] == {"status": "unavailable", "reason": "backend_error", "detail": "Defect backend failed: RuntimeError"}
    assert "sk-or-secret" not in str(result) and matched(result)


def test_defects_attach_to_the_clause_holding_their_evidence(client, monkeypatch):
    detector = FakeDetector(TEXT)
    monkeypatch.setattr(main, "defect_detector", lambda: detector)
    result = review(client, brief="We are the buyer.", jurisdiction="NY", client_side="buyer", facts={"term": "1y"})
    (defect,) = result["defects"]
    assert defect["rule_id"] == "R-effort" and defect["clause_position"] == 0 and defect["clause_id"] == "clause-0"
    assert defect["evidence"][0]["text"] == "Supplier shall use best efforts"
    assert result["clauses"][0]["defects"] == [defect] and result["clauses"][0]["actionable"] is True
    assert result["clauses"][1]["defects"] == [] and result["defect_status"]["status"] == "completed"
    assert result["defect_status"]["counts"] == {"present": 1, "absent": 1} and result["summary"]["defect_count"] == 1
    payload = detector.payloads[0]
    assert (payload.text, payload.brief, payload.jurisdiction, payload.facts) == (TEXT, "We are the buyer.", "NY", {"term": "1y"})


def test_incomplete_defect_assessment_keeps_findings_and_flags_it(client, monkeypatch):
    monkeypatch.setattr(main, "defect_detector", lambda: FakeDetector(TEXT, status="error"))
    result = review(client)
    assert result["defect_status"]["status"] == "error" and result["defect_status"]["reason"] == "backend_error"
    assert len(result["defects"]) == 1 and any("not completed" in w for w in result["warnings"])


def test_defect_inputs_over_limits_degrade(client, monkeypatch):
    monkeypatch.setattr(main, "defect_detector", lambda: FakeDetector(TEXT))
    result = review(client, brief="x" * 9000)
    assert result["defect_status"]["reason"] == "input_not_supported" and "brief" in result["defect_status"]["detail"]
    assert "x" * 50 not in str(result["defect_status"])


def test_include_flags_skip_work(client, monkeypatch):
    monkeypatch.setattr(main, "defect_detector", lambda: pytest.fail("defects were not requested"))
    result = review(client, include_defects=False, include_precedents=False)
    assert result["defect_status"] == {"status": "skipped", "reason": "not_requested"}
    assert all(c["precedents"] == [] and c["retrieval_status"]["coverage"] == "not_requested" for c in result["clauses"])


def test_input_validation_and_backward_compatible_routes(client):
    assert client.post("/review", json={"text": ""}).status_code == 422
    assert client.post("/review", json={"text": "  \n "}).status_code == 422
    assert client.post("/review", json={"text": "x" * 200_001}).status_code == 422
    assert client.post("/review", json={"text": "ok", "include_synthetic_risk": "maybe"}).status_code == 422
    assert client.post("/review", json={"text": TEXT, "client_side": "bespoke counterparty"}).status_code == 200
    assert isinstance(client.get("/review").json(), list)  # the reviewer queue keeps its GET route on the same path
    assert client.get("/review/summary").status_code == 200
    assert client.post("/analyze", json={"text": "x" * 100_001}).status_code == 422
