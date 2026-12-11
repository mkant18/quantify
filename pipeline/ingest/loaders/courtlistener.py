"""CourtListener contract opinions -> source + one dispute per opinion.
Input: raw/courtlistener/opinions_parts/part-*.parquet (id, cluster_id, type, download_url, plain_text) and
contract_clusters.parquet (id, docket_id, case_name, date_filed, ...).
Row: forum "CL:unknown" (the sample has no court column), docket "opinion:<id>", filed_date from the cluster when
cluster_id joins, decision_text = plain_text (HTML stripped with bs4 if the text is markup).
Known data fault: the download's CSV was split on backslash-escaped quotes, so about a third of the stored rows
(71 of 214) are text fragments with a non-numeric id. Those are skipped; rows with a numeric id are loaded.
Most cluster_ids are also shifted, so only the few that join to a cluster get a date."""
import glob

import pandas as pd
from bs4 import BeautifulSoup

from pipeline import config
from pipeline.ingest.loaders.common import skip, upsert_source

LICENCE = "Public Domain Mark 1.0 (CourtListener bulk)"


def to_text(t: str) -> str:
    t = t.strip()
    return BeautifulSoup(t, "html.parser").get_text("\n").strip() if t.startswith("<") else t


def build_rows(ops: pd.DataFrame, clusters: pd.DataFrame | None, dockets: pd.DataFrame | None = None) -> list[dict]:
    dates = {} if clusters is None else dict(zip(clusters["id"].astype(str), clusters["date_filed"]))
    cluster_to_docket = {} if clusters is None or "docket_id" not in clusters.columns else dict(zip(clusters["id"].astype(str), clusters["docket_id"].astype(str)))
    docket_to_court = {} if dockets is None or "court_id" not in dockets.columns else dict(zip(dockets["id"].astype(str), dockets["court_id"].astype(str)))
    out = []
    for r in ops.to_dict("records"):
        oid, text = str(r.get("id") or ""), r.get("plain_text")
        if not oid.isdigit() or not isinstance(text, str) or not text.strip():
            continue
        cid = str(r.get("cluster_id") or "")
        did = cluster_to_docket.get(cid, "")
        court = docket_to_court.get(did) or "unknown"
        d = pd.to_datetime(dates.get(cid), errors="coerce")
        out.append({"forum": f"CL:{court}", "docket": f"opinion:{oid}", "filed_date": None if pd.isna(d) else d.date(),
                    "decision_text": to_text(text)})
    return out


def load(conn) -> int:
    d = config.raw_dir("courtlistener")
    files = sorted(glob.glob(str(d / "opinions_parts" / "part-*.parquet")))
    if not files:
        return skip("courtlistener")
    cp = d / "contract_clusters.parquet"
    dp = d / "contract_dockets.parquet"
    rows = build_rows(
        pd.concat(pd.read_parquet(f) for f in files),
        pd.read_parquet(cp) if cp.exists() else None,
        pd.read_parquet(dp) if dp.exists() else None,
    )
    sid = upsert_source(conn, "courtlistener", "courtlistener:bulk-opinions", licence=LICENCE)
    for r in rows:
        conn.execute(
            """INSERT INTO dispute (source_id, forum, docket, filed_date, decision_text) VALUES (%s,%s,%s,%s,%s)
               ON CONFLICT (forum, docket) DO UPDATE SET filed_date = EXCLUDED.filed_date, decision_text = EXCLUDED.decision_text""",
            (sid, r["forum"], r["docket"], r["filed_date"], r["decision_text"]))
    return len(rows)
