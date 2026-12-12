"""FJC Integrated Database: raw/fjc_idb/ -> dispute + outcome.
Preferred input: the CourtListener bulk copy raw/fjc_idb/fjc-integrated-database-*.csv.bz2, read with escapechar "\\" so
backslash-escaped quotes do not split rows (a plain read loses 2,683 contract rows and leaves D:nan / D: forums). Fallback:
raw/fjc_idb/contract_cases.parquet, the contract-only extract made by pipeline.ingest.sources.fjc_idb.
Columns (CourtListener names): docket_number, office, district_id, nature_of_suit, date_filed, date_terminated,
disposition, amount_received (thousands of dollars). Raw IDB names (DOCKET, DISTRICT, NOS, FILEDATE, TERMDATE, DISP, AMTREC) also work.
Docket key: "<office>-<docket_number>@<date_filed>", so a case re-opened under the same docket number is its own dispute."""
from collections import Counter

import pandas as pd

from pipeline import config
from pipeline.ingest.loaders.common import LoadResult, skip, upsert_dispute, upsert_source

SOURCE_KIND = "fjc_idb"
CSV_COLUMNS = ["office", "docket_number", "district_id", "nature_of_suit", "nature_of_offense", "date_filed", "date_terminated",
               "disposition", "amount_received"]
# IDB DISP codes: 13 settled, 12 voluntary dismissal, 4-9 judgments (default, consent, motion, verdict, trial)
MODES = {13: "settled", 12: "withdrawn", **{c: "judgment" for c in range(4, 10)}}


def read_csv_contract_cases(path) -> pd.DataFrame:
    """Civil contract cases of the full IDB file: a contract nature of suit and no nature_of_offense (criminal field)."""
    from pipeline.ingest.sources.courtlistener import CONTRACT_CODES

    frames = []
    for chunk in pd.read_csv(path, dtype=str, keep_default_na=False, usecols=CSV_COLUMNS, escapechar="\\", chunksize=500_000):
        keep = chunk["nature_of_suit"].str.strip().isin(CONTRACT_CODES) & chunk["nature_of_offense"].str.strip().eq("")
        frames.append(chunk[keep].drop(columns="nature_of_offense"))
    return pd.concat(frames, ignore_index=True)


def prepare(df: pd.DataFrame) -> tuple[pd.DataFrame, Counter]:
    """Build the docket key and drop rows that cannot become a dispute (no docket number, no district) and repeats of one key."""
    df = df.rename(columns=str.lower).rename(columns={"docket_number": "docket", "district_id": "district", "nature_of_suit": "nos",
                   "date_filed": "filedate", "date_terminated": "termdate", "disposition": "disp", "amount_received": "amtrec"})
    for c in ("filedate", "termdate"):  # vectorised: the real file has 1.26M rows
        df[c] = pd.to_datetime(df[c], errors="coerce").dt.date.astype(object).where(df[c].notna(), None) if c in df else None
    docket = df["docket"].fillna("").astype(str).str.strip()
    no_docket = docket.eq("")
    if "office" in df.columns:  # docket numbers repeat across offices of one district
        office = df["office"].fillna("").astype(str).str.strip()
        docket = (office + "-" + docket).where(office != "", docket)
    df["docket"] = docket + "@" + df["filedate"].map(lambda d: "" if d is None or pd.isna(d) else str(d))
    district = df["district"].fillna("").astype(str).str.strip() if "district" in df else pd.Series("", index=df.index)
    no_district = ~no_docket & district.str.lower().isin(["", "nan", "none"])
    repeat = _superseded(df, district, ~no_docket & ~no_district)
    rejected = Counter({"no_docket_number": int(no_docket.sum()), "no_district": int(no_district.sum()),
                        "duplicate_docket_key": int(repeat.sum())})
    return df[~(no_docket | no_district | repeat)], +rejected


def _superseded(df: pd.DataFrame, district: pd.Series, candidate: pd.Series) -> pd.Series:
    """Rows that repeat the (district, docket key) of a better snapshot: the latest date_terminated (open last), then a
    recorded disposition, then the largest amount_received; ties keep the earliest row of the file."""
    order = pd.DataFrame({"termdate": pd.to_datetime(df["termdate"], errors="coerce"),
                          "has_disp": pd.to_numeric(df.get("disp"), errors="coerce").notna(),
                          "amount": pd.to_numeric(df.get("amtrec"), errors="coerce"),
                          "position": range(len(df))}, index=df.index)[candidate]
    best = order.sort_values(["termdate", "has_disp", "amount", "position"], ascending=[False, False, False, True],
                             na_position="last")
    key = pd.Series(list(zip(district[best.index], df["docket"][best.index])), index=best.index)
    repeat = pd.Series(False, index=df.index)
    repeat[best.index] = key.duplicated().to_numpy()
    return repeat


def build_rows(df: pd.DataFrame) -> list[tuple[dict, dict]]:
    return rows_from(prepare(df)[0])


def rows_from(df: pd.DataFrame) -> list[tuple[dict, dict]]:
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


def load(conn) -> LoadResult:
    d = config.raw_dir("fjc_idb")
    csvs = sorted(d.glob("fjc-integrated-database-*.csv.bz2"))
    parquet = d / "contract_cases.parquet"
    if not csvs and not parquet.exists():
        return skip(SOURCE_KIND)
    raw = read_csv_contract_cases(csvs[-1]) if csvs else pd.read_parquet(parquet)
    cleaned, rejected = prepare(raw)
    sid = upsert_source(conn, SOURCE_KIND, "contract_cases.parquet", licence="US federal data; no licence stated",
                        reliability="amounts unchecked")
    rows = rows_from(cleaned)
    for dsp, o in rows:
        did = upsert_dispute(conn, sid, dsp["forum"], dsp["docket"], filed_date=dsp["filed_date"],
                             terminated_date=dsp["terminated_date"], nature_of_suit=dsp["nature_of_suit"])
        conn.execute(
            """INSERT INTO outcome (dispute_id, mode, amount, amount_status, currency, amount_date, basis)
               VALUES (%(did)s,%(mode)s,%(amount)s,%(amount_status)s,%(currency)s,%(amount_date)s,%(basis)s)
               ON CONFLICT (dispute_id, basis) DO UPDATE SET mode = EXCLUDED.mode, amount = EXCLUDED.amount,
                 amount_status = EXCLUDED.amount_status, currency = EXCLUDED.currency, amount_date = EXCLUDED.amount_date""",
            {**o, "did": did})
    return LoadResult.checked(SOURCE_KIND, len(raw), len(rows), rejected)
