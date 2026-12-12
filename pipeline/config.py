"""Shared settings. Everything reads .env from the repo root; nothing here needs a key."""
import logging
import os
import re
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(REPO_ROOT / ".env")
# transformers 5 otherwise fetches and runs compiled "hub kernels" (downloaded code) for some layers, e.g. Qwen3 rotary
os.environ.setdefault("USE_HUB_KERNELS", "NO")

_WINDOWS_DRIVE = re.compile(r"^[A-Za-z]:[\\/]")


def resolve_data_dir(value: str | None, *, repo_root: Path, is_posix: bool) -> Path:
    """QUANTIFY_DATA_DIR as a usable path. A Windows drive path on POSIX is not one: fall back to repo_root/data
    when it holds raw/, else fail loudly instead of silently reading an empty repo-relative folder."""
    if not value:
        return repo_root / "data"
    if is_posix and _WINDOWS_DRIVE.match(value):
        fallback = repo_root / "data"
        if not (fallback / "raw").is_dir():
            raise RuntimeError(
                f"QUANTIFY_DATA_DIR={value!r} is a Windows path on a POSIX system and {fallback / 'raw'} does not exist; "
                "set QUANTIFY_DATA_DIR to the real data directory"
            )
        logging.getLogger(__name__).warning(
            "QUANTIFY_DATA_DIR=%r is a Windows path on a POSIX system; using %s", value, fallback
        )
        return fallback
    return Path(value)


DATA_DIR = resolve_data_dir(os.getenv("QUANTIFY_DATA_DIR"), repo_root=REPO_ROOT, is_posix=os.name == "posix")
RAW_DIR = DATA_DIR / "raw"
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://quantify:quantify@localhost:5432/quantify")
EDGAR_USER_AGENT = os.getenv("EDGAR_USER_AGENT", "Quantify-research contact@example.invalid")


def raw_dir(source: str) -> Path:
    """data/raw/<source>/, created on first use."""
    p = RAW_DIR / source
    p.mkdir(parents=True, exist_ok=True)
    return p


def key(name: str) -> str | None:
    """An API key from .env, or None so callers can skip that backend."""
    return os.getenv(name) or None
