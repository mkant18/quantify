"""After verify-specialist-models.mjs: assert the approved row is 'approved' in Postgres, then put it back to 'proposed'.
Run from the repo root: .venv/Scripts/python -m web.scripts.restore_review_row <id>   (or with PYTHONPATH=.)"""
import sys

import psycopg

from pipeline import config

rid = int(sys.argv[1])
with psycopg.connect(config.DATABASE_URL, autocommit=True) as c:
    row = c.execute("SELECT status FROM attribution WHERE id = %s", (rid,)).fetchone()
    assert row and row[0] == "approved", f"attribution {rid} status is {row}, expected approved"
    c.execute("UPDATE attribution SET status = 'proposed' WHERE id = %s", (rid,))
    print(f"attribution {rid}: was approved in Postgres; restored to proposed")
