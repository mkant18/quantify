"""Apply pipeline/db/migrations/*.sql in filename order, once each (tracked in schema_migrations)."""
from pathlib import Path

from pipeline.db import connect

MIGRATIONS = Path(__file__).resolve().parents[1] / "db" / "migrations"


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


if __name__ == "__main__":
    with connect(register=False) as c:  # commits on clean exit
        print("applied:", migrate(c) or "nothing new")
