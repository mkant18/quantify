"""Polite, resumable HTTP for every download script.

- One declared user agent, read from .env (EDGAR_USER_AGENT).
- Per-host rate limit (default 1 req/s; EDGAR scripts pass 10).
- robots.txt checked once per host.
- Files stream to <name>.part and are renamed when complete, so a rerun resumes or skips.
- A byte budget per source stops a script before it blows the size cap.
"""
from __future__ import annotations

import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from pipeline.config import EDGAR_USER_AGENT

PLACEHOLDER_AGENT = "contact@example.invalid"
_last_hit: dict[str, float] = {}
_robots: dict[str, urllib.robotparser.RobotFileParser] = {}


class BudgetExceeded(RuntimeError):
    pass


class Budget:
    """Tracks bytes written for one source; raises once the cap would be passed."""

    def __init__(self, max_bytes: int):
        self.max_bytes = max_bytes
        self.used = 0

    def spend(self, n: int) -> None:
        self.used += n
        if self.used > self.max_bytes:
            raise BudgetExceeded(f"byte budget {self.max_bytes:,} exceeded")


def require_real_agent() -> str:
    """For sources (EDGAR) that demand a real contact. Refuses the placeholder."""
    if PLACEHOLDER_AGENT in EDGAR_USER_AGENT:
        raise SystemExit("Set EDGAR_USER_AGENT in .env to 'Quantify-research <your contact email>' first.")
    return EDGAR_USER_AGENT


def _client() -> httpx.Client:
    return httpx.Client(headers={"User-Agent": EDGAR_USER_AGENT}, follow_redirects=True, timeout=60)


def allowed(url: str) -> bool:
    parts = urlsplit(url)
    host = f"{parts.scheme}://{parts.netloc}"
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = httpx.get(host + "/robots.txt", headers={"User-Agent": EDGAR_USER_AGENT}, timeout=30, follow_redirects=True)
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])
        except httpx.HTTPError:
            rp.parse([])
        _robots[host] = rp
    return _robots[host].can_fetch(EDGAR_USER_AGENT, url)


def _wait(url: str, per_second: float) -> None:
    host = urlsplit(url).netloc
    gap = 1.0 / per_second
    delta = time.monotonic() - _last_hit.get(host, 0.0)
    if delta < gap:
        time.sleep(gap - delta)
    _last_hit[host] = time.monotonic()


def get(url: str, per_second: float = 1.0, retries: int = 4, **kw) -> httpx.Response:
    """GET with robots check, rate limit and backoff on 429/5xx."""
    if not allowed(url):
        raise PermissionError(f"robots.txt disallows {url}")
    with _client() as c:
        for attempt in range(retries):
            _wait(url, per_second)
            r = c.get(url, **kw)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt * 5)
                continue
            r.raise_for_status()
            return r
    r.raise_for_status()
    return r


def download(url: str, dest: Path, per_second: float = 1.0, budget: Budget | None = None) -> Path:
    """Stream url to dest. Skips if dest exists; resumes a .part with a Range request."""
    if dest.exists():
        return dest
    if not allowed(url):
        raise PermissionError(f"robots.txt disallows {url}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    headers = {"Range": f"bytes={have}-"} if have else {}
    _wait(url, per_second)
    with _client() as c, c.stream("GET", url, headers=headers) as r:
        if r.status_code == 416:  # already complete
            part.rename(dest)
            return dest
        r.raise_for_status()
        mode = "ab" if have and r.status_code == 206 else "wb"
        with open(part, mode) as f:
            for chunk in r.iter_bytes(1 << 20):
                if budget:
                    budget.spend(len(chunk))
                f.write(chunk)
    part.rename(dest)
    return dest


def dir_size(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())
