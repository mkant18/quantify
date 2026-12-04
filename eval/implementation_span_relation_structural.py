"""Prepare and measure model-free placeholder shapes for the registered span-relation gate."""

from __future__ import annotations

import argparse
import json
import os
import time

from eval import preflight as pf
from pipeline.models import span_relation as sr
from pipeline.models import span_relation_config as cfg

ARM = pf.EVIDENCE / "fast-policy"
SNAPSHOT = pf.ROOT.parent.parent / "data/hf_cache/hub/models--fastino--gliner2-base-v1/snapshots" / cfg.REVISION
SOURCE = ("pipeline/models/span_relation.py", "pipeline/models/span_relation_config.py",
          "eval/implementation_span_relation_structural.py")
LENDING = "jmd-holding-v-congress-financial-2005"


def source_fingerprints():
    return {name: pf.ae.file_hash(pf.ROOT / name) for name in SOURCE}


def prereg_fingerprints():
    return {name: pf.ae.file_hash(ARM / name) for name in pf.SPAN_RELATION_PREREG}


def processor():
    from gliner2.inference.schema import Schema
    from gliner2.processor import SchemaTransformer
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(SNAPSHOT, local_files_only=True)
    transformer = SchemaTransformer(tokenizer=tok, token_pooling="first", word_splitter=cfg.WORD_SPLITTER)
    return transformer, Schema().relations(cfg.RELATIONS).build()


def word_sizes(transformer, text):
    return [len(transformer.tokenizer.tokenize(word)) for word, _, _ in transformer.word_splitter(text, lower=True)]


def placeholder_vocab(transformer):
    vocab = {}
    for word in ("alpha", "omega", "zebra", "placeholder", *("x" * i for i in range(1, 513))):
        sizes = word_sizes(transformer, word)
        if len(sizes) == 1 and sizes[0]:
            vocab.setdefault(sizes[0], word)
    return vocab


def placeholder_shape(transformer, schema, fields, vocab):
    sizes = {field: word_sizes(transformer, value) for field, value in fields.items()}
    values = {field: " ".join(vocab[n] for n in profile) for field, profile in sizes.items()}
    expected = {name: {"words": len(profile), "subwords": sum(profile)} for name, profile in sizes.items()}
    actual = {name: {"words": len(profile), "subwords": sum(profile)}
              for name, value in values.items() if (profile := word_sizes(transformer, value)) or not value}
    original = transformer.transform_record(sr.serialize(fields)[0], schema)
    text, _ = sr.serialize(values)
    processed = transformer.transform_record(text, schema)
    if expected != actual or len(processed.input_ids) != len(original.input_ids):
        raise ValueError("placeholder shape differs from source token metadata")
    return {"fields": values, "targets": expected, "actual": actual,
            "prompt_tokens": len(processed.input_ids), "text_sha256": pf.ae.digest(text)}


def build_profiles(transformer, schema):
    import psycopg
    from api.litigation import load_published_analogies
    from api.reference_index import inventory

    with psycopg.connect("postgresql://quantify:quantify@localhost:5432/quantify", autocommit=True,
                         options="-c default_transaction_read_only=on") as conn:
        rows, inventory_digest = inventory(load_published_analogies(conn))
    draft_inputs = [ex["input"]["text"] for split, ids in pf.GROUNDED_SPLITS.items()
                    for ex in pf.selected_examples(split, sorted(ids))[0]]
    drafts = sorted(draft_inputs, key=lambda text: sum(word_sizes(transformer, text)))
    # The longest lending quote carries its own entire Q/B/I/M record.
    def quote_size(row):
        return sum(word_sizes(transformer, row[1][3]))
    ranked = sorted(rows, key=quote_size)
    longest = max((row for row in ranked if row[0][0] == LENDING), key=quote_size)
    ordinary = [row for row in ranked if row[0] != longest[0]]
    vocab = placeholder_vocab(transformer)

    def source_fields(draft, row):
        _, issue, basis, quote, differences = row[1]
        return {"D": draft, "Q": quote, "B": basis, "I": issue, "M": differences}

    def shape(draft, row):
        return placeholder_shape(transformer, schema, source_fields(draft, row), vocab)

    long_probe = shape(drafts[-1], longest)
    exposed_max = max(
        len(transformer.transform_record(sr.serialize(source_fields(draft, row))[0], schema).input_ids)
        for draft in draft_inputs for row in rows
    )
    unions = {}
    for size in (6, 12):
        if len(ordinary) < size - 1:
            raise ValueError("not enough eligible published references to derive structural shapes")
        cases = [ordinary[i * (len(ordinary) - 1) // (size - 2)] for i in range(size - 1)]
        unions[str(size)] = [long_probe, *(shape(drafts[i % len(drafts)], row) for i, row in enumerate(cases))]
    return {"unions": unions, "inventory_sha256": inventory_digest, "longest_quote_source": list(longest[0]),
            "max_exposed_draft_any_published_pair_tokens": exposed_max, "exposed_pair_shapes": len(draft_inputs) * len(rows)}


def structural_mapping(fields):
    text, origins = sr.serialize(fields)

    def last(field):
        start, end = origins[field]
        left = start + text[start:end].rfind(" ") + 1
        return {"start": left, "end": end, "text": text[left:end]}

    def native(head, tail):
        return {"head": head, "tail": tail}

    draft, quote, differences = map(last, ("draft", "quote", "differences"))
    raw = {prompt: [] for prompt in cfg.NATIVE_PROMPTS.values()}
    unknown = sr.validate_result(raw, text, origins)["decision"] == "unknown"
    for facet in cfg.FACETS:
        raw[cfg.NATIVE_PROMPTS[f"supports_{facet}"]].append(native(draft, quote))
    supported = sr.validate_result(raw, text, origins)["decision"] == "supported"
    raw[cfg.NATIVE_PROMPTS["conflicts_effect"]].append(native(quote, draft))
    swapped = sr.validate_result(raw, text, origins)["decision"] == "supported"
    raw[cfg.NATIVE_PROMPTS["conflicts_effect"]].append(native(draft, differences))
    veto = sr.validate_result(raw, text, origins)
    effect = next(facet for facet in veto["facets"] if facet["facet"] == "effect")
    last_span = effect["conflict"][0]["tail"]["end"] == len(fields["M"])
    crossing = {"start": quote["start"], "end": quote["end"] + 1, "text": text[quote["start"]:quote["end"] + 1]}
    raw[cfg.NATIVE_PROMPTS["supports_effect"]].append(native(draft, crossing))
    invalid = sr.validate_result(raw, text, origins)["problem"] == sr.INVALID
    return {"unknown": unknown, "support": supported, "swapped": swapped, "last_span": last_span,
            "conflict_veto": veto["decision"] == "contradicted", "boundary_rejected": invalid}


def prepare(folder):
    folder.mkdir(parents=False, exist_ok=False)
    identity = cfg.snapshot_identity(SNAPSHOT)
    transformer, schema = processor()
    plan = build_profiles(transformer, schema)
    plan["identity"] = identity
    plan["source_sha256"] = source_fingerprints()
    plan["prereg_sha256"] = prereg_fingerprints()
    plan["processor"] = {}
    for size, records in plan["unions"].items():
        plan["processor"][size] = [
            {"profile": i, **stats, "problem": problem}
            for i, record in enumerate(records)
            for stats, problem in [sr.analyze_tokens(transformer, schema, sr.serialize(record["fields"])[0])]
        ]
    plan["mapping"] = structural_mapping(plan["unions"]["6"][0]["fields"])
    pf.write_new(folder / "shapes.json", plan)


def measure(engine, pairs):
    import psutil

    engine.synchronize()
    engine.torch.cuda.reset_peak_memory_stats(cfg.DEVICE)
    engine.memory.clear()
    started = time.perf_counter()
    results = sr.assess_batch(engine, pairs, time.monotonic() + cfg.DEADLINE_S)
    engine.synchronize()
    completed = sum(data["problem"] is None for _, data in results)
    memory = psutil.Process().memory_info()
    elapsed = time.perf_counter() - started
    return {"pairs": len(pairs), "completed": completed, "native_outputs": sum(raw is not None for raw, _ in results),
            "wall_s": elapsed, "memory": engine.memory.copy(),
            "rss_bytes": memory.rss, "peak_working_set_bytes": getattr(memory, "peak_wset", None),
            "mask_lengths": engine.mask_lengths.copy(),
            "problems": sorted({data["problem"] for _, data in results if data["problem"]}),
            "rows": [data for _, data in results]}


def run(folder):
    shape_path = folder / "shapes.json"
    plan = json.loads(shape_path.read_bytes())
    source = source_fingerprints()
    prereg = prereg_fingerprints()
    identity = cfg.snapshot_identity(SNAPSHOT)
    if (source != plan["source_sha256"] or prereg != plan["prereg_sha256"]
            or pf.ae.digest(identity) != pf.ae.digest(plan["identity"])):
        raise ValueError("structural shape seal differs from runtime bytes")
    receipt_path = folder / cfg.STRUCTURAL_RECEIPT
    pf.write_new(folder / "started.json", {"shape_sha256": pf.ae.file_hash(shape_path)})
    receipt = {"state": "failed", "source_sha256": source, "prereg_sha256": prereg,
               "identity_sha256": identity["sha256"],
               "shape_sha256": pf.ae.file_hash(shape_path), "mapping": plan["mapping"],
               "processor": plan["processor"], "warmups": {}, "timed": {}}
    problems = [p["problem"] for records in plan["processor"].values() for p in records if p["problem"]]
    if problems or not all(plan["mapping"].values()):
        receipt["structural_errors"] = sorted(set(problems)) or [sr.INVALID]
        pf.write_new(receipt_path, receipt)
        return

    try:
        start = time.perf_counter()
        engine = sr.LocalEngine(str(SNAPSHOT), identity["sha256"])
        receipt["cold"] = {"wall_s": time.perf_counter() - start, "memory": engine.memory.copy()}
        for size in ("6", "12"):
            shapes = plan["unions"][size]
            pairs = [record["fields"] for record in shapes]
            receipt["warmups"][size] = measure(engine, pairs)
            receipt["timed"][size] = [measure(engine, pairs) for _ in range(cfg.WARM_REPLICATES)]
        if all(not r["problems"] and r["completed"] == r["pairs"] for r in receipt["warmups"].values()):
            receipt["state"] = "passed"
            receipt["qualified_context_tokens"] = max(
                (n for rows in receipt["timed"].values() for row in rows for batch in row["mask_lengths"] for n in batch),
                default=0,
            )
            cfg.qualification(receipt, identity["sha256"])
    except Exception as exc:
        receipt["state"] = "failed"
        receipt["error_class"] = type(exc).__name__
        if str(exc) in {sr.MEMORY, sr.UNAVAILABLE}:
            receipt["error_reason"] = str(exc)
    pf.write_new(receipt_path, receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "run"))
    parser.add_argument("name")
    args = parser.parse_args()
    folder = pf.run_dir(args.name)
    os.environ.update(pf.ENV)
    os.environ["CUDA_VISIBLE_DEVICES"] = "0"
    (prepare if args.command == "prepare" else run)(folder)
