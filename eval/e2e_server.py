"""Loopback API for the Playwright suite (web/e2e): the real FastAPI app with a deterministic fixture repo and zero network.

- Every provider key, and every name in the repo `.env`, is blanked before `pipeline.config` reads the environment, so
  `load_dotenv` cannot put a paid key back.
- `httpx.post` is replaced by a guard that refuses all outbound HTTP, except while a fault scenario is armed. Armed faults
  answer with canned provider replies from the API test doubles (`api/tests/test_fault_matrix.py`), so the real spend
  admission, error mapping and `/review/stream` error events run unmodified.
- The repo is the SYNTHETIC in-memory seed (`MemoryRepo`), so the server reports itself as degraded exactly as it does
  without a database. Review decisions persist for the life of the process only.

Usage:
    python eval/e2e_server.py --port 8765 [--fault-control]

`--fault-control` mounts `POST /__e2e__/fault` with body `{"scenario": "provider-503" | "credit-402" | "spend-cap" | null}`.
The next review requests then hit that fault through the real review path; `null` disarms. Without the flag the route does
not exist, so a normal run cannot be faulted.
"""
import argparse
import os
import sys
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

E2E_REVIEW_TOKEN = "e2e-review-token"  # test-only write gate for the Review Queue; not a secret
EMBED_URL = "https://ai-gateway.vercel.sh/v1"  # the hosted embedder the fault path pretends to call; never reached
PROVIDER_ENV = (
    "OPENROUTER_API_KEY", "TYPESAFE_API_KEY", "AI_GATEWAY_API_KEY", "VERCEL_API_GATEWAY_KEY", "VERCEL_OIDC_TOKEN", "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY", "VOYAGE_API_KEY", "COHERE_API_KEY", "ISAACUS_API_KEY", "EMBED_API_URL", "EMBED_API_TOKEN",
    "DATABASE_URL", "DEFECT_BUDGET_USD", "VERCEL", "REVIEW_WRITE_TOKEN",
)
FAULTS = ("provider-503", "credit-402", "spend-cap")


def _strip_provider_env() -> None:
    from dotenv import dotenv_values

    names = set(PROVIDER_ENV) | {name for name in dotenv_values(REPO_ROOT / ".env") if name}
    for name in names:
        os.environ[name] = ""  # set (even empty) so load_dotenv(override=False) leaves it alone


_strip_provider_env()
os.environ["REVIEW_WRITE_TOKEN"] = E2E_REVIEW_TOKEN

import httpx  # noqa: E402

_posts: list[str] = []
_reply = {"fn": None}  # canned provider reply while a fault is armed; None means no outbound HTTP at all


def _guarded_post(url, **kwargs):
    if _reply["fn"] is None:
        raise RuntimeError("e2e server: outbound HTTP is blocked outside an armed fault")
    _posts.append(url)
    return _reply["fn"](url)


httpx.post = _guarded_post  # the only HTTP send in the hosted embedder; the fault matrix patches the same call

from fastapi import HTTPException, Request  # noqa: E402

from api import main  # noqa: E402
from api.repo import MemoryRepo  # noqa: E402
from api.tests.test_fault_matrix import FakeLedger, respond  # noqa: E402  (reused doubles, not copies)
from api.tests.test_review_api import FakeDetector  # noqa: E402
from pipeline import trace  # noqa: E402


class _FixtureDefects:
    """Defect backend double: the API tests' FakeDetector, aimed at each request's own text, plus a second finding.

    Without it the no-key default has no defect verdicts at all, so the workbench would have no findings to show.
    The findings are fixtures, not model output; /health still reports the provider keys as missing.
    """

    def analyze(self, payload):
        out = FakeDetector(payload.text).analyze(payload)
        start = payload.text.find("Customer shall pay all fees")
        if start >= 0:
            out["findings"].append({"rule_id": "R-payment", "clause_id": "c2", "status": "present", "probability": 0.67,
                                    "evidence": [{"start": start, "end": start + len("Customer shall pay all fees")}],
                                    "evidence_kind": "clause", "reason_code": "R-payment",
                                    "reason": "Payment timing is not stated.", "authority_ids": []})
        return out


class _ScenarioLedger(FakeLedger):
    """FakeLedger that also answers the /health headroom read, so an armed fault never opens a database."""

    def __init__(self, *, admit: bool, spent: Decimal):
        super().__init__(admit=admit)
        self.spent = spent

    def _query(self, sql):  # budget_headroom reads (total, stale_pending)
        return (self.spent, False)

    def has_unconfirmed(self):
        return False


class FaultRepo(MemoryRepo):
    """MemoryRepo whose per-clause wording match goes through the hosted embedder once a fault is armed.

    The embedding call is the real `PgRepo._embed` (402 becomes the labelled type-only path, anything else a 503), so the
    error the stream reports is the one production would report for the same provider reply.
    """

    def __init__(self):
        super().__init__()
        # The seed has one wording family; the Corpus views need two clause types to compare and navigate. Both are SYNTHETIC.
        base = self._flags[0]
        cap = {**base, "pattern_id": "cap_on_liability_0", "clause_type": "Cap On Liability",
               "pattern_label": "Cap On Liability: wording family (SYNTHETIC fixture)", "n_contracts": 212, "n_disputes": 61,
               "rate_per_contract_year": 0.031, "rate_interval_90": [0.024, 0.040], "severity_median": 41500.0}
        self._flags = [*self._flags, cap]
        self.scenario: str | None = None
        self.spend_ledger = None

    def arm(self, scenario: str | None) -> None:
        self.scenario = scenario
        if scenario is None:
            self.spend_ledger = None
            _reply["fn"] = None
            return
        if scenario == "spend-cap":  # admission refuses locally: no request is ever sent
            self.spend_ledger = _ScenarioLedger(admit=False, spent=Decimal("10"))
            _reply["fn"] = None
        else:
            self.spend_ledger = _ScenarioLedger(admit=True, spent=Decimal("0"))
            _reply["fn"] = respond(503, json={"error": "service unavailable"}) if scenario == "provider-503" \
                else respond(402, json={"error": "insufficient credits"})

    def match(self, text):
        if self.scenario is None:
            return super().match(text)
        from api.repo import EmbeddingCreditOut, PgRepo, RemoteEmbedder

        try:
            PgRepo._embed(RemoteEmbedder(EMBED_URL, token="e2e-not-a-key"), [text])
        except EmbeddingCreditOut:
            trace.set_run(fallback_reason="credit_out_402")  # PgRepo.match's labelled type-only path
            return super().match(text)
        raise AssertionError("an armed fault must fail the embedding call")


def build_app(fault_control: bool):
    repo = FaultRepo()
    main._repo = repo
    main._defect_detector = _FixtureDefects()
    # /health would load the bundled ~110 MB classifier to canary it; the suite does not test that local model.
    main._type_model_check = lambda: {"bundled": False}

    if fault_control:
        @main.app.post("/__e2e__/fault")
        async def arm_fault(request: Request):
            body = await request.json()
            scenario = body.get("scenario") if isinstance(body, dict) else None
            if scenario is not None and scenario not in FAULTS:
                raise HTTPException(422, f"unknown scenario; expected one of {', '.join(FAULTS)} or null")
            repo.arm(scenario)
            return {"scenario": scenario, "outbound_posts": len(_posts)}

    return main.app


def main_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--fault-control", action="store_true", help="mount POST /__e2e__/fault (test harness only)")
    args = parser.parse_args(argv)
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        parser.error("the e2e API is loopback-only")
    import uvicorn

    app = build_app(fault_control=args.fault_control)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning", access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main_cli())
