"""Schema drift: every index the migrations declare must exist once they are recorded as applied."""
from __future__ import annotations

import pytest

from pipeline.ingest import migrate as m
from pipeline.tests.test_core import db  # noqa: F401


def test_declared_indexes_parse_every_create_index_form():
    names = m.declared_indexes()
    assert "attribution_idempotent_idx" in names  # CREATE UNIQUE INDEX
    assert "clause_instance_embed_model_idx" in names  # CREATE INDEX IF NOT EXISTS


@pytest.mark.postgres
def test_missing_indexes_is_empty_after_migrate_and_reports_a_dropped_one(db):  # noqa: F811
    assert m.missing_indexes(db) == []
    db.execute("DROP INDEX attribution_idempotent_idx")  # resolves to the scratch schema, first on the search_path
    assert m.missing_indexes(db) == ["attribution_idempotent_idx"]
