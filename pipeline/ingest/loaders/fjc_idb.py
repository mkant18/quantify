"""FJC Integrated Database: raw/fjc_idb/contract_cases.parquet -> dispute + outcome.
IDB columns (any case): DOCKET, DISTRICT, NOS, FILEDATE, TERMDATE, DISP, AMTREC (thousands of dollars)."""
import pandas as pd

from pipeline import config
from pipeline.ingest.loaders.common import skip, upsert_source

# IDB DISP codes: 13 settled, 12 voluntary dismissal, 4-9 judgments (default, consent, motion, verdict, trial)
MODES = {13: "settled", 12: "withdrawn", **{c: "judgment" for c in range(4, 10)}}


def _date(v):
    d = pd.to_datetime(v, errors="coerce")
    return None if pd.isna(d) else d.date()


def build_rows(df: pd.DataFrame) -> list[tuple[dict, dict]]:
    df = df.rename(columns=str.lower)
    out = []
    for r in df.to_dict("records"):
        term = _date(r.get("termdate"))
        disp = pd.to_numeric(r.get("disp"), errors="coerce")
        # AMTREC 0 and missing look the same in the IDB, so zero is 'unknown', not 'non_monetary'
        amt = pd.to_numeric(r.get("amtrec"), errors="coerce")
        has_amt = not pd.isna(amt) and amt > 0
        nos = r.get("nos")
        dispute = {"forum": f"D:{r.get('district')}", "docket": str(r["docket"]), "filed_date": _date(r.get("filedate")),
                   "terminated_date": term, "nature_of_suit": None if pd.isna(nos) else str(nos)}
        outcome = {"mode": "ongoing" if term is None else MODES.get(None if pd.isna(disp) else int(disp), "unknown"),
                   "amount": float(amt) * 1000 if has_amt else None,
                   "amount_status": "disclosed" if has_amt else "unknown", "currency": "USD" if has_amt else None,
                   "amount_date": term if has_amt else None, "basis": "awarded"}
        out.append((dispute, outcome))
    return out


def load(conn) -> int:
    path = config.raw_dir("fjc_idb") / "contract_cases.parquet"
    if not path.exists():
        return skip("fjc_idb")
    sid = upsert_source(conn, "fjc_idb", "contract_cases.parquet", licence="US federal data; no licence stated",
                        reliability="amounts unchecked")
    rows = build_rows(pd.read_parquet(path))
    for d, o in rows:
        did = conn.execute(
            """INSERT INTO dispute (source_id, forum, docket, filed_date, terminated_date, nature_of_suit)
               VALUES (%(sid)s,%(forum)s,%(docket)s,%(filed_date)s,%(terminated_date)s,%(nature_of_suit)s)
               ON CONFLICT (forum, docket) DO UPDATE SET filed_date = EXCLUDED.filed_date,
                 terminated_date = EXCLUDED.terminated_date, nature_of_suit = EXCLUDED.nature_of_suit RETURNING id""",
            {**d, "sid": sid}).fetchone()[0]
        conn.execute(
            """INSERT INTO outcome (dispute_id, mode, amount, amount_status, currency, amount_date, basis)
               VALUES (%(did)s,%(mode)s,%(amount)s,%(amount_status)s,%(currency)s,%(amount_date)s,%(basis)s)
               ON CONFLICT (dispute_id, basis) DO UPDATE SET mode = EXCLUDED.mode, amount = EXCLUDED.amount,
                 amount_status = EXCLUDED.amount_status, currency = EXCLUDED.currency, amount_date = EXCLUDED.amount_date""",
            {**o, "did": did})
    return len(rows)
