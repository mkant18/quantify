"""Dispute-to-clause proposals: verbatim evidence windows, System One judgement, rows in the review queue."""
from pipeline.link import patterns, propose
from pipeline.tests.test_core import db  # noqa: F401
from pipeline.tests.test_patterns import CAP, UNCAPPED, HashEmbedder

DECISION = ("The Board considered the appeal. " * 5 + "The contract provided that in no event shall liability exceed the fees paid "
            "in the prior twelve months, and the government argued the cap barred recovery. " + "Costs were discussed at length. " * 5)


def test_windows_are_verbatim_and_cover_the_text():
    ws = propose.windows(DECISION, size=120, stride=80)
    assert all(DECISION[s:e] == t for s, e, t in ws)
    assert ws[0][0] == 0 and ws[-1][1] == len(DECISION)


class FakeClient:
    name = "fake:1"

    def __init__(self, p):
        self.p, self.calls = p, []

    def ask(self, state, questions):
        self.calls.append((state, questions))
        return {"turns_on": {"type": "noul", "noul": self.p},
                "role": {"type": "choice", "choice": "primary", "confidence": 0.9, "probabilities": {"primary": 0.9}}}


def _setup(db, kind="courtlistener", forum="CAP:2d Cir."):
    sid = db.execute("INSERT INTO source (kind, ref) VALUES ('cuad','t') RETURNING id").fetchone()[0]
    cid = db.execute("INSERT INTO contract (source_id, external_id) VALUES (%s,'c1') RETURNING id", (sid,)).fetchone()[0]
    for i, t in enumerate(CAP + UNCAPPED):
        db.execute("INSERT INTO clause_instance (contract_id, position, text, text_hash, clause_type) VALUES (%s,%s,%s,%s,%s)",
                   (cid, i, t, str(i), "Cap On Liability" if i < 3 else "Uncapped Liability"))
    patterns.build(db, HashEmbedder(), ["Cap On Liability", "Uncapped Liability"], threshold=0.5, version=1, min_size=2)
    # A commercial (CUAD) pattern may only link to a commercial dispute: see provenance_bridge.domain_of.
    bs = db.execute("INSERT INTO source (kind, ref) VALUES (%s,'x') RETURNING id", (kind,)).fetchone()[0]
    return db.execute("INSERT INTO dispute (source_id, forum, docket, decision_text) VALUES (%s,%s,'1',%s) RETURNING id",
                      (bs, forum, DECISION)).fetchone()[0]


def test_propose_writes_verbatim_model_attributions(db):  # noqa: F811
    did = _setup(db)
    n = propose.propose(db, FakeClient(0.8), HashEmbedder(), [did], version=1, top=1, min_sim=0.3, size=200, stride=100)
    rows = db.execute("SELECT clause_instance_id, role, judge_type, evidence_text, evidence_start, evidence_end, confidence, "
                      "created_by, status FROM attribution").fetchall()
    assert n == 1 and len(rows) == 1
    cl, role, judge, ev, s, e, conf, by, status = rows[0]
    assert role == "primary" and judge == "model" and by == "fake:1" and status == "proposed" and abs(conf - 0.8) < 1e-6
    assert DECISION[s:e] == ev and "liability exceed" in ev
    assert db.execute("SELECT clause_type FROM clause_instance WHERE id = %s", (cl,)).fetchone()[0] == "Cap On Liability"


def test_propose_skips_low_probability_links(db):  # noqa: F811
    did = _setup(db)
    assert propose.propose(db, FakeClient(0.1), HashEmbedder(), [did], version=1, top=1, min_sim=0.3, size=200, stride=100) == 0
    assert db.execute("SELECT count(*) FROM attribution").fetchone()[0] == 0


def test_propose_never_links_commercial_patterns_to_federal_procurement_disputes(db):  # noqa: F811
    did = _setup(db, kind="asbca", forum="ASBCA")
    assert propose.propose(db, FakeClient(0.8), HashEmbedder(), [did], version=1, top=1, min_sim=0.3, size=200, stride=100) == 0
    assert db.execute("SELECT count(*) FROM attribution").fetchone()[0] == 0
