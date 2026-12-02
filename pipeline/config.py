"""Shared settings. Everything reads .env from the repo root; nothing here needs a key."""
import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(REPO_ROOT / ".env")
# transformers 5 otherwise fetches and runs compiled "hub kernels" (downloaded code) for some layers, e.g. Qwen3 rotary
os.environ.setdefault("USE_HUB_KERNELS", "NO")

DATA_DIR = Path(os.getenv("QUANTIFY_DATA_DIR") or REPO_ROOT / "data")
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
