"""INV-9: detector prompts and disambiguation must be schema-driven, never keyed on benchmark rule IDs.

Docstrings and comments may mention a rule by way of explanation; the forbidden thing is a rule ID embedded in an actual
code string literal (a prompt template, a lookup key, a disambiguation map), because that memorises the benchmark.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ("pipeline/defects.py", "pipeline/symbolic_verifiers.py", "pipeline/cross_clause.py")


def _docstring_nodes(tree: ast.AST) -> set[int]:
    nodes = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                nodes.add(id(body[0].value))
    return nodes


def _code_strings(tree: ast.AST) -> list[str]:
    """Every string literal that is not a module/class/function docstring."""
    docstrings = _docstring_nodes(tree)
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            out.append(node.value)
    return out


def test_defects_py_contains_zero_hardcoded_rule_ids():
    registry = json.loads((ROOT / "benchmarks" / "contracts" / "rules.json").read_text(encoding="utf-8-sig"))
    rule_ids = [rule["id"] for rule in registry["rules"]]
    assert len(rule_ids) >= 20 and len(set(rule_ids)) == len(rule_ids)

    offenders = {}
    for relative in SOURCES:
        tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
        strings = _code_strings(tree)
        hits = sorted(rule_id for rule_id in rule_ids if any(rule_id in text for text in strings))
        if hits:
            offenders[relative] = hits
    assert offenders == {}, f"schema-derived logic must not hardcode benchmark rule IDs: {offenders}"
