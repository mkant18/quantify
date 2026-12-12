"""Apply pipeline/db/migrations/*.sql in filename order, once each (tracked in schema_migrations)."""
import re
from pathlib import Path

from pipeline.db import connect

MIGRATIONS = Path(__file__).resolve().parents[1] / "db" / "migrations"
_CREATE_INDEX = re.compile(r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE)


def migrate(conn) -> list[str]:
    """Does not commit; the caller does (tests roll back)."""
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
    done = {r[0] for r in conn.execute("SELECT name FROM schema_migrations")}
    applied = []
    for f in sorted(MIGRATIONS.glob("*.sql")):
        if f.name not in done:
            conn.execute(f.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (f.name,))
            applied.append(f.name)
    return applied


def declared_indexes() -> set[str]:
    """Every index name a migration creates."""
    return {n for f in MIGRATIONS.glob("*.sql") for n in _CREATE_INDEX.findall(f.read_text(encoding="utf-8"))}


def missing_indexes(conn) -> list[str]:
    """Declared indexes absent from the current schema: drift after the migrations were recorded (an index dropped by
    hand or by a test that committed), which migrate() cannot see because it only runs unrecorded files."""
    present = {r[0] for r in conn.execute("SELECT indexname FROM pg_indexes WHERE schemaname = current_schema()")}
    return sorted(declared_indexes() - present)


if __name__ == "__main__":
    with connect(register=False) as c:  # commits on clean exit
        print("applied:", migrate(c) or "nothing new")
