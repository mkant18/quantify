"""FJC Integrated Database: raw/fjc_idb/contract_cases.parquet -> dispute + outcome.
Real file (CourtListener-style names): docket_number, office, district_id, nature_of_suit, date_filed, date_terminated,
disposition, amount_received (thousands of dollars). Raw IDB names (DOCKET, DISTRICT, NOS, FILEDATE, TERMDATE, DISP, AMTREC) also work."""
import pandas as pd

from pipeline import config
from pipeline.ingest.loaders.common import skip, upsert_source

# IDB DISP codes: 13 settled, 12 voluntary dismissal, 4-9 judgments (default, consent, motion, verdict, trial)
MODES = {13: "settled", 12: "withdrawn", **{c: "judgment" for c in range(4, 10)}}


def build_rows(df: pd.DataFrame) -> list[tuple[dict, dict]]:
    df = df.rename(columns=str.lower).rename(columns={"docket_number": "docket", "district_id": "district", "nature_of_suit": "nos",
                   "date_filed": "filedate", "date_terminated": "termdate", "disposition": "disp", "amount_received": "amtrec"})
    if "office" in df.columns:  # docket numbers repeat across offices of one district
        df["docket"] = df["office"].astype(str) + "-" + df["docket"].astype(str)
    for c in ("filedate", "termdate"):  # vectorised: the real file has 1.26M rows
        df[c] = pd.to_datetime(df[c], errors="coerce").dt.date.astype(object).where(df[c].notna(), None) if c in df else None
    disp = pd.to_numeric(df.get("disp"), errors="coerce")
    amt = pd.to_numeric(df.get("amtrec"), errors="coerce")
    out = []
    for docket, dist, nos, filed, term, dp, am in zip(df["docket"], df.get("district"), df.get("nos"), df["filedate"], df["termdate"], disp, amt):
        term = None if pd.isna(term) else term
        filed = None if pd.isna(filed) else filed
        # AMTREC 0 and missing look the same in the IDB, so zero is 'unknown', not 'non_monetary'
        has_amt = not pd.isna(am) and am > 0
        dispute = {"forum": f"D:{dist}", "docket": str(docket), "filed_date": filed, "terminated_date": term,
                   "nature_of_suit": None if nos is None or pd.isna(nos) else str(nos)}
        outcome = {"mode": "ongoing" if term is None else MODES.get(None if pd.isna(dp) else int(dp), "unknown"),
                   "amount": float(am) * 1000 if has_amt else None,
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
