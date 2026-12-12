"""Offline tests for the rebuild orchestrator: snapshot diffing, idempotency verdict, old-attribution content-hash merge."""
from __future__ import annotations

import json
import sys
from types import SimpleNamespace

import pytest

from pipeline import rebuild_graph as rb


class Rows:
    def __init__(self, rows, rowcount=1):
        self.rows, self.rowcount = rows, rowcount

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


def test_snapshot_hashes_every_key_table_and_excludes_volatile_columns():
    seen = []

    class Conn:
        def execute(self, sql, params=None):
            seen.append(sql)
            return Rows([(3, "abc")])

    snap = rb.snapshot(Conn())
    assert set(snap) == set(rb.SNAPSHOT_TABLES)
    assert snap["source"] == {"rows": 3, "md5": "abc"}
    assert all("ORDER BY r" in sql for sql in seen)
    assert not any("computed_at" in e or "recorded_at" in e or "created_at" in e for e in rb.SNAPSHOT_TABLES.values())
    assert {"clause_instance", "dispute", "attribution", "pattern_denominator", "ingest_audit"} <= set(rb.SNAPSHOT_TABLES)


def test_diff_snapshots_reports_row_and_content_changes_only():
    a = {"x": {"rows": 1, "md5": "m"}, "y": {"rows": 2, "md5": "n"}, "z": {"rows": 3, "md5": "o"}}
    b = {"x": {"rows": 1, "md5": "m"}, "y": {"rows": 2, "md5": "CHANGED"}, "z": {"rows": 4, "md5": "o"}}
    diffs = rb.diff_snapshots(a, b)
    assert [d["table"] for d in diffs] == ["y", "z"]
    assert diffs[1]["rows_before"] == 3 and diffs[1]["rows_after"] == 4
    assert rb.diff_snapshots(a, a) == []
    assert rb.diff_snapshots(a, {**a, "extra": {"rows": 0, "md5": "e"}})[0]["table"] == "extra"


def test_attribution_content_hash_depends_on_every_field():
    base = ("asbca:A 1", "hash", "primary", "evidence")
    h = rb.attribution_content_hash(*base)
    assert h == rb.attribution_content_hash(*base)
    for i in range(4):
        changed = list(base)
        changed[i] += "x"
        assert rb.attribution_content_hash(*changed) != h
    assert rb.attribution_content_hash("ab", "c", "r", "e") != rb.attribution_content_hash("a", "bc", "r", "e")


def test_load_old_attributions_tolerates_missing_file(tmp_path):
    assert rb.load_old_attributions(tmp_path / "absent.json") == []
    path = tmp_path / "rows.json"
    path.write_text(json.dumps([{"attribution_id": 1}]), encoding="utf-8")
    assert rb.load_old_attributions(path) == [{"attribution_id": 1}]


DECISION = "x" * 5 + "Customer may terminate for convenience on thirty days notice." + "y" * 5


class MergeConn:
    """Scripted rebuilt graph: disputes by (kind, docket), clauses by text_hash, attributions already present."""

    def __init__(self, disputes, clauses, present=False):
        self.disputes, self.clauses, self.present = disputes, clauses, present
        self.inserted = []
        self.links_created = 0

    def execute(self, sql, params=None):
        if "FROM dispute d JOIN source" in sql:
            return Rows(self.disputes.get((params[0], params[1]), []))
        if "FROM clause_instance ci JOIN contract" in sql:
            return Rows(self.clauses.get(params[0], []))
        if "SELECT 1 FROM attribution" in sql:
            return Rows([(1,)] if self.present else [])
        if "INSERT INTO attribution" in sql:
            self.inserted.append(params)
            return Rows([], rowcount=1)
        if "dispute_contract" in sql:
            self.links_created += 1
        raise AssertionError(sql)


def old_row(**kw):
    row = {
        "attribution_id": 6, "dispute_ref": "asbca:ASBCA 1 [2019-05-08]", "forum": "ASBCA", "clause_text_hash": "h1",
        "clause_type": "Termination For Convenience", "role": "primary", "judge_type": "model",
        "evidence_text": DECISION[5:-5], "evidence_start": 5, "evidence_end": 5 + len(DECISION[5:-5]),
        "evidence_grade": "model_inferred", "status": "proposed", "created_by": "jev:jev-1.14.0", "confidence": 0.7,
    }
    return {**row, **kw}


def good_conn(**kw):
    return MergeConn({("asbca", "ASBCA 1 [2019-05-08]"): [(11, DECISION)]}, {"h1": [(21, "Termination For Convenience")]}, **kw)


def test_merge_inserts_matched_row_without_promoting_or_linking():
    conn = good_conn()
    report = rb.merge_old_attributions(conn, [old_row()])
    assert report["inserted"] == 1 and report["unmatched"] == []
    (params,) = conn.inserted
    assert params[0] == 11 and params[1] == 21
    assert params[-2:] == ("proposed", "model_inferred")
    assert conn.links_created == 0


def test_merge_is_idempotent_when_already_present_and_dedups_within_file():
    report = rb.merge_old_attributions(good_conn(present=True), [old_row()])
    assert report["inserted"] == 0 and report["already_present"] == 1
    conn = good_conn()
    report = rb.merge_old_attributions(conn, [old_row(), old_row(attribution_id=7)])
    assert report["input"] == 2 and report["duplicates_in_file"] == 1 and report["inserted"] == 1


@pytest.mark.parametrize("override, reason", [
    ({"dispute_ref": "asbca:OTHER"}, "dispute_not_found"),
    ({"dispute_ref": "nocolon"}, "malformed_dispute_ref"),
    ({"clause_text_hash": "nope"}, "clause_not_found"),
    ({"evidence_text": "different text", "evidence_end": 5 + len("different text")}, "evidence_span_mismatch"),
    ({"evidence_start": None}, "evidence_span_mismatch"),
])
def test_merge_reports_every_unmatched_row_with_a_reason(override, reason):
    conn = good_conn()
    report = rb.merge_old_attributions(conn, [old_row(**override)])
    assert report["inserted"] == 0 and conn.inserted == []
    assert [u["reason"] for u in report["unmatched"]] == [reason]
    assert report["unmatched"][0]["attribution_id"] == 6


def test_merge_reports_ambiguous_dispute_and_clause_and_narrows_by_clause_type():
    two_disputes = MergeConn({("asbca", "D"): [(1, DECISION), (2, DECISION)]}, {"h1": [(21, "T")]})
    assert rb.merge_old_attributions(two_disputes, [old_row(dispute_ref="asbca:D")])["unmatched"][0]["reason"] == "ambiguous_dispute"
    two_clauses = MergeConn({("asbca", "ASBCA 1 [2019-05-08]"): [(11, DECISION)]}, {"h1": [(21, "A"), (22, "B")]})
    assert rb.merge_old_attributions(two_clauses, [old_row(clause_type=None)])["unmatched"][0]["reason"] == "ambiguous_clause"
    narrowed = MergeConn({("asbca", "ASBCA 1 [2019-05-08]"): [(11, DECISION)]}, {"h1": [(21, "A"), (22, "Termination For Convenience")]})
    assert rb.merge_old_attributions(narrowed, [old_row()])["inserted"] == 1
    assert narrowed.inserted[0][1] == 22


@pytest.mark.parametrize("text", [" leading space", "(R4, tab 5 narrative"])
def test_merge_rejects_spans_that_fail_quote_hygiene(text):
    decision = "aa" + text + "bb"
    conn = MergeConn({("asbca", "ASBCA 1 [2019-05-08]"): [(11, decision)]}, {"h1": [(21, "Termination For Convenience")]})
    row = old_row(evidence_text=text, evidence_start=2, evidence_end=2 + len(text))
    assert rb.merge_old_attributions(conn, [row])["unmatched"][0]["reason"] == "fails_quote_hygiene"


class Ctx:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, *exc):
        return False


def patch_main(monkeypatch, *, runs, snaps, tmp_path):
    """Replace the DB and the pipeline stages; snaps is the sequence of snapshots main() will see."""
    monkeypatch.setattr("pipeline.db.connect", lambda *a, **k: Ctx(SimpleNamespace(commit=lambda: None)))
    stages = iter(runs)
    monkeypatch.setattr(rb, "run_once", lambda conn, args, run_id, embedder: next(stages))
    monkeypatch.setattr(rb.spend.Ledger, "postgres", classmethod(lambda cls, dsn: None))
    monkeypatch.setattr("pipeline.models.embed_gateway.GatewayEmbedder", lambda conn, cap_usd=None: SimpleNamespace(stats={}))
    snapshots = iter(snaps)
    monkeypatch.setattr(rb, "snapshot", lambda conn: next(snapshots))
    return tmp_path / "report.json"


def stage(paid_calls):
    return {"embedder_stats": {"paid_calls": paid_calls}}


SNAP = {"t": {"rows": 1, "md5": "a"}}


def test_check_idempotent_passes_with_no_diffs_and_no_paid_calls(monkeypatch, tmp_path):
    report = patch_main(monkeypatch, runs=[stage(5), stage(0)], snaps=[SNAP, SNAP, SNAP, SNAP], tmp_path=tmp_path)
    assert rb.main(["--check-idempotent", "--run-id", "r", "--report", str(report)]) == 0
    data = json.loads(report.read_text())
    assert data["pass"] is True and data["idempotency_diffs"] == [] and data["second_run_paid_calls"] == 0


def test_check_idempotent_fails_on_row_diff_or_paid_call(monkeypatch, tmp_path):
    changed = {"t": {"rows": 2, "md5": "b"}}
    report = patch_main(monkeypatch, runs=[stage(5), stage(0)], snaps=[SNAP, SNAP, changed], tmp_path=tmp_path)
    assert rb.main(["--check-idempotent", "--run-id", "r", "--report", str(report)]) == 1
    assert json.loads(report.read_text())["idempotency_diffs"][0]["table"] == "t"
    report = patch_main(monkeypatch, runs=[stage(5), stage(2)], snaps=[SNAP] * 4, tmp_path=tmp_path)
    assert rb.main(["--check-idempotent", "--run-id", "r", "--report", str(report)]) == 1
    assert json.loads(report.read_text())["second_run_paid_calls"] == 2


def test_dry_run_cost_delegates_to_embed_gateway_and_runs_no_pipeline(monkeypatch, capsys):
    monkeypatch.setattr("pipeline.db.connect", lambda *a, **k: Ctx(SimpleNamespace(commit=lambda: None)))
    monkeypatch.setattr("pipeline.ingest.migrate.migrate", lambda conn: [])
    estimate = {"clauses": 3, "uncached": 3, "tokens": 30, "usd": 0.0, "batches": 1, "cap_usd": 1.0, "under_cap": True}
    monkeypatch.setitem(sys.modules, "pipeline.models.embed_gateway", SimpleNamespace(dry_run_cost=lambda conn: estimate))
    monkeypatch.setattr(rb, "run_once", lambda *a, **k: pytest.fail("dry-run-cost must not run the pipeline"))
    assert rb.main(["--dry-run-cost"]) == 0
    assert json.loads(capsys.readouterr().out) == estimate
    monkeypatch.setitem(sys.modules, "pipeline.models.embed_gateway", SimpleNamespace(dry_run_cost=lambda conn: {**estimate, "under_cap": False}))
    assert rb.main(["--dry-run-cost"]) == 1


def test_every_pass_runs_inside_one_spend_run_with_a_fresh_capped_embedder_per_pass(monkeypatch, tmp_path):
    seen, built = [], []
    monkeypatch.setattr("pipeline.db.connect", lambda *a, **k: Ctx(SimpleNamespace(commit=lambda: None)))
    monkeypatch.setattr(rb.spend.Ledger, "postgres", classmethod(lambda cls, dsn: "ledger"))
    monkeypatch.setattr("pipeline.models.embed_gateway.GatewayEmbedder",
                        lambda conn, cap_usd=None: built.append(cap_usd) or SimpleNamespace(stats={"paid_calls": 0}))

    def run_once(conn, args, run_id, embedder):
        seen.append((rb.spend._RUN.get(), embedder))
        return stage(0)

    monkeypatch.setattr(rb, "run_once", run_once)
    monkeypatch.setattr(rb, "snapshot", lambda conn: SNAP)
    assert rb.main(["--check-idempotent", "--cap-usd", "2.5", "--run-id", "r", "--report", str(tmp_path / "r.json")]) == 0
    assert built == [2.5, 2.5] and len(seen) == 2
    assert all(run is not None and run.ledger == "ledger" for run, _ in seen)
    assert seen[0][1] is not seen[1][1]
