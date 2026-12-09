"""Deep self-test and accuracy audit for Quantify's clause matching, abstention, cross-model verification,
specialist consensus, verbatim grounding, graph integrity, and Review Queue ground truth.

Run:
    uv run python -m pipeline.link.self_test
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from api.repo import MemoryRepo, get_repo

GOLDEN_POSITIVE: list[tuple[str, str]] = [
    ("Cap On Liability", "Each party's total aggregate liability under this Agreement shall not exceed the fees paid in the twelve months preceding the claim."),
    ("Cap On Liability", "In no event shall Vendor's maximum liability for all claims arising out of this Agreement exceed $250,000."),
    ("Uncapped Liability", "Nothing in this Agreement shall limit or exclude either party's liability for indemnification obligations, gross negligence, or willful misconduct."),
    ("Uncapped Liability", "The limitations of liability set forth in Section 8 shall not apply to breaches of confidentiality or intellectual property infringement."),
    ("Termination For Convenience", "Customer may terminate this Agreement at any time for convenience and without cause upon thirty (30) days prior written notice to Vendor."),
    ("Termination For Convenience", "Company reserves the right to terminate this Order Form without cause for any reason upon sixty (60) days written notice."),
    ("Non-Compete", "During the term of this Agreement and for a period of two (2) years thereafter, Seller shall not directly or indirectly engage in any competing business within North America."),
    ("Non-Compete", "Consultant agrees not to compete with the Company's core analytics products for twelve months following termination."),
    ("Exclusivity", "During the Term, Buyer shall purchase the Products exclusively from Supplier and shall not source similar products from any third party."),
    ("Exclusivity", "Vendor grants Customer the exclusive right to distribute the Software within the Territory during the Initial Term."),
    ("Liquidated Damages", "If Contractor fails to achieve Substantial Completion by the Scheduled Date, Contractor shall pay $5,000 per day as liquidated damages and not as a penalty."),
    ("Liquidated Damages", "The parties agree that early termination fees represent a reasonable pre-estimate of damages and constitute liquidated damages."),
]

ADVERSARIAL_UNRELATED: list[str] = [
    "The cafeteria serves lunch from noon until two o'clock on weekdays.",
    "Section 1.2: All meetings will be held on Tuesdays at 10:00 AM via video conference.",
    "The quick brown fox jumps over the lazy dog near the riverbank.",
    "Please send updated billing contact details to accounts@example.com by Friday.",
]

SPECIALIST_PROBE = (
    "Each party's total aggregate liability under this Agreement between Acme Corp and Beta LLC "
    "shall not exceed $500,000 or the fees paid in the twelve months preceding January 1, 2026."
)


def run_audit(require_backend: str | None = None) -> dict:
    repo = get_repo()
    actual_backend = "postgres" if repo.name == "postgres" else "memory"
    if require_backend and actual_backend != require_backend:
        raise RuntimeError(f"Required {require_backend}; actual backend is {repo.name}")
    fallback = repo.name != "postgres" or not repo._estimates()
    if require_backend == "postgres" and fallback:
        raise RuntimeError("Postgres has no estimates; synthetic fallback is not a production result")
    mem = MemoryRepo()

    pg_results = []
    mem_hits = 0
    pg_hits = 0
    verified_count = 0
    divergent_cases = []
    low_margin_cases = []

    for expected, text in GOLDEN_POSITIVE:
        m_mem = mem.match(text)
        if m_mem and m_mem["clause_type"] == expected:
            mem_hits += 1

        m_pg = repo.match(text)
        got = m_pg["clause_type"] if m_pg else None
        ok = got == expected
        if ok:
            pg_hits += 1
        ver = (m_pg or {}).get("verification", {})
        if ver.get("status") == "verified":
            verified_count += 1
        elif ver.get("status") == "divergent":
            divergent_cases.append({"expected": expected, "matched": got, "summary": ver.get("summary"), "text": text[:90]})
        margin = (m_pg or {}).get("margin")
        if margin is not None and margin < 0.03:
            low_margin_cases.append({"expected": expected, "matched": got, "margin": margin, "text": text[:90]})
        pg_results.append({
            "expected": expected,
            "got": got,
            "ok": ok,
            "similarity": (m_pg or {}).get("similarity"),
            "margin": margin,
            "verification": ver.get("status"),
        })

    abstain_ok = 0
    abstain_failures = []
    for text in ADVERSARIAL_UNRELATED:
        m_pg = repo.match(text)
        if m_pg is None:
            abstain_ok += 1
        else:
            abstain_failures.append({"got": m_pg["clause_type"], "similarity": m_pg.get("similarity"), "text": text})

    spec = repo.specialists(SPECIALIST_PROBE)
    graph = repo.graph()
    node_ids = {n["id"] for n in graph["nodes"]}
    dangling_edges = [e for e in graph["edges"] if e["source"] not in node_ids or e["target"] not in node_ids]
    rev_summary = repo.review_summary()

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "repo": repo.name,
        "positive_total": len(GOLDEN_POSITIVE),
        "actual_backend": actual_backend,
        "synthetic_fallback": fallback,
        "evaluation_scope": "Development regression examples used during refinement; not held-out accuracy. pg metrics are null unless Postgres is actually in use.",
        "classification_top1_correct": pg_hits,
        "classification_top1_accuracy": round(pg_hits / len(GOLDEN_POSITIVE), 4),
        "defect_detection": "Not assessed by this classification audit; use --suite drafting",
        "pg_top1_correct": pg_hits if repo.name == "postgres" else None,
        "pg_top1_accuracy": round(pg_hits / len(GOLDEN_POSITIVE), 4) if repo.name == "postgres" else None,
        "mem_top1_correct": mem_hits,
        "mem_top1_accuracy": round(mem_hits / len(GOLDEN_POSITIVE), 4),
        "cross_model_agreed": verified_count,
        "cross_model_agreement_rate": round(verified_count / len(GOLDEN_POSITIVE), 4),
        "abstain_correct": abstain_ok,
        "abstain_total": len(ADVERSARIAL_UNRELATED),
        "abstain_rate": round(abstain_ok / len(ADVERSARIAL_UNRELATED), 4),
        "abstain_failures": abstain_failures,
        "divergent_cases": divergent_cases,
        "low_margin_cases": low_margin_cases,
        "specialists_consensus": spec.get("consensus"),
        "graph_summary": {kind: sum(n["kind"] == kind for n in graph["nodes"]) for kind in ("type", "family", "contract", "dispute")},
        "graph_dangling_edges": len(dangling_edges),
        "review_summary": rev_summary,
        "details": pg_results,
    }


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=["classification", "drafting"], default="classification")
    parser.add_argument("--require-backend", choices=["postgres", "memory"])
    args, remaining = parser.parse_known_args(argv)
    if args.suite == "drafting":
        from pipeline.eval.__main__ import main as evaluate
        return evaluate(remaining or ["validate"])
    if remaining:
        parser.error(f"unexpected arguments: {remaining}")
    report = run_audit(args.require_backend)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
