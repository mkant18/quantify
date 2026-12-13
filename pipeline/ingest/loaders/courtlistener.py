"""CourtListener contract opinions -> source + one dispute per opinion.
Input: raw/courtlistener/opinions_parts/part-*.parquet (id, cluster_id, type, download_url, plain_text), plus when present
contract_clusters.parquet (id, docket_id, date_filed, ...) and contract_dockets.parquet (id, court_id, docket_number, date_filed).
Row: forum "CL:<court_id>", docket "opinion:<id>". The court comes from the opinion's cluster -> docket join; where that does
not resolve, the circuit host of download_url ("www.ca10.uscourts.gov" -> ca10, "www.cafc.uscourts.gov" -> cafc) stands in, and
only a row with neither gets "CL:unknown". filed_date is the cluster's date_filed, else the docket's. The docket number goes to
dispute.docket_aliases. decision_text = plain_text (HTML stripped with bs4 if the text is markup).
Rejected: rows with a non-numeric id (the download's CSV was split on backslash-escaped quotes, so some rows are text
fragments), rows with no text, and repeats of one opinion id."""
import glob
import re
from collections import Counter

import pandas as pd
from bs4 import BeautifulSoup

from pipeline import config
from pipeline.ingest.loaders.common import LoadResult, skip, upsert_dispute, upsert_source

SOURCE_KIND = "courtlistener"
LICENCE = "Public Domain Mark 1.0 (CourtListener bulk)"
CIRCUIT_HOST = re.compile(r"^https?://(?:[\w-]+\.)*(ca\d{1,2}|cadc|cafc)\.uscourts\.gov(?:[:/]|$)", re.I)


def to_text(t: str) -> str:
    t = t.strip()
    return BeautifulSoup(t, "html.parser").get_text("\n").strip() if t.startswith("<") else t


def circuit_hint(download_url) -> str | None:
    m = CIRCUIT_HOST.match(download_url) if isinstance(download_url, str) else None
    return m.group(1).lower() if m else None


def _key(value) -> str:
    """Join key of a bulk id column: 100, 100.0 (a float column holding NaNs) and "100" are the same id."""
    return "" if pd.isna(value) else str(int(value)) if isinstance(value, (int, float)) else str(value).strip()


def _lookup(df: pd.DataFrame | None, column: str) -> dict:
    """id -> column of a bulk table, empty when the table or the column is absent."""
    if df is None or column not in df.columns:
        return {}
    return {k: v for k, v in zip(map(_key, df["id"]), df[column]) if not pd.isna(v) and str(v).strip()}


def build_rows(ops: pd.DataFrame, clusters: pd.DataFrame | None, dockets: pd.DataFrame | None = None) -> tuple[list[dict], Counter]:
    cluster_date, cluster_docket = _lookup(clusters, "date_filed"), _lookup(clusters, "docket_id")
    docket_court, docket_number, docket_date = (_lookup(dockets, c) for c in ("court_id", "docket_number", "date_filed"))
    out, rejected, seen = [], Counter(), set()
    for r in ops.to_dict("records"):
        oid, text = str(r.get("id") or ""), r.get("plain_text")
        if not oid.isdigit():
            rejected["non_numeric_id"] += 1
        elif not isinstance(text, str) or not text.strip():
            rejected["empty_text"] += 1
        elif oid in seen:
            rejected["duplicate_opinion_id"] += 1
        else:
            seen.add(oid)
            cid = _key(r.get("cluster_id"))
            did = _key(cluster_docket.get(cid))
            court = docket_court.get(did) or circuit_hint(r.get("download_url")) or "unknown"
            d = pd.to_datetime(cluster_date.get(cid) or docket_date.get(did), errors="coerce")
            number = docket_number.get(did)
            out.append({"forum": f"CL:{court}", "docket": f"opinion:{oid}", "filed_date": None if pd.isna(d) else d.date(),
                        "docket_aliases": [number] if number else [], "decision_text": to_text(text)})
    return out, rejected


def load(conn) -> LoadResult:
    d = config.raw_dir("courtlistener")
    files = sorted(glob.glob(str(d / "opinions_parts" / "part-*.parquet")))
    if not files:
        return skip(SOURCE_KIND)
    cp = d / "contract_clusters.parquet"
    dp = d / "contract_dockets.parquet"
    ops = pd.concat(pd.read_parquet(f) for f in files)
    rows, rejected = build_rows(
        ops,
        pd.read_parquet(cp) if cp.exists() else None,
        pd.read_parquet(dp) if dp.exists() else None,
    )
    sid = upsert_source(conn, SOURCE_KIND, "courtlistener:bulk-opinions", licence=LICENCE)
    for r in rows:
        upsert_dispute(conn, sid, r["forum"], r["docket"], filed_date=r["filed_date"], decision_text=r["decision_text"],
                       docket_aliases=r["docket_aliases"])
    return LoadResult.checked(SOURCE_KIND, len(ops), len(rows), rejected)
