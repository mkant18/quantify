"""Iteration 04: the defect check carries the rule's applicability and context requirements."""
from pipeline.defects import DefectDetector, DefectInput
from pipeline.tests.test_contract_eval import Client, registry  # noqa: F401 (registry is a fixture)


class Recording(Client):
    def __init__(self):
        super().__init__("positive")
        self.checks = []

    def ask(self, state, questions):
        self.checks += [q for q in questions.values() if q.get("type") == "noul"]
        return super().ask(state, questions)


def test_defect_check_includes_applicability_and_context(registry):
    client = Recording()
    r = DefectDetector(client, registry).analyze(DefectInput(text="A clause", brief="A brief"))
    assert r["status"] == "completed" and client.checks
    text = client.checks[0]["instructions"]
    assert "Brief requires 30 days notice" in text and "Complete termination terms" in text
    assert "Does the exit right violate the requested 30-day notice?" in text
