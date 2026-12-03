"""Quantify demo API. Starts without a DB (in-memory SYNTHETIC seed); uses Postgres when DATABASE_URL connects."""
import hmac
import os
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .repo import _format_flag, get_repo

_extra_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
app = FastAPI(title="Quantify demo API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "https://localhost:3000", *_extra_origins],
    allow_methods=["*"],
    allow_headers=["*"],
)
_repo = None


def repo():
    global _repo
    _repo = _repo or get_repo()
    return _repo


def current_user():
    # TODO(Entra ID): validate the bearer token; demo accepts everyone.
    return "demo-user"


def require_write_auth(
    x_review_token: str | None = Header(default=None, alias="X-Review-Token"),
    authorization: str | None = Header(default=None),
):
    expected = os.getenv("REVIEW_WRITE_TOKEN")
    if not expected:
        return "demo-user"
    supplied = x_review_token
    if not supplied and authorization and authorization.lower().startswith("bearer "):
        supplied = authorization[7:].strip()
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(401, "Valid X-Review-Token or Bearer token required for review mutations")
    return "authenticated-reviewer"


class ScoreIn(BaseModel):
    text: str


class EditIn(BaseModel):
    evidence_text: str | None = None
    evidence_start: int | None = None
    evidence_end: int | None = None
    role: Literal["primary", "contributing", "mentioned", "none"] | None = None


@app.get("/health")
def health():
    return {"status": "ok", "repo": repo().name, "write_gated": bool(os.getenv("REVIEW_WRITE_TOKEN"))}


@app.get("/overview")
def overview(user=Depends(current_user)):
    return repo().overview()


@app.get("/graph")
def graph(user=Depends(current_user)):
    return repo().graph()


@app.get("/flags")
def flags(user=Depends(current_user)):
    return repo().flags()


@app.post("/score")
def score(body: ScoreIn, user=Depends(current_user)):
    f = repo().match(body.text)
    if f is None:
        return {"matched": False, "message": "No known clause pattern matched this text closely enough."}
    return _format_flag(f)


@app.post("/analyze")
def analyze(body: ScoreIn, user=Depends(current_user)):
    return repo().analyze(body.text)


@app.post("/specialists")
def specialists(body: ScoreIn, user=Depends(current_user)):
    return repo().specialists(body.text)


@app.get("/patterns")
def patterns(clause_type: str | None = None, user=Depends(current_user)):
    return repo().patterns(clause_type=clause_type)


@app.get("/patterns/{pattern_id}")
def pattern_detail(pattern_id: str, user=Depends(current_user)):
    detail = repo().pattern_detail(pattern_id)
    if detail is None:
        raise HTTPException(404, "pattern not found")
    return detail


@app.get("/review")
def review(
    status: Literal["proposed", "approved", "rejected", "edited", "all"] = Query("proposed"),
    user=Depends(current_user),
):
    return repo().review(status)


@app.get("/review/summary")
def review_summary(user=Depends(current_user)):
    return repo().review_summary()


def _act(id: int, status: str, edit: dict | None = None):
    r = repo().update(id, status, edit)
    if r is None:
        raise HTTPException(404, "attribution not found")
    return r


@app.post("/review/{id}/approve")
def approve(id: int, user=Depends(require_write_auth)):
    return _act(id, "approved")


@app.post("/review/{id}/reject")
def reject(id: int, user=Depends(require_write_auth)):
    return _act(id, "rejected")


@app.post("/review/{id}/edit")
def edit(id: int, body: EditIn, user=Depends(require_write_auth)):
    return _act(id, "edited", body.model_dump(exclude_none=True))
