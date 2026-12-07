"""Iteration 05: the defect check asks whether the material shows the defect, not whether it is 'established'."""
from pipeline.defects import DefectDetector, DefectInput
from pipeline.tests.test_contract_eval import Client, registry  # noqa: F401 (registry is a fixture)


class Recording(Client):
    def __init__(self):
        super().__init__("positive")
        self.checks = []

    def ask(self, state, questions):
        self.checks += [q for q in questions.values() if q.get("type") == "noul"]
        return super().ask(state, questions)


def test_defect_check_wording(registry):
    client = Recording()
    DefectDetector(client, registry).analyze(DefectInput(text="A clause", brief="A brief"))
    text = client.checks[0]["instructions"]
    assert "read together, show this specific defect" in text and "only if this specific defect is established" not in text
    assert "clause type or an unfavorable term alone is insufficient" in text
