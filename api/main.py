"""Quantify demo API. Starts without a DB (in-memory SYNTHETIC seed); uses Postgres when DATABASE_URL connects."""
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .repo import _format_flag, get_repo
from pipeline.defects import DefectDetector, DefectInput

app = FastAPI(title="Quantify demo API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "https://localhost:3000"],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_methods=["*"],
    allow_headers=["*"],
)
_repo = None
_defect_detector = None


def defect_detector():
    """Keyed inference is opt-in and uses a persistent $5-or-less budget ledger."""
    global _defect_detector
    if _defect_detector is None:
        import os
        from pathlib import Path
        from pipeline.eval.budget import make_client
        try:
            limit = float(os.getenv("DEFECT_BUDGET_USD", "0"))
        except ValueError as exc:
            raise HTTPException(503, "Invalid DEFECT_BUDGET_USD configuration.") from exc
        if not 0 < limit <= 5:
            raise HTTPException(503, "Defect inference requires DEFECT_BUDGET_USD greater than 0 and at most 5.")
        try:
            client = make_client(limit, Path(os.getenv("DEFECT_BUDGET_LEDGER", ".cache/contract-eval/budget.sqlite")))
            _defect_detector = DefectDetector(client)
        except Exception as exc:
            raise HTTPException(503, f"Defect backend unavailable: {type(exc).__name__}") from exc
    return _defect_detector


def repo():
    global _repo
    _repo = _repo or get_repo()
    return _repo


def current_user():
    # TODO(Entra ID): validate the bearer token; demo accepts everyone.
    return "demo-user"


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


@app.post("/defects")
def defects(body: DefectInput, user=Depends(current_user)):
    try:
        result = defect_detector().analyze(body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    # Raw typed answers remain in evaluation artifacts, not the product response.
    return {k: v for k, v in result.items() if k != "raw"}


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
def approve(id: int, user=Depends(current_user)):
    return _act(id, "approved")


@app.post("/review/{id}/reject")
def reject(id: int, user=Depends(current_user)):
    return _act(id, "rejected")


@app.post("/review/{id}/edit")
def edit(id: int, body: EditIn, user=Depends(current_user)):
    return _act(id, "edited", body.model_dump(exclude_none=True))


@app.post("/review/{id}/reopen")
def reopen(id: int, user=Depends(current_user)):
    return _act(id, "proposed")
