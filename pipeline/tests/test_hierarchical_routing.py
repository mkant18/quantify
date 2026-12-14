"""Phase 4 Track A — Stage-0.5 clause-graph scope screener (Master Spec §2.2 + §3 Phase 4).

Zero network, zero cost, deterministic. Nothing here calls a provider: routing is exercised directly through
`DefectDetector.route_rules`, and the val split is read only through the tune shards of the corpus manifest.
The holdout shards and `holdout-access.jsonl` are never opened or written (INV-7).

Invariants under test
---------------------
INV-1  `model_state()` is unchanged by routing; the clause graph never enters it.
INV-3  Every Stage-0.5 skip is `insufficient_context` (never `absent`), and `assert_sound` passes.
INV-7  Only tune-split shards and the stress fixtures are read.
INV-9  Covered by test_no_rule_id_overfitting.py; this file adds no rule IDs to pipeline/defects.py.

Honest scope of the zero-loss proof
-----------------------------------
The production threshold (`GRAPH_SCREEN_MIN_PARTS = 6`) never activates on the 300 val documents, which have 1 to 4
clause paragraphs each. The val result at production settings is therefore vacuous and is reported as such. Forcing
the screener on (threshold 1) drops a small, pinned set of gold-present pairs that have no family vocabulary of
their own (confidentiality_ip brief rules). The pinned test records that residual exactly; any new loss fails it.
"""
from __future__ import annotations

import copy
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

from pipeline import symbolic_verifiers
from pipeline.defects import (FAMILY_PATTERNS, FAMILY_SKIP_REASON, ROUTER_FAMILY_SKIP_STATUS, DefectDetector, assert_sound,
                              family_skip_keys, model_state)
from pipeline.eval import stress
from pipeline.eval.common import ROOT, clauses, digest, load_rows, read_json
from pipeline.extract.parse import parse

REPO = Path(__file__).resolve().parents[2]
SPLITS = REPO / "docs" / "evidence" / "recursive-improvement" / "splits.json"
SCREEN_REASON = "Clause outside rule's graph-closed subject-matter scope; not assessed."
BRIEF = "Provider must cap its aggregate liability at twelve months of spend."
# Pinned residual: gold-present pairs that Stage-0.5 drops when forced on for every val document (threshold 1).
# Each is a confidentiality_ip brief rule on a clause whose text carries no confidentiality or IP vocabulary.
KNOWN_FORCED_RESIDUAL = {
    ("A-h12T-001", "CONF_IP_RIGHTS_MISMATCH", "c2"),
    ("A-h12T-003", "CONF_IP_RIGHTS_MISMATCH", "c2"),
    ("A-h12T-013", "CONF_IP_RIGHTS_MISMATCH", "c2"),
}


def _detector(threshold: int | None = None) -> DefectDetector:
    det = DefectDetector(client=None)
    if threshold is not None:
        det.GRAPH_SCREEN_MIN_PARTS = threshold
    return det


def _doc(text: str, brief: str = BRIEF, jurisdiction: str = "NY", facts: dict | None = None) -> dict:
    return {"text": text, "client_side": "Acme Corp", "brief": brief, "jurisdiction": jurisdiction, "facts": facts or {}}


def _screened_skips(findings: list[dict]) -> set[tuple[str, str]]:
    return {(f["rule_id"], f["clause_id"]) for f in findings if f["reason"] == SCREEN_REASON}


def _rule(det: DefectDetector, rule_id: str) -> dict:
    return next(r for r in det.rules if r["id"] == rule_id)


# A long contract (18 paragraphs) with a definition (c1), a cross-reference from a termination clause to a liability
# cap buried in c18 (c2 -> c18), an operative payment clause that uses the defined term (c5), and a precedence
# clause (c6). The neutral paragraphs carry no termination, payment, or liability vocabulary.
LONG_TEXT = "\n\n".join([
    '1. Definitions. "Deliverables" means the work product listed in each order.',
    "2. Termination. Subject to Section 18, Customer may terminate this agreement on 30 days' written notice.",
    "3. Services. Provider performs the services described in each order with reasonable skill.",
    "4. Delivery. Provider shall deliver the Deliverables to Customer within fourteen days of each order.",
    "5. Payment. Customer shall pay the amounts for the Deliverables within thirty days of receipt.",
    "6. Precedence. In the event of conflict, this agreement controls over every order.",
    "7. Records. Each party keeps accurate records of work performed under this agreement.",
    "8. Personnel. Provider assigns suitably qualified staff to perform the services.",
    "9. Security. Provider maintains reasonable administrative and technical safeguards.",
    "10. Audit. Customer may review Provider records once in each calendar year.",
    "11. Reporting. Provider reports progress against each order at monthly intervals.",
    "12. Acceptance. Customer tests each Deliverable and confirms acceptance in writing.",
    "13. Support. Provider answers operational questions during business hours.",
    "14. Subcontracting. Provider remains responsible for any subcontractor it engages.",
    "15. Insurance. Provider maintains commercially reasonable general liability coverage.",
    "16. Governing law. This agreement is governed by the laws of the State of New York.",
    "17. Notices. Notices are given to the addresses listed in each order.",
    "18. Limitation of liability. Provider's aggregate liability is capped at twelve months of charges paid.",
])


def _long_parts() -> list[dict]:
    parts = clauses(LONG_TEXT)
    assert len(parts) == 18
    return parts


# --- Stage-0.5 mechanics on a synthetic long contract ------------------------------------------------------------------

def test_short_contracts_keep_direct_stage0_routing_with_no_screening():
    det = _detector()
    text = "\n\n".join(f"{i}. Termination. Either party may terminate on notice." for i in range(1, 6))
    parts = clauses(text)
    assert len(parts) == 5 < DefectDetector.GRAPH_SCREEN_MIN_PARTS
    findings, routed = det.route_rules(_doc(text), parts)
    assert not _screened_skips(findings)
    unscreened_findings, unscreened_routed = _detector(threshold=10**6).route_rules(_doc(text), parts)
    assert (findings, routed) == (unscreened_findings, unscreened_routed)


def test_cross_reference_preserves_buried_liability_cap_in_scope():
    det = _detector()
    parts = _long_parts()
    graph = symbolic_verifiers.build_clause_graph(parts)
    assert any(e.source_id == "c2" and e.target_id == "c18" and e.kind == "cross_ref" for e in graph.edges)
    termination = _rule(det, "TERM_NOTICE_MISMATCH")
    seeds = {p["id"] for p in parts if any(FAMILY_PATTERNS[f].search(p["text"]) for f in termination["families"])}
    assert "c18" not in seeds, "the cap must reach scope through the cross-reference, not by matching itself"
    scope = DefectDetector._graph_scope(termination, parts, graph, BRIEF)
    assert "c18" in scope and "c2" in scope
    findings, routed = det.route_rules(_doc(LONG_TEXT), parts)
    routed_pairs = {(r["id"], p["id"]) for r, p in routed}
    assert ("TERM_NOTICE_MISMATCH", "c18") in routed_pairs
    assert ("TERM_NOTICE_MISMATCH", "c18") not in _screened_skips(findings)


def test_definition_clause_stays_in_scope_for_a_rule_that_only_uses_the_defined_term():
    det = _detector()
    parts = _long_parts()
    graph = symbolic_verifiers.build_clause_graph(parts)
    payment = _rule(det, "PAYMENT_BASE_MISMATCH")
    seeds = {p["id"] for p in parts if any(FAMILY_PATTERNS[f].search(p["text"]) for f in payment["families"])}
    assert "c5" in seeds and "c1" not in seeds
    assert any(e.source_id == "c5" and e.target_id == "c1" and e.kind == "definition" for e in graph.edges)
    assert "c1" in DefectDetector._graph_scope(payment, parts, graph, BRIEF)
    _, routed = det.route_rules(_doc(LONG_TEXT), parts)
    assert ("PAYMENT_BASE_MISMATCH", "c1") in {(r["id"], p["id"]) for r, p in routed}


def test_precedence_clause_stays_in_scope_even_without_family_vocabulary():
    det = _detector()
    parts = _long_parts()
    graph = symbolic_verifiers.build_clause_graph(parts)
    assert "c6" in graph.precedence_clauses
    payment = _rule(det, "PAYMENT_BASE_MISMATCH")
    assert not any(FAMILY_PATTERNS[f].search(next(p for p in parts if p["id"] == "c6")["text"]) for f in payment["families"])
    assert "c6" in DefectDetector._graph_scope(payment, parts, graph, BRIEF)


def test_omission_rule_fails_open_when_brief_names_the_family_but_no_clause_does():
    det = _detector()
    text = "\n\n".join(f"{i}. Services. Provider performs service item {i} with reasonable skill." for i in range(1, 8))
    parts = clauses(text)
    assert len(parts) == 7 >= DefectDetector.GRAPH_SCREEN_MIN_PARTS
    brief = "Provider must include a termination for convenience right with at least sixty days notice."
    findings, routed = det.route_rules(_doc(text, brief=brief), parts)
    omission = {p["id"] for r, p in routed if r["id"] == "TERM_NOTICE_MISMATCH"}
    assert omission == {p["id"] for p in parts}, "an omission rule must keep every paragraph in scope"
    assert not any(f["rule_id"] == "TERM_NOTICE_MISMATCH" for f in findings)


def test_no_omission_fail_open_without_brief_mention_skips_under_stage0_not_absent():
    det = _detector()
    text = "\n\n".join(f"{i}. Services. Provider performs service item {i} with reasonable skill." for i in range(1, 8))
    parts = clauses(text)
    findings, routed = det.route_rules(_doc(text), parts)
    assert not any(r["id"] == "TERM_NOTICE_MISMATCH" for r, _ in routed)
    rule_findings = [f for f in findings if f["rule_id"] == "TERM_NOTICE_MISMATCH"]
    assert len(rule_findings) == len(parts)
    assert {f["status"] for f in rule_findings} == {ROUTER_FAMILY_SKIP_STATUS}  # defects-2.7: the family gate skip reads absent


def test_every_stage05_skip_is_insufficient_context_never_absent_and_assert_sound_passes():
    det = _detector(threshold=1)
    parts = _long_parts()
    text = LONG_TEXT
    doc = _doc(text)
    findings, routed = det.route_rules(doc, parts)
    skips = [f for f in findings if f["reason"] == SCREEN_REASON]
    assert skips, "the forced screener must skip at least one pair on this contract"
    assert {f["status"] for f in skips} == {"insufficient_context"}
    assert all(f["probability"] is None and f["evidence"] == [] for f in skips)
    assert not any(f["status"] == "absent" and f["reason"] != FAMILY_SKIP_REASON for f in findings)
    routed_findings = [
        {**det._base_item(r, p, doc["jurisdiction"]), "status": "insufficient_context", "probability": None,
         "reason": "routed in this offline check; no model answer"}
        for r, p in routed
    ]
    assert_sound(findings + routed_findings, family_skip_keys(findings), det.rules, parts, text)


def test_model_state_is_byte_identical_and_routing_never_mutates_it():
    det = _detector(threshold=1)
    parts = _long_parts()
    doc = _doc(LONG_TEXT)
    authorities = [a for a in det.authorities["authorities"] if a.get("jurisdiction") == doc["jurisdiction"]]
    before = model_state(doc, parts, authorities)
    digest_before = digest(before)
    parts_before = copy.deepcopy(parts)
    det.route_rules(doc, parts)
    after = model_state(doc, parts, authorities)
    assert digest(after) == digest_before
    assert parts == parts_before
    assert set(after) == set(doc) | {"clauses", "authorities"}
    assert all(set(c) == {"id", "start", "end", "text"} for c in after["clauses"])
    assert not {"graph", "scope", "closure", "symbolic_checks", "fenced_text"} & set(after)


# --- Offline verification on the 300 val documents (tune shards only; holdout never opened) ----------------------------

def _val_documents() -> tuple[dict[str, dict], dict[str, dict]]:
    val = set(read_json(SPLITS)["ids"]["val"])
    inputs = {r["id"]: r for r in load_rows(ROOT, "inputs", split="tune") if r["id"] in val}
    gold = {r["id"]: r for r in load_rows(ROOT, "gold", split="tune") if r["id"] in val}
    assert len(val) == 300 and set(inputs) == val == set(gold)
    return inputs, gold


def _gold_present(gold_row: dict) -> set[tuple[str, str]]:
    return {(label["rule_id"], label["clause_id"]) for label in gold_row["labels"] if label["status"] == "present"}


def _val_route(det: DefectDetector, row: dict) -> tuple[list[dict], list[tuple[dict, dict]], list[dict]]:
    doc = {key: row.get(key, "") for key in ("text", "client_side", "brief", "jurisdiction", "facts")}
    doc["facts"] = doc["facts"] or {}
    parts = clauses(doc["text"])
    findings, routed = det.route_rules(doc, parts)
    return findings, routed, parts


def test_val_300_gold_present_pairs_are_never_skipped_at_production_threshold():
    inputs, gold = _val_documents()
    det = _detector()
    checked = skipped = screened_docs = 0
    for did, row in inputs.items():
        findings, _, parts = _val_route(det, row)
        screened_docs += len(parts) >= DefectDetector.GRAPH_SCREEN_MIN_PARTS
        present = _gold_present(gold[did])
        checked += len(present)
        skipped += len(present & _screened_skips(findings))
    assert checked == 295
    assert skipped == 0
    # The production threshold never activates on val, so the zero above is vacuous; say so in the test itself.
    assert screened_docs == 0


def test_val_300_forced_screener_residual_is_exactly_the_pinned_gold_pairs():
    inputs, gold = _val_documents()
    det = _detector(threshold=1)
    checked = 0
    lost: set[tuple[str, str, str]] = set()
    for did, row in inputs.items():
        findings, routed, parts = _val_route(det, row)
        present = _gold_present(gold[did])
        checked += len(present)
        lost |= {(did, rid, cid) for rid, cid in present & _screened_skips(findings)}
        doc = {key: row.get(key, "") for key in ("text", "client_side", "brief", "jurisdiction", "facts")}
        doc["facts"] = doc["facts"] or {}
        routed_findings = [
            {**det._base_item(r, p, doc["jurisdiction"]), "status": "insufficient_context", "probability": None, "reason": "routed"}
            for r, p in routed
        ]
        assert_sound(findings + routed_findings, family_skip_keys(findings), det.rules, parts, doc["text"])
        assert {f["status"] for f in findings if f["reason"] == SCREEN_REASON} <= {"insufficient_context"}
    assert checked == 295
    assert lost == KNOWN_FORCED_RESIDUAL


# --- Stress fixtures (no per-clause gold; proxies and soundness only) ----------------------------------------------------

def _stress_document(row: dict) -> str:
    path = stress.fixture_path(stress.STRESS_ROOT, row)
    if row["format"] in stress.TEXT_FORMATS:
        return path.read_bytes().decode("utf-8")
    return "\n\n".join(part["text"] for part in parse(path))


@pytest.mark.parametrize("threshold", [None, 1], ids=["production", "forced"])
def test_all_stress_fixtures_route_soundly_and_keep_every_expected_defect_rule(threshold):
    manifest = stress.load_manifest()
    rows = manifest["fixtures"]
    assert len(rows) == 43
    det = _detector(threshold)
    rule_ids = {r["id"] for r in det.rules}
    skipped_total = 0
    for row in rows:
        assert set(row["expected_defects"]) <= rule_ids
        text = _stress_document(row)
        parts = clauses(text)
        assert parts, row["id"]
        doc = {"text": text, "client_side": row["client_side"], "brief": row["brief"],
               "jurisdiction": row["jurisdiction"], "facts": {}}
        findings, routed = det.route_rules(doc, parts)
        skips = [f for f in findings if f["reason"] == SCREEN_REASON]
        skipped_total += len(skips)
        assert {f["status"] for f in skips} <= {"insufficient_context"}, row["id"]
        routed_findings = [
            {**det._base_item(r, p, doc["jurisdiction"]), "status": "insufficient_context", "probability": None, "reason": "routed"}
            for r, p in routed
        ]
        assert_sound(findings + routed_findings, family_skip_keys(findings), det.rules, parts, text)
        kept = {r["id"] for r, _ in routed}
        for expected in row["expected_defects"]:
            assert expected in kept, f"{row['id']} would erase every paragraph of expected rule {expected}"
    if threshold is None:
        assert skipped_total > 0, "production screening should be live on the long stress contracts"
    else:
        assert skipped_total >= 3000