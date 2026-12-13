"""CourtListener bulk opinions, keyword-filtered, then the clusters for those opinions.

Licence (read at source, wiki.free.law bulk-data page): "Our bulk data files are free of
known copyright restrictions." and the Public Domain Mark 1.0.

Stage 1 (opinions): stream-decompress the 2026-09-30 opinions CSV from the start with one
ranged GET. Keep only opinions whose plain_text contains a contract-dispute keyword. Write
them in chunks (opinions_parts/part-NNNNN.parquet) and a checkpoint. Stop at --target kept
opinions or --max-gb compressed bytes, whichever comes first.
Resume: a bz2 stream cannot be entered mid-file, so a rerun re-reads from byte 0, skips ids
already in opinions_parts/, and carries on. Re-read bytes count against --max-gb again.

Stage 2 (clusters): download the opinion-clusters bulk file (resumable, to _bulk/), read it once,
keep rows whose id is a kept opinion's cluster_id, and write contract_clusters.parquet.

Stage 3 (dockets): download the dockets bulk file the same way and keep rows whose id is the
docket_id of a kept cluster, writing contract_dockets.parquet (court_id, docket_number,
date_filed). The bulk downloads are deleted once their parquet is written.

--full drops the keyword filter and the --target stop; --max-gb still bounds the run.

  uv run python -I -m pipeline.ingest.sources.courtlistener --dry-run
  uv run python -I -m pipeline.ingest.sources.courtlistener --stage clusters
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
from pipeline.ingest.base import SourceManifestSpec

SOURCE = "courtlistener"
MANIFEST_SPEC = SourceManifestSpec(
    source_id=SOURCE,
    folder=SOURCE,
    licence_excerpt="Our bulk data files are free of known copyright restrictions (CourtListener bulk-data page); Public Domain Mark 1.0.",
    licence_url="https://www.courtlistener.com/help/api/bulk-data/",
    accessed_date="2026-12-11",
    commercial_status="pass",
    byte_budget_bytes=13 << 30,
    streamable=True,
    has_verbatim_clauses=False,
)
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


def _records(chunks, family: str, budget: fetch.Budget):
    """Yield dicts (KEEP fields only) from compressed byte chunks of a bz2 CSV."""
    text = io.TextIOWrapper(io.BufferedReader(_BzStream(chunks, budget)), encoding="utf-8", errors="replace", newline="")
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


def stream_records(url: str, family: str, budget: fetch.Budget, max_bytes: int | None):
    """Yield dicts (KEEP fields only) from the start of a bz2 CSV. Close the generator to stop."""
    if not fetch.allowed(url):
        raise PermissionError(f"robots.txt disallows {url}")
    headers = {"Range": f"bytes=0-{max_bytes - 1}"} if max_bytes else {}
    fetch._wait(url, PER_SECOND)
    with httpx.Client(headers={"User-Agent": config.EDGAR_USER_AGENT}, timeout=120, follow_redirects=True) as c:
        with c.stream("GET", url, headers=headers) as r:
            r.raise_for_status()
            yield from _records(r.iter_bytes(1 << 20), family, budget)


def file_records(path: Path, family: str):
    """Yield dicts (KEEP fields only) from a downloaded bz2 CSV on disk."""
    with open(path, "rb") as f:
        yield from _records(iter(lambda: f.read(1 << 20), b""), family, fetch.Budget(path.stat().st_size))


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


def download_bulk(url: str, out: Path) -> Path:
    """Resumable download of one bulk file into out/_bulk/ (a rerun continues the .part file)."""
    return fetch.download(url, out / "_bulk" / url.rsplit("/", 1)[1], per_second=PER_SECOND)


def stored_cluster_ids(out: Path) -> set[str]:
    parts = sorted((out / "opinions_parts").glob("part-*.parquet"))
    return {c for p in parts for c in pd.read_parquet(p, columns=["cluster_id"])["cluster_id"].astype(str) if c.isdigit()}


def _filter_to_parquet(path: Path, family: str, wanted: set[str], key: str, dest: Path) -> int:
    """One pass over a downloaded bulk file; keep rows whose `key` field is in wanted."""
    keep = []
    for rec in file_records(path, family):
        if rec[key] in wanted:
            keep.append(rec)
            if len(keep) == len(wanted):
                break
    tmp = dest.with_name(dest.name + ".part")
    pd.DataFrame(keep, columns=KEEP[family]).to_parquet(tmp, index=False)
    tmp.rename(dest)
    path.unlink()
    print(f"{family}: kept {len(keep)} of {len(wanted)} wanted -> {dest.name}", flush=True)
    return len(keep)


def pull_clusters(url: str, out: Path) -> int:
    """Stage 2. Keep the cluster rows of every stored opinion."""
    wanted = stored_cluster_ids(out)
    return _filter_to_parquet(download_bulk(url, out), "opinion-clusters", wanted, "id", out / "contract_clusters.parquet")


def pull_dockets(url: str, out: Path) -> int:
    """Stage 3. Keep the docket rows of every kept cluster."""
    clusters = pd.read_parquet(out / "contract_clusters.parquet", columns=["docket_id"])
    wanted = {d for d in clusters["docket_id"].astype(str) if d.isdigit()}
    return _filter_to_parquet(download_bulk(url, out), "dockets", wanted, "id", out / "contract_dockets.parquet")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=["all", "opinions", "clusters", "dockets"], default="all",
                    help="all runs stage 1 only when no opinions are stored yet, then stages 2 and 3")
    ap.add_argument("--target", type=int, default=3000, help="stop stage 1 at this many kept opinions")
    ap.add_argument("--max-gb", type=float, default=4.5, help="compressed-byte cap for stage 1 (this run)")
    ap.add_argument("--full", action="store_true", help="keep every opinion (no keyword filter, no target)")
    ap.add_argument("--dry-run", action="store_true", help="list the files and the plan; download nothing")
    args = ap.parse_args(argv)

    files = {fam: latest(fam) for fam in ("opinions", "opinion-clusters", "dockets")}
    urls = {fam: f"{BUCKET}/{key}" for fam, (key, _) in files.items()}
    for fam, (_, size) in files.items():
        print(f"{fam}: {urls[fam]}  {size:,} bytes", flush=True)
    if args.dry_run:
        print(f"stage 1: keywords {KEYWORDS}; stop at {args.target} kept or {args.max_gb} GB")
        print("stage 2: one pass over the clusters file; stage 3: one pass over the dockets file")
        return 0

    out = config.raw_dir(SOURCE)
    if args.stage == "opinions" or (args.stage == "all" and not stored_cluster_ids(out)):
        pull_opinions(urls["opinions"], out, args.target, int(args.max_gb * GB), args.full)
    if args.stage in ("all", "clusters") and not (out / "contract_clusters.parquet").exists():
        pull_clusters(urls["opinion-clusters"], out)
    if args.stage in ("all", "dockets") and not (out / "contract_dockets.parquet").exists():
        pull_dockets(urls["dockets"], out)
    print(f"wrote {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
