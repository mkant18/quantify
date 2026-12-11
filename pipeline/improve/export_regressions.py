"""Export human detector feedback into an independent production regression store.

This reads ``defect_feedback`` rows (``false_positive``, ``missed_defect``, ``wrong_span``) and writes validated JSONL.
It deliberately refuses to touch ``docs/evidence/recursive-improvement/regressions.jsonl``: that file is the frozen
``dev-fast`` benchmark for Gate Rule 7, and production IDs must never contaminate it.
"""
from __future__ import annotations

import argparse
import json
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from pipeline import config

__all__ = ["DefectFeedbackRow", "FROZEN_REGRESSIONS", "export_defect_feedback", "main"]

_REPO_ROOT = Path(__file__).resolve().parents[2]
FROZEN_REGRESSIONS = _REPO_ROOT / "docs" / "evidence" / "recursive-improvement" / "regressions.jsonl"

_EXPORTED_VERDICTS = ("false_positive", "missed_defect", "wrong_span")
_COLUMNS = ("id", "run_id", "clause_instance_id", "rule_id", "verdict_before", "verdict_after", "reviewer", "notes",
            "created_at")


class DefectFeedbackRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    run_id: str | None = None
    clause_instance_id: int | None = None
    rule_id: str
    verdict_before: str
    verdict_after: Literal["accepted", "false_positive", "missed_defect", "wrong_span"]
    reviewer: str
    notes: str | None = None
    created_at: datetime


def _refuses(path: Path) -> bool:
    try:
        return Path(path).resolve() == FROZEN_REGRESSIONS.resolve()
    except OSError:
        return False


def export_defect_feedback(database_url: str, output_path: Path) -> dict:
    """Validate and export invalidating feedback rows to JSONL; returns ``{"exported": N, "output": ...}``."""
    output = Path(output_path)
    if _refuses(output):
        raise ValueError(
            "refusing to write production feedback to the frozen dev-fast regressions.jsonl "
            f"({FROZEN_REGRESSIONS}); choose docs/evidence/production-regressions/feedback-regressions.jsonl")

    import psycopg

    placeholders = ",".join(["%s"] * len(_EXPORTED_VERDICTS))
    sql = (f"SELECT {', '.join(_COLUMNS)} FROM defect_feedback "
           f"WHERE verdict_after IN ({placeholders}) ORDER BY id")
    with psycopg.connect(database_url) as conn:
        rows = conn.execute(sql, _EXPORTED_VERDICTS).fetchall()

    records = [DefectFeedbackRow(**dict(zip(_COLUMNS, row))).model_dump(mode="json") for row in rows]
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n" for record in records)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=output.parent, suffix=".tmp", delete=False) as handle:
        handle.write(payload)
        temporary = Path(handle.name)
    temporary.replace(output)
    return {"exported": len(records), "output": str(output)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True,
                        help="JSONL path (must not be docs/evidence/recursive-improvement/regressions.jsonl)")
    parser.add_argument("--database-url", default=config.DATABASE_URL,
                        help="Postgres DSN (defaults to DATABASE_URL)")
    args = parser.parse_args(argv)
    summary = export_defect_feedback(args.database_url, args.output)
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
