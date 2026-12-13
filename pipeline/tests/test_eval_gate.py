"""Gate tests. Fixtures are built at run time from dev-fast gold only (never val or holdout gold)."""
import json
import subprocess
import sys

import pytest

from pipeline.eval import gate
from pipeline.eval.common import ROOT, clauses, digest, read_json, read_jsonl
from pipeline.link.clause_gold import load_clause_gold, score_clause_links

SPLITS = read_json(gate.EVIDENCE / "splits.json")
CASES, _ = gate.select(ROOT, SPLITS["ids"]["dev-fast"])
GOLD = read_jsonl(gate.EVIDENCE / "dev-fast-gold.jsonl")
TEXT = {c["id"]: c["text"] for c in CASES}
PASS = {str(n): {"status": "pass"} for n in gate.EXTERNAL}
OK = {"status": "pass"}
# identical baseline and candidate clause counts: rule 15 passes without any clause-level change
CLAUSE_GOLD = load_clause_gold()
CLAUSE = {side: score_clause_links(CLAUSE_GOLD, []) for side in ("baseline", "candidate")}


def prediction(gold_row, flag_everything=False):
    spans = {p["id"]: {"start": p["start"], "end": p["end"]} for p in clauses(TEXT[gold_row["id"]])}
    findings = []
    for label in gold_row["labels"]:
        status = "present" if flag_everything else label["status"]
        findings.append({"rule_id": label["rule_id"], "clause_id": label["clause_id"], "status": status,
                         "probability": {"present": .9, "absent": .1}.get(status),
                         "evidence": label["evidence"] or [spans[label["clause_id"]]],
                         "authority_ids": label.get("authority_ids", [])})
    return {"id": gold_row["id"], "input_sha256": gold_row["input_sha256"], "rule_version": "x", "status": "completed",
            "threshold": .5, "fingerprint": "fixture", "prompt_version": "fixture", "backend": "fixture", "findings": findings}


PERFECT = [prediction(g) for g in GOLD]
FLAG_ALL = [prediction(g, flag_everything=True) for g in GOLD]
# degraded baseline: every third case answers nothing
DEGRADED = [{**p, "findings": []} if i % 3 == 0 else p for i, p in enumerate(PERFECT)]


def failed(base, cand, **kw):
    result = gate.judge(CASES, GOLD, base, cand, rule_version="x",
                        **{"external": PASS, "freeze": OK, "clause_gold": CLAUSE, **kw})
    return result["pass"], {int(n) for n, r in result["rules"].items() if r["status"] == "fail"}


def test_identical_runs_fail_rules_1_and_2_only():
    assert failed(PERFECT, PERFECT) == (False, {1, 2})


def test_flag_everything_fails_the_no_regression_rules():
    assert failed(PERFECT, FLAG_ALL) == (False, {1, 2, 3, 4, 6})


def test_gold_against_degraded_baseline_passes():
    assert failed(DEGRADED, PERFECT) == (True, set())


def test_small_rise_fails_rule_2_and_noise_raises_the_bar():
    one_worse = [{**PERFECT[0], "findings": []}] + PERFECT[1:]
    assert 2 in failed(one_worse, PERFECT)[1]  # one case in 150 is under 2 points
    assert 2 in failed(DEGRADED, PERFECT, thresholds={"noise": .5})[1]


def test_missing_external_check_or_freeze_fails():
    result = gate.judge(CASES, GOLD, DEGRADED, PERFECT, rule_version="x", clause_gold=CLAUSE,
                        external={**PASS, "13": {"status": "not applicable"}, "8": None})
    assert {n for n, r in result["rules"].items() if r["status"] == "fail"} == {"8", "14"}
    assert 9 in failed(DEGRADED, PERFECT, external={**PASS, "9": {"status": "not applicable"}})[1]


def test_judge_without_clause_counts_fails_rule_15():
    result = gate.judge(CASES, GOLD, PERFECT, PERFECT, rule_version="x", external=PASS, freeze=OK, clause_gold=None)
    assert result["pass"] is False
    assert result["rules"]["15"]["status"] == "fail"
    assert result["rules"]["15"]["reason"] == "no clause-level counts given"
    assert failed(PERFECT, PERFECT, clause_gold=None) == (False, {1, 2, 15})


def test_regression_list_needs_a_dev_run_and_exact_cases():
    ids = [GOLD[0]["id"], GOLD[1]["id"]]
    assert 7 in failed(DEGRADED, PERFECT, regressions=ids)[1]
    assert failed(DEGRADED, PERFECT, regressions=ids, dev=(CASES, GOLD, PERFECT)) == (True, set())
    assert 7 in failed(DEGRADED, PERFECT, regressions=ids, dev=(CASES, GOLD, DEGRADED))[1]  # case 0 answers nothing


def test_split_is_whole_scenarios_and_dev_gold_matches_the_shards():
    owner = {i: name for name, ids in SPLITS["ids"].items() for i in ids}
    cases = gate.load_rows(ROOT, "inputs", split="tune")
    assert len(owner) == len(cases) == sum(map(len, SPLITS["ids"].values()))
    by_scenario = {}
    for c in cases:
        assert by_scenario.setdefault(c["scenario_id"], owner[c["id"]]) == owner[c["id"]]
    assert gate.cut_splits(cases) == SPLITS["ids"]
    assert digest(GOLD) == SPLITS["dev_fast_gold_sha256"] == digest(gate.dev_gold(ROOT, SPLITS["ids"]["dev-fast"]))
    assert min(SPLITS["counts"]["dev-fast"].values()) >= 10


def test_bootstrap_resamples_scenarios():
    cases = [{"id": f"{s}{i}", "scenario_id": s} for s in "ab" for i in range(3)]
    same = {c["id"]: 1 for c in cases}
    assert gate.paired_bootstrap(cases, same, same) == 0
    assert gate.paired_bootstrap(cases, {i: 0 for i in same}, same) == 1


@pytest.fixture
def repo(tmp_path):
    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", "-c",
                               "commit.gpgsign=false", *args], check=True, capture_output=True, text=True).stdout.strip()

    def commit(files):
        for path, text in files.items():
            (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / path).write_text(text)
        git("add", "-A")
        git("commit", "-qm", "c")
        return git("rev-parse", "HEAD")

    git("init", "-q")
    base = commit({**{f"{tree}/f": "1" for tree in gate.FROZEN_TREES}, "pipeline/defects.py": "1",
                   "pipeline/tests/test_old.py": "1", "api/main.py": "1"})
    return tmp_path, base, commit


def test_freeze_allows_only_the_detector_and_new_tests(repo):
    path, base, commit = repo
    good = commit({"pipeline/defects.py": "2", "pipeline/tests/test_new.py": "1"})
    assert gate.freeze_checks(base, good, repo=path, holdout_access_grew=False)["status"] == "pass"
    assert gate.freeze_checks(base, good, repo=path)["failures"] == ["holdout access not checked"]
    assert gate.freeze_checks(base, good, repo=path, dev_gold_ok=False, holdout_access_grew=False)["status"] == "fail"
    assert gate.freeze_checks(base, good, repo=path, holdout_access_grew=True)["status"] == "fail"
    bad = commit({"benchmarks/contracts/f": "2", "pipeline/eval/f": "2", "pipeline/tests/test_old.py": "2", "api/main.py": "2"})
    failures = gate.freeze_checks(base, bad, repo=path)["failures"]
    assert {"benchmarks/contracts differs", "pipeline/eval differs", "existing test changed: pipeline/tests/test_old.py",
            "outside the allow-list: api/main.py"} <= set(failures)


def test_judge_command_end_to_end(tmp_path, monkeypatch, capsys):
    # dev-fast stands in for val, so no val gold is read
    registry = read_json(ROOT / "rules.json")
    stamp = {"rule_version": registry["version"],
             "rule_hash": digest({"rules": registry, "authorities": read_json(ROOT / "authorities.json")})}
    (tmp_path / "splits.json").write_text(json.dumps({**SPLITS, "ids": {**SPLITS["ids"], "val": SPLITS["ids"]["dev-fast"]}}))
    (tmp_path / "dev-fast-gold.jsonl").write_bytes((gate.EVIDENCE / "dev-fast-gold.jsonl").read_bytes())
    (tmp_path / "external.json").write_text(json.dumps(PASS))
    (tmp_path / "clause.json").write_text(json.dumps(CLAUSE))
    for name, rows in (("base", DEGRADED), ("cand", PERFECT)):
        (tmp_path / f"{name}.jsonl").write_text("".join(json.dumps({**r, **stamp}) + chr(10) for r in rows))
    monkeypatch.setattr(sys, "argv", ["gate", "judge", "--evidence", str(tmp_path), "--baseline-commit", "HEAD",
                                      "--candidate-commit", "HEAD", "--baseline-predictions", str(tmp_path / "base.jsonl"),
                                      "--candidate-predictions", str(tmp_path / "cand.jsonl"),
                                      "--external", str(tmp_path / "external.json"), "--output", str(tmp_path / "gate.json"),
                                      "--clause-counts", str(tmp_path / "clause.json"),
                                      "--cache", str(tmp_path), "--holdout-access-rows", "0"])
    assert gate.main() == 0 and json.loads(capsys.readouterr().out) == {"pass": True, "failed": []}
    assert read_json(tmp_path / "gate.json")["rules"]["14"]["status"] == "pass"
