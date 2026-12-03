"""Small development-only verification through the actual HTTP entry point."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlparse

import httpx

from .common import ROOT, canonical, load_rows, model_input


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8027")
    ap.add_argument("--ids", required=True)
    ap.add_argument("--output", type=Path, default=Path(".cache/contract-eval/http-predictions.jsonl"))
    args = ap.parse_args(argv)
    if urlparse(args.url).hostname not in {"127.0.0.1", "localhost"}:
        ap.error("verification tool only calls a local server")
    ids = args.ids.split(",")
    cases = {c["id"]: c for c in load_rows(ROOT, "inputs") if c["split"] == "tune"}
    if not 1 <= len(ids) <= 6 or len(set(ids)) != len(ids) or not set(ids) <= cases.keys():
        ap.error("select 1..6 distinct tuning IDs")
    rows = []
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as log:
        for cid in ids:
            response = httpx.post(args.url + "/defects", json=model_input(cases[cid]), timeout=180)
            response.raise_for_status()
            row = {"id": cid, **response.json()}
            log.write(canonical(row).decode() + "\n")
            log.flush()
            rows.append(row)
            if row["status"] != "completed":
                break
    result = {"requested": len(ids), "completed": sum(r["status"] == "completed" for r in rows),
              "endpoint": args.url + "/defects", "predictions": str(args.output)}
    print(json.dumps(result))
    return 0 if result["completed"] == len(ids) else 1


if __name__ == "__main__":
    raise SystemExit(main())
