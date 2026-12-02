"""Quantify demo API. Starts without a DB (in-memory SYNTHETIC seed); uses Postgres when DATABASE_URL connects."""
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .repo import get_repo

app = FastAPI(title="Quantify demo API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "https://localhost:3000"],
                   allow_methods=["*"], allow_headers=["*"])
_repo = None


def repo():
    global _repo
    _repo = _repo or get_repo()
    return _repo


def current_user():
    # TODO(Entra ID): validate the bearer token; demo accepts everyone.
    return "demo-user"


# shortcut: replace with pipeline.models.embed once WS4 lands (keyword match, first pattern of the type)
_KEYWORDS = {"efforts": ("best efforts", "reasonable efforts", "reasonable endeavours"),
             "indemnity": ("indemnif", "hold harmless"),
             "termination": ("terminat",)}


def match_pattern(text: str, flags: list[dict]) -> dict | None:
    t = text.lower()
    for ctype, words in _KEYWORDS.items():
        if any(w in t for w in words):
            return next((f for f in flags if f["clause_type"] == ctype), None)
    return None


class ScoreIn(BaseModel):
    text: str


class EditIn(BaseModel):
    evidence_text: str | None = None
    evidence_start: int | None = None
    evidence_end: int | None = None
    role: Literal["primary", "contributing", "mentioned", "none"] | None = None


@app.get("/health")
def health():
    return {"status": "ok", "repo": repo().name}


@app.get("/flags")
def flags(user=Depends(current_user)):
    return repo().flags()


@app.post("/score")
def score(body: ScoreIn, user=Depends(current_user)):
    f = match_pattern(body.text, repo().flags())
    if f is None:
        return {"matched": False, "message": "No known clause pattern matched this text."}
    return {"matched": True, "pattern_id": f["pattern_id"], "clause_type": f["clause_type"],
            "rate": {"per_contract_year": f["rate_per_contract_year"], "interval_90": f["rate_interval_90"],
                     "interval_95": f["rate_interval_95"]},
            "severity": {"median": f["severity_median"], "interval_90": f["severity_interval_90"]},
            "caveats": f["caveats"], "covariates_adjusted": f["covariates_adjusted"], "sources": f["sources"]}


@app.get("/review")
def review(user=Depends(current_user)):
    return repo().review("proposed")


def _act(id: int, status: str, edit: dict | None = None):
    r = repo().update(id, status, edit)
    if r is None:
        raise HTTPException(404, "attribution not found")
    return r


@app.post("/review/{id}/approve")
def approve(id: int, user=Depends(current_user)):
    return _act(id, "approved")


@app.post("/review/{id}/reject")
def reject(id: int, user=Depends(current_user)):
    return _act(id, "rejected")


@app.post("/review/{id}/edit")
def edit(id: int, body: EditIn, user=Depends(current_user)):
    return _act(id, "edited", body.model_dump(exclude_none=True))
