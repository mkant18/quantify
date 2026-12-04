"""Actual local HTTP requests using already charged dev inputs/compositions."""
import argparse
import json
from pathlib import Path
import time
from urllib.parse import urlparse
import httpx

ROOT = Path(__file__).resolve().parent.parent


def inputs():
    historical = json.loads((ROOT / "eval/manifest.json").read_text())["examples"]
    rows = {r["id"]: r for r in historical if r["split"] == "dev"}
    spec = json.loads((ROOT / "eval/full_contracts.json").read_text())
    result = {key: rows[key]["input"]["text"] for key in ("ex_101", "ex_153", "ex_148")}
    for item in spec["compositions"]:
        result[item["id"]] = spec["separator"].join(s["heading"] + rows[s["id"]]["input"]["text"] for s in item["sections"])
    return result


def run(url, mode, output):
    target = urlparse(url)
    if target.scheme != "http" or target.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Journeys require a loopback HTTP server")
    evidence = {"base_url": url, "mode": mode, "permanent_data_read_only": True, "requests": []}
    with httpx.Client(base_url=url, timeout=180, trust_env=False) as client:
        for key, text in inputs().items():
            route = "/analyze" if key.startswith("fc_") else "/score"
            start = time.perf_counter()
            response = client.post(route, json={"text": text})
            evidence["requests"].append({"id": key, "route": route, "status": response.status_code,
                "request_ms": round(1000 * (time.perf_counter() - start), 2), "response": response.json()})
    Path(output).write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print([(x["id"], x["status"]) for x in evidence["requests"]])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8765")
    p.add_argument("--mode", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    run(a.url, a.mode, a.output)
