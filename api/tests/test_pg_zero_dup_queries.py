"""PgRepo.analyze must not repeat work per clause: one `patterns.match` query and at most one type-model call each."""
from collections import Counter

import numpy as np
import pytest

from api.repo import PgRepo
from pipeline.link import patterns
from pipeline.stats import estimates
from pipeline.tests.test_core import db  # noqa: F401  (scratch-schema fixture)
from pipeline.tests.test_estimates import FLAG
from pipeline.tests.test_patterns import CAP, UNCAPPED, HashEmbedder

pytestmark = pytest.mark.postgres

CAP_TEXT = "In no event shall liability exceed the fees paid in the prior 12 months."
CAFETERIA = "The cafeteria serves lunch from noon on weekdays and closes at two."


@pytest.fixture
def repo(db, monkeypatch):
    sid = db.execute("INSERT INTO source (kind, ref) VALUES ('cuad','t') RETURNING id").fetchone()[0]
    cid = db.execute("INSERT INTO contract (source_id, external_id) VALUES (%s,'c1') RETURNING id", (sid,)).fetchone()[0]
    for i, t in enumerate(CAP + UNCAPPED):
        db.execute("INSERT INTO clause_instance (contract_id, position, text, text_hash, clause_type) VALUES (%s,%s,%s,%s,%s)",
                   (cid, i, t, str(i), "Cap On Liability" if i < 3 else "Uncapped Liability"))
    patterns.build(db, HashEmbedder(), ["Cap On Liability", "Uncapped Liability"], threshold=0.5, version=1, min_size=2)
    pid = db.execute("SELECT pattern_id FROM clause_pattern WHERE clause_type = 'Cap On Liability'").fetchone()[0]
    estimates.write(db, [{**FLAG, "pattern_id": pid}], version=1, run="SYNTHETIC-test")
    r = PgRepo(db, embedder=HashEmbedder())
    r._corroborate = lambda text, label: {"status": "verified", "agree": 2, "summary": f"stub agrees on {label}"}  # no paid calls
    monkeypatch.setattr(PgRepo, "_key_terms", staticmethod(lambda text: {"ok": True, "backend": "stub", "parties": [], "dates": [], "amounts": []}))
    classified = []

    class Enc:
        def classify(self, text, labels=None):
            classified.append(text)
            return {"label": "Cap On Liability", "score": 0.9, "backend": "stub"}

    r._encoder = Enc()
    r.classified = classified
    return r


def count_matches(monkeypatch):
    seen = Counter()
    real = patterns.match

    def counting(conn, vec, *args, **kwargs):
        seen[np.asarray(vec, dtype=np.float32).tobytes()] += 1
        return real(conn, vec, *args, **kwargs)

    monkeypatch.setattr(patterns, "match", counting)
    return seen


def test_analyze_runs_one_pattern_query_and_one_type_call_per_clause(repo, monkeypatch):
    seen = count_matches(monkeypatch)
    text = f"1. Lunch. {CAFETERIA}\n2. Cap. {CAP_TEXT}\n3. Short\n4. Cap again. {CAP_TEXT} This sentence makes the clause distinct."
    result = repo.analyze(text)
    assert [c["matched"] for c in result["clauses"]] == [False, True, False, True]
    assert seen and max(seen.values()) <= 1, f"a clause vector was matched more than once: {sorted(seen.values())}"
    per_text = Counter(repo.classified)
    assert per_text and max(per_text.values()) <= 1, per_text
    assert not any(CAFETERIA in t for t in repo.classified)  # below the floor for every family: no type call at all


def test_a_nulled_type_does_not_trigger_a_second_classification(repo, monkeypatch):
    """Jev rejects the type (unconfirmed): the type stays None and precedent search must not ask the encoder again."""
    repo._corroborate = lambda text, label: {"status": "divergent", "agree": 0, "summary": "both differ"}
    weak = "The total liability of the supplier shall not exceed the fees."
    seen = count_matches(monkeypatch)
    result = repo.analyze(weak)
    assert result["flagged_count"] == 0 and "the wording gave no strong match" in result["clauses"][0]["flag"]["message"]
    assert Counter(repo.classified)[weak] <= 1 and max(seen.values(), default=0) <= 1


def test_score_route_classifies_once(repo, monkeypatch):
    from fastapi.testclient import TestClient
    from api import main
    main._repo = repo
    r = TestClient(main.app).post("/score", json={"text": CAP_TEXT}).json()
    assert r["matched"] and r["retrieval_status"]["coverage"] in {"complete", "partial", "unavailable"}
    assert Counter(repo.classified)[CAP_TEXT] == 1
