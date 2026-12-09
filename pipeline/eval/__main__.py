from __future__ import annotations

import argparse
import json
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

from pipeline.defects import DefectDetector, DefectInput
from .budget import make_client
from .common import ROOT, canonical, digest, input_hash, load_rows, model_input, read_json, read_jsonl, write_json
from .score import score
from .validate import validate


def select(cases, args):
    result = [c for c in cases if c["split"] == args.split]
    if args.ids:
        ids = set(args.ids.split(","))
        result = [c for c in result if c["id"] in ids]
        if {c["id"] for c in result} != ids:
            raise ValueError("unknown IDs or IDs outside selected split")
    if args.families:
        families = set(args.families.split(","))
        if not families <= {c["family"] for c in cases}:
            raise ValueError("unknown family")
        result = [c for c in result if c["family"] in families]
    if args.changed_since:
        # Compare model-visible input hashes, not gold or case ordering.
        prior = read_json(Path(args.changed_since))["input_hashes"]
        result = [c for c in result if prior.get(c["id"]) != input_hash(c)]
    if args.limit:
        result = result[:args.limit]
    if not result and not args.changed_since:
        raise ValueError("selection is empty")
    return result


def finish(report, output):
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if report.get("ok", True) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Contract defect benchmark; default split is tune; no tuning is performed")
    ap.add_argument("command", choices=["validate", "run", "score"])
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--split", choices=["tune", "holdout"], default="tune")
    ap.add_argument("--evaluation-mode", action="store_true", help="explicit holdout access; logged, never used for tuning")
    ap.add_argument("--ids")
    ap.add_argument("--families")
    ap.add_argument("--changed-since", help="previous run manifest for changed-input selection")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--predictions", type=Path)
    ap.add_argument("--output", type=Path)
    ap.add_argument("--cache", type=Path, default=Path(".cache/contract-eval"))
    ap.add_argument("--budget-usd", type=float, default=0)
    ap.add_argument("--max-calls", type=int, default=60)
    ap.add_argument("--backend", default="jev", choices=["jev", "kev", "kev-local"],
                    help="System One backend for the defect detector: jev (TypeSafe), kev (kev-4b on OpenRouter), "
                         "kev-local (self-hosted Kev server at KEV_LOCAL_URL)")
    ap.add_argument("--partial", action="store_true", help="validate draft records without final count gates")
    args = ap.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        ap.error("limit must be positive")
    if args.command == "validate":
        report = validate(args.root, require_complete=not args.partial)
    else:
        if args.split == "holdout" and not args.evaluation_mode:
            ap.error("holdout requires --evaluation-mode")
        args.cache.mkdir(parents=True, exist_ok=True)
        if args.split == "holdout":
            with (args.cache / "holdout-access.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(), "command": args.command,
                                    "ids": args.ids, "families": args.families}) + "\n")
        cases = select(load_rows(args.root, "inputs", split=args.split), args)
        if not cases:
            return finish({"ok": True, "selected": 0, "completed": 0, "reason": "No changed inputs; no model calls."}, args.output)
        if args.command == "score":
            if not args.predictions:
                ap.error("score requires --predictions")
            gold = [g for g in load_rows(args.root, "gold", split=args.split) if g["id"] in {c["id"] for c in cases}]
            registry, authorities = read_json(args.root / "rules.json"), read_json(args.root / "authorities.json")
            report = score(cases, gold, read_jsonl(args.predictions), rule_version=registry["version"],
                           rule_hash=digest({"rules": registry, "authorities": authorities}))
        else:
            client = make_client(args.budget_usd, args.cache / "budget.sqlite", args.max_calls, args.backend)
            detector = DefectDetector(client, args.root)
            try:
                code = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[2], text=True).strip()
            except (OSError, subprocess.CalledProcessError):
                code = "unknown"
            predictions = []
            run_dir = args.cache / "runs" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8])
            run_dir.mkdir(parents=True)
            for case in cases:
                key = digest({"input": input_hash(case), "detector": detector.fingerprint})
                cached = args.cache / f"{key}.json"
                if cached.exists():
                    row = read_json(cached)
                    if row["input_sha256"] != input_hash(case) or row["fingerprint"] != detector.fingerprint:
                        raise ValueError("cache provenance mismatch")
                else:
                    row = detector.analyze(DefectInput.model_validate(model_input(case)))
                    if row["status"] == "completed":
                        write_json(cached, row)
                predictions.append({"id": case["id"], **row})
                if row["status"] != "completed":
                    break
            pred_path = args.predictions or run_dir / "predictions.jsonl"
            pred_path.parent.mkdir(parents=True, exist_ok=True)
            pred_path.write_text("".join(canonical(r).decode() + "\n" for r in predictions), encoding="utf-8")
            if pred_path != run_dir / "predictions.jsonl":
                (run_dir / "predictions.jsonl").write_text(pred_path.read_text(encoding="utf-8"), encoding="utf-8")
            report = {"ok": len(predictions) == len(cases) and all(r["status"] == "completed" for r in predictions),
                      "selected": len(cases), "completed": sum(r["status"] == "completed" for r in predictions),
                      "split": args.split, "code_commit": code, "fingerprint": detector.fingerprint,
                      "predictions": str(pred_path), "budget": client.t.summary(),
                      "input_hashes": {c["id"]: input_hash(c) for c in cases},
                      "at": datetime.now(timezone.utc).isoformat()}
            write_json(args.cache / "run-manifest.json", report)
            write_json(run_dir / "manifest.json", report)
            write_json(run_dir / "rules.json", detector.registry)
            write_json(run_dir / "authorities.json", detector.authorities)
    return finish(report, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
