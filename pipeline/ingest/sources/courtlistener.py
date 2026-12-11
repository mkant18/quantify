"""CourtListener bulk opinions, keyword-filtered, then the clusters for those opinions.

Licence (read at source, wiki.free.law bulk-data page): "Our bulk data files are free of
known copyright restrictions." and the Public Domain Mark 1.0.

Stage 1 (opinions): stream-decompress the 2026-09-30 opinions CSV from the start with one
ranged GET. Keep only opinions whose plain_text contains a contract-dispute keyword. Write
them in chunks (opinions_parts/part-NNNNN.parquet) and a checkpoint. Stop at --target kept
opinions or --max-gb compressed bytes, whichever comes first.
Resume: a bz2 stream cannot be entered mid-file, so a rerun re-reads from byte 0, skips ids
already in opinions_parts/, and carries on. Re-read bytes count against --max-gb again.

Stage 2 (clusters): stream the opinion-clusters CSV once, keep rows whose id is a kept
opinion's cluster_id, and write contract_clusters.parquet. The dockets file is not touched.

--full drops the keyword filter and the --target stop; --max-gb still bounds the run.

  .venv/Scripts/python.exe -I -m pipeline.ingest.sources.courtlistener --dry-run
  nohup .venv/Scripts/python.exe -I -m pipeline.ingest.sources.courtlistener > pull.log 2>&1 &
"""
from __future__ import annotations

import argparse
import bz2
import csv
import io
import json
import re
import sys
from pathlib import Path

import httpx
import pandas as pd

from pipeline import config
from pipeline.ingest import fetch

SOURCE = "courtlistener"
BUCKET = "https://com-courtlistener-storage.s3-us-west-2.amazonaws.com"
# JS 44 civil cover sheet, CONTRACT column (not the IDB codebook; see docs/setup/manifest-ws1.md).
CONTRACT_CODES = {"110", "120", "130", "140", "150", "151", "152", "153", "160", "190", "195", "196"}
KEYWORDS = (
    "breach of contract",
    "breach of the agreement",
    "liquidated damages",
    "limitation of liability",
    "indemnif",
    "termination for convenience",
    "best efforts",
    "commercially reasonable efforts",
    "material adverse effect",
    "non-compete",
    "change of control",
)
KEEP = {
    "opinions": ["id", "cluster_id", "type", "download_url", "plain_text"],
    "opinion-clusters": ["id", "docket_id", "case_name", "date_filed", "precedential_status"],
    "dockets": ["id", "court_id", "docket_number", "case_name", "date_filed"],
}
CHUNK_ROWS = 200
PER_SECOND = 1.0
csv.field_size_limit(sys.maxsize)  # opinion text runs far past the 128 KB default
GB = 1 << 30


def list_keys(prefix: str) -> list[tuple[str, int]]:
    """All (key, size) under prefix, via S3 ListObjectsV2, following continuation tokens.

    Regex, not an XML parser: the listing is trusted but the stdlib parser is XXE-prone and
    defusedxml is not a project dependency.
    """
    out: list[tuple[str, int]] = []
    token = None
    while True:
        params = {"list-type": "2", "prefix": prefix}
        if token:
            params["continuation-token"] = token
        body = fetch.get(BUCKET + "/", params=params, per_second=PER_SECOND).text
        out += [(k, int(s)) for k, s in re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", body)]
        if "<IsTruncated>true</IsTruncated>" not in body:
            return out
        token = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", body).group(1)


def latest(family: str) -> tuple[str, int]:
    """Newest dated file for a family, e.g. opinions-2026-09-30.csv.bz2."""
    pat = re.compile(rf"bulk-data/{family}-\d{{4}}-\d{{2}}-\d{{2}}\.csv\.bz2$")
    keys = [k for k in list_keys(f"bulk-data/{family}-") if pat.search(k[0])]
    if not keys:
        raise SystemExit(f"no {family} bulk file found")
    return max(keys)


class _BzStream(io.RawIOBase):
    """Raw bytes from a ranged HTTP body, bz2-decompressed (multi-stream aware)."""

    def __init__(self, chunks, budget: fetch.Budget):
        self._chunks, self._budget = chunks, budget
        self._dec, self._buf, self._pos = bz2.BZ2Decompressor(), bytearray(), 0

    def readable(self) -> bool:
        return True

    def readinto(self, b) -> int:
        # Offset, not del: deleting from the front of a multi-MB bytearray per read is quadratic.
        while self._pos >= len(self._buf):
            chunk = next(self._chunks, None)
            if chunk is None:
                return 0
            self._budget.spend(len(chunk))
            self._buf, self._pos = bytearray(), 0
            data = chunk
            while data:
                self._buf += self._dec.decompress(data)
                if self._dec.eof:
                    data, self._dec = self._dec.unused_data, bz2.BZ2Decompressor()
                else:
                    data = b""
        n = min(len(b), len(self._buf) - self._pos)
        b[:n] = self._buf[self._pos:self._pos + n]
        self._pos += n
        return n


def stream_records(url: str, family: str, budget: fetch.Budget, max_bytes: int | None):
    """Yield dicts (KEEP fields only) from the start of a bz2 CSV. Close the generator to stop."""
    if not fetch.allowed(url):
        raise PermissionError(f"robots.txt disallows {url}")
    headers = {"Range": f"bytes=0-{max_bytes - 1}"} if max_bytes else {}
    fetch._wait(url, PER_SECOND)
    with httpx.Client(headers={"User-Agent": config.EDGAR_USER_AGENT}, timeout=120, follow_redirects=True) as c:
        with c.stream("GET", url, headers=headers) as r:
            r.raise_for_status()
            text = io.TextIOWrapper(io.BufferedReader(_BzStream(r.iter_bytes(1 << 20), budget)),
                                    encoding="utf-8", errors="replace", newline="")
            rows = csv.reader(text, escapechar="\\")
            try:
                header = next(rows)
            except StopIteration:
                return
            idx = {name: i for i, name in enumerate(header)}
            want = [f for f in KEEP[family] if f in idx]
            missing = [f for f in KEEP[family] if f not in idx]
            if missing:
                print(f"{family}: columns not in this file: {missing}", file=sys.stderr, flush=True)
            try:
                for row in rows:
                    if len(row) == len(header):
                        rec = {f: row[idx[f]] for f in want}
                        if "id" in rec and not str(rec["id"]).isdigit():
                            continue
                        yield rec
            except csv.Error as e:  # record cut off by the byte cap; anything else must not pass silently
                print(f"{family}: stopped at a truncated record ({type(e).__name__})", file=sys.stderr, flush=True)


def is_match(text: str) -> bool:
    low = (text or "").lower()
    return any(k in low for k in KEYWORDS)


def _load_checkpoint(parts: Path) -> tuple[set[str], int]:
    """Ids already written, and the number of part files."""
    files = sorted(parts.glob("part-*.parquet"))
    ids: set[str] = set()
    for p in files:
        ids |= set(pd.read_parquet(p, columns=["id"])["id"].astype(str))
    return ids, len(files)


def _write_part(buf: list[dict], parts: Path, n: int) -> None:
    tmp = parts / f"part-{n:05d}.parquet.part"
    pd.DataFrame(buf, columns=KEEP["opinions"]).to_parquet(tmp, index=False)
    tmp.rename(parts / f"part-{n:05d}.parquet")


def pull_opinions(url: str, out: Path, target: int, max_bytes: int, full: bool) -> set[str]:
    """Stage 1. Returns the cluster_ids of every opinion stored (new and previously stored)."""
    parts = out / "opinions_parts"
    parts.mkdir(parents=True, exist_ok=True)
    done, n_parts = _load_checkpoint(parts)
    print(f"opinions: {len(done)} already stored in {n_parts} part files", flush=True)
    budget = fetch.Budget(max_bytes)
    buf: list[dict] = []
    scanned = 0
    cluster_ids = set()
    last_report = 0
    for rec in stream_records(url, "opinions", budget, max_bytes):
        scanned += 1
        if budget.used - last_report >= 100 << 20:  # progress even when matches are rare
            last_report = budget.used
            print(f"opinions: kept {len(done)}, scanned {scanned}, compressed bytes {budget.used:,}", flush=True)
        if rec["id"] in done:
            cluster_ids.add(rec.get("cluster_id", ""))
            continue
        if not full and not is_match(rec.get("plain_text", "")):
            continue
        buf.append(rec)
        cluster_ids.add(rec.get("cluster_id", ""))
        done.add(rec["id"])
        reached = not full and len(done) >= target
        if len(buf) >= CHUNK_ROWS or reached:
            _write_part(buf, parts, n_parts)
            n_parts += 1
            buf = []
            print(f"opinions: kept {len(done)}, scanned {scanned}, compressed bytes {budget.used:,}", flush=True)
            if reached:
                break
    if buf:
        _write_part(buf, parts, n_parts)
    print(f"opinions: done, kept {len(done)}, scanned {scanned}, compressed bytes {budget.used:,}", flush=True)
    return cluster_ids


def pull_clusters(url: str, cluster_ids: set[str], out: Path, max_bytes: int) -> int:
    """Stage 2. One pass over the clusters file; keep rows whose id is in cluster_ids."""
    cluster_ids = {c for c in cluster_ids if c}
    budget = fetch.Budget(max_bytes)
    keep = []
    for rec in stream_records(url, "opinion-clusters", budget, None):
        if rec["id"] in cluster_ids:
            keep.append(rec)
            if len(keep) == len(cluster_ids):
                break
    tmp = out / "contract_clusters.parquet.part"
    pd.DataFrame(keep, columns=KEEP["opinion-clusters"]).to_parquet(tmp, index=False)
    tmp.rename(out / "contract_clusters.parquet")
    print(f"clusters: kept {len(keep)} of {len(cluster_ids)} wanted, compressed bytes {budget.used:,}", flush=True)
    return len(keep)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", type=int, default=3000, help="stop stage 1 at this many kept opinions")
    ap.add_argument("--max-gb", type=float, default=4.5, help="compressed-byte cap for stage 1 (this run)")
    ap.add_argument("--clusters-max-gb", type=float, default=2.6, help="compressed-byte cap for stage 2")
    ap.add_argument("--full", action="store_true", help="keep every opinion (no keyword filter, no target)")
    ap.add_argument("--dry-run", action="store_true", help="list the files and the plan; download nothing")
    args = ap.parse_args(argv)

    op_key, op_size = latest("opinions")
    cl_key, cl_size = latest("opinion-clusters")
    op_url, cl_url = f"{BUCKET}/{op_key}", f"{BUCKET}/{cl_key}"
    print(f"opinions: {op_url}  {op_size:,} bytes", flush=True)
    print(f"opinion-clusters: {cl_url}  {cl_size:,} bytes", flush=True)
    if args.dry_run:
        print(f"stage 1: keywords {KEYWORDS}; stop at {args.target} kept or {args.max_gb} GB")
        print(f"stage 2: one pass over clusters, cap {args.clusters_max_gb} GB")
        return 0

    out = config.raw_dir(SOURCE)
    cl_out = out / "contract_clusters.parquet"
    if cl_out.exists() and not args.full:
        print(f"already written: {cl_out}", flush=True)
        return 0
    cluster_ids = pull_opinions(op_url, out, args.target, int(args.max_gb * GB), args.full)
    pull_clusters(cl_url, cluster_ids, out, int(args.clusters_max_gb * GB))
    print(f"wrote {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
