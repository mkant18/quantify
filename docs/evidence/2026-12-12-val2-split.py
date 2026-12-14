#!/usr/bin/env python3
"""Freeze val-2: 300 cases drawn only from the 500 untouched reserve cases (reserve minus dev-wide).

Plan: docs/plans/2026-12-12-path-to-perfect.md, sections 1.2 and 3.4.
  python -I docs/evidence/2026-12-12-val2-split.py          writes val2-split.json and val2-ids.txt (idempotent)
Stdlib only, no network. Only tune shards are read, and only the metadata fields id, scenario_id, split, kind,
jurisdiction (inputs) and primary_basis (gold) are used for stratification; no holdout file is opened.
The cut mirrors pipeline/eval/gate.py cut_splits: whole scenarios, ordered by sha256 of the scenario_id
(here with a fixed salt, as dev-wide did).
"""
from __future__ import annotations

import hashlib
import itertools
import json
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONTRACTS = REPO / "benchmarks/contracts"
RI = REPO / "docs/evidence/recursive-improvement"
OUT_JSON = REPO / "docs/evidence/2026-12-12-val2-split.json"
OUT_IDS = REPO / "docs/evidence/2026-12-12-val2-ids.txt"
SALT = "quantify-val2-2026-12-12"
TARGET = 300
DIMS = ("kind", "jurisdiction", "primary_basis")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def order_key(sid: str) -> str:
    return sha((SALT + ":" + sid).encode("utf-8"))


def canonical(value) -> bytes:  # same as pipeline/eval/common.py canonical
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def read_lines(rel: str):
    raw = (CONTRACTS / rel).read_bytes()
    return [ln for ln in raw.decode("utf-8-sig").splitlines() if ln.strip()], sha(raw)


def main() -> None:
    splits = json.loads((RI / "splits.json").read_text(encoding="utf-8"))
    dev_wide = json.loads((RI / "dev-wide.json").read_text(encoding="utf-8"))["ids"]
    manifest = json.loads((CONTRACTS / "manifest.json").read_text(encoding="utf-8-sig"))
    reserve = set(splits["ids"]["reserve"])
    assert set(dev_wide) <= reserve and len(dev_wide) == 300
    pool = reserve - set(dev_wide)
    assert len(pool) == 500, len(pool)

    # Same loader path as pipeline.eval run --split tune: manifest split_files["tune"] shards, one JSON row per line.
    meta, lines, shard_sha = {}, {}, {}
    for kind in ("inputs", "gold"):
        for rel in manifest["split_files"]["tune"][kind]:
            rows, shard_sha[rel] = read_lines(rel)
            for ln in rows:
                row = json.loads(ln)
                if row["id"] not in pool:
                    continue
                m = meta.setdefault(row["id"], {})
                lines.setdefault(row["id"], {})[kind] = sha(ln.encode("utf-8"))
                if kind == "inputs":
                    assert row["split"] == "tune"
                    m.update(scenario_id=row["scenario_id"], kind=row["kind"], jurisdiction=row["jurisdiction"])
                    m["model_input_sha256"] = sha(canonical({k: row[k] for k in ("text", "client_side", "brief", "jurisdiction", "facts")}))
                else:
                    m["primary_basis"] = row["primary_basis"]
                    m["gold_input_sha256"] = row["input_sha256"]
    assert set(meta) == pool and all(len(lines[c]) == 2 for c in pool)
    assert all(m["model_input_sha256"] == m["gold_input_sha256"] for m in meta.values())

    scen = defaultdict(list)
    for cid in sorted(pool):
        scen[meta[cid]["scenario_id"]].append(cid)
    sids = sorted(scen, key=order_key)

    def cell(cid):
        return tuple(meta[cid][d] for d in DIMS)

    pool_n = len(pool)
    # Proportional targets for every margin and for the joint cell (fractional).
    margins = {d: Counter(meta[c][d] for c in pool) for d in DIMS}
    joint = Counter(cell(c) for c in pool)
    tgt = {("m", d, v): n * TARGET / pool_n for d in DIMS for v, n in margins[d].items()}
    tgt.update({("j", c): n * TARGET / pool_n for c, n in joint.items()})
    contrib = {}
    for sid in sids:
        cnt = Counter()
        for cid in scen[sid]:
            for d in DIMS:
                cnt[("m", d, meta[cid][d])] += 1
            cnt[("j", cell(cid))] += 1
        contrib[sid] = cnt

    def loss(counts):
        return sum((counts.get(k, 0) - t) ** 2 for k, t in tgt.items())

    # Start: hash order, whole scenarios, skipping any that would overshoot TARGET.
    chosen, total, counts = [], 0, Counter()
    for sid in sids:
        if total + len(scen[sid]) <= TARGET:
            chosen.append(sid)
            total += len(scen[sid])
            counts.update(contrib[sid])
    # Refine: best-improvement swaps of equal-size scenarios (keeps total fixed); ties broken by hash order.
    rank = {sid: i for i, sid in enumerate(sids)}
    while True:
        base, best = loss(counts), None
        out_ = [s for s in chosen]
        in_ = [s for s in sids if s not in set(chosen)]
        for a, b in itertools.product(out_, in_):
            if len(scen[a]) != len(scen[b]):
                continue
            trial = counts.copy()
            trial.subtract(contrib[a])
            trial.update(contrib[b])
            l = loss(trial)
            key = (l, rank[a], rank[b])
            if l < base - 1e-9 and (best is None or key < best[0]):
                best = (key, a, b)
        if best is None:
            break
        _, a, b = best
        chosen.remove(a)
        chosen.append(b)
        counts.subtract(contrib[a])
        counts.update(contrib[b])
    case_ids = sorted(c for s in chosen for c in scen[s])
    scenario_ids = sorted(chosen)
    assert len(case_ids) == len(set(case_ids))

    # Overlap checks (all must be 0). Holdout ids are not listed in any split JSON and no holdout file is opened:
    # every selected row is from a tune shard with split == "tune" (asserted above), and the loader enforces that the
    # tune and holdout shard lists partition the corpus.
    sel = set(case_ids)
    hold_split = set(manifest["split_files"]["holdout"]["inputs"])
    assert hold_split.isdisjoint(manifest["split_files"]["tune"]["inputs"])
    overlap = {"dev-fast": len(sel & set(splits["ids"]["dev-fast"])), "val": len(sel & set(splits["ids"]["val"])),
               "dev-wide": len(sel & set(dev_wide)),
               "holdout": 0}
    assert all(v == 0 for v in overlap.values()), overlap
    taken = set().union(*(set(splits["ids"][k]) for k in ("dev-fast", "val")), set(dev_wide))
    taken_sc = {meta[c]["scenario_id"] for c in pool if c in taken}
    assert not set(scenario_ids) & taken_sc and sel <= pool
    for s in scenario_ids:
        assert set(scen[s]) <= sel  # whole scenario in

    strata = {}
    for d in DIMS:
        strata[d] = {v: {"val2": sum(1 for c in case_ids if meta[c][d] == v), "pool": n,
                         "proportional_target": round(n * TARGET / pool_n, 2)} for v, n in sorted(margins[d].items())}
    jt = {}
    sel_joint = Counter(cell(c) for c in case_ids)
    for c, n in sorted(joint.items()):
        jt["|".join(c)] = {"val2": sel_joint.get(c, 0), "pool": n, "proportional_target": round(n * TARGET / pool_n, 2)}
    strata["joint_kind_jurisdiction_basis"] = jt

    per_case = {c: {"input_line_sha256": lines[c]["inputs"], "gold_line_sha256": lines[c]["gold"],
                    "model_input_sha256": meta[c]["model_input_sha256"]} for c in case_ids}
    used_shards = sorted(rel for rel in shard_sha)
    content_sha = sha(json.dumps([[c, per_case[c]["input_line_sha256"], per_case[c]["gold_line_sha256"],
                                   per_case[c]["model_input_sha256"]] for c in case_ids]).encode("utf-8"))
    doc = {
        "name": "val-2",
        "created": "2026-12-12",
        "source": "500 untouched reserve cases = splits.json ids.reserve (800) minus dev-wide.json ids (300); tune split only",
        "method": {"salt": SALT, "order": "sha256(salt + ':' + scenario_id), whole scenarios (mirrors gate.cut_splits)",
                   "selection": "hash-order fill to 300 skipping overshoot, then deterministic equal-size scenario swaps "
                                "minimising squared deviation from proportional targets on kind, jurisdiction, primary_basis "
                                "margins and their joint cells; ties by hash order",
                   "stratify_fields": {"kind": "inputs.kind", "jurisdiction": "inputs.jurisdiction", "primary_basis": "gold.primary_basis"}},
        "n_cases": len(case_ids), "n_scenarios": len(scenario_ids), "pool_cases": pool_n,
        "case_ids": case_ids, "scenario_ids": scenario_ids,
        "strata": strata, "overlap_checks": overlap,
        "holdout_check_note": "no holdout id list or file was read; all selected rows are tune-shard rows with split == tune",
        "hash_note": "per-case hashes are sha256 of the raw JSONL line in the tune inputs shard and gold shard that "
                     "pipeline.eval load_rows reads, plus model_input_sha256 = eval input_hash(case)",
        "per_case_sha256": per_case,
        "shard_sha256": {r: shard_sha[r] for r in used_shards},
        "ids_sha256": sha(json.dumps(case_ids).encode("utf-8")),
        "content_sha256": content_sha,
    }
    OUT_JSON.write_text(json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    OUT_IDS.write_text(",".join(case_ids), encoding="utf-8")


if __name__ == "__main__":
    main()
