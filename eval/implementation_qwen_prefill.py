"""Create and verify a placeholder-only, CUDA BF16 Qwen prefill experiment."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from eval import preflight as pf
from pipeline.models import grounded_reference as grounded

cfg = grounded.cfg
PREREG = "docs/implementation/2026-12-04/fast-policy/qwen-constrained-prereg-01.md"
SOURCE = ("eval/implementation_qwen_prefill.py", "eval/test_implementation_qwen_prefill.py",
          "eval/preflight.py", "eval/api_eval.py", "pipeline/models/grounded_reference.py",
          "pipeline/models/grounded_reference_config.py", PREREG)
SNAPSHOT = Path(pf.ENV["HF_HUB_CACHE"]) / "models--Qwen--Qwen3-1.7B" / "snapshots" / cfg.REVISION
LENDING = "jmd-holding-v-congress-financial-2005"
DEVICE = "cuda:0"
ATTENTION = "sdpa"
BATCH = 2
REPETITIONS = 3
LIMIT_S = 3.0
GIB = 1024 ** 3
ALLOCATOR = 5 * GIB
HEADROOM = 2 * GIB
GPU = {"name": "NVIDIA GeForce RTX 4080 SUPER", "capability": [8, 9], "bytes": 17170956288}
SUFFIX = " alpha"
SIZE_TARGETS = (700, 941)
RUNTIME_ENV = {key: pf.ENV[key] for key in
               ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "TOKENIZERS_PARALLELISM", "HF_HUB_OFFLINE",
                "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY", "USE_HUB_KERNELS",
                "PYTHON_DOTENV_DISABLED", "SPEND_CAP_USD")}
RUNTIME_ENV["CUDA_VISIBLE_DEVICES"] = "0"


def committed_sources():
    blobs = pf.git_blobs(pf.ROOT, SOURCE)
    check = subprocess.run(["git", "-C", str(pf.ROOT), "diff", "--quiet", "HEAD", "--", *SOURCE], check=False)
    if None in blobs.values() or check.returncode:
        raise ValueError("prefill source and preregistration must match committed bytes")
    return {name: pf.ae.file_hash(pf.ROOT / name) for name in SOURCE}


def identity():
    return {
        "snapshot": str(SNAPSHOT), "checkpoint": cfg.snapshot_identity(SNAPSHOT),
        "libraries": {name: importlib.metadata.version(name) for name in
                      ("transformers", "torch", "safetensors", "tokenizers", "accelerate", "huggingface-hub", "psutil")},
        "python": {"exe": sys.executable, "version": sys.version},
        "environment": {key: os.environ[key] for key in RUNTIME_ENV},
        "prefill": {"device": DEVICE, "dtype": "bfloat16", "attention": ATTENTION, "gpu": GPU,
                    "batch": BATCH, "repeats": REPETITIONS, "warmups_per_union": 1, "limit_s": LIMIT_S,
                    "allocator_bytes": ALLOCATOR, "headroom_bytes": HEADROOM, "tf32": False, "autocast": False,
                    "max_prompt_tokens": cfg.CONTEXT_TOKENS - cfg.OUTPUT_TOKENS, "padded_side": "left",
                    "position_ids": "cumulative attended positions", "use_cache": True, "logits_to_keep": 1,
                    "decode_steps": 0, "fallback": False, "paid_cap_usd": 0},
    }


def dumps(value):
    return json.dumps(value, ensure_ascii=False).replace("<", r"\u003c")


def prompt(tokenizer, fields):
    payload, offsets = grounded.indexed_spans({key: fields[key] for key in cfg.FIELDS})
    messages = [{"role": "system", "content": cfg.SYSTEM + cfg.GRAMMAR},
                {"role": "user", "content": cfg.USER_FORMAT.format(dumps(payload))}]
    result = tokenizer.apply_chat_template(messages, enable_thinking=False, tokenize=True, truncation=False,
                                           add_generation_prompt=True, return_dict=True)["input_ids"]
    if not result or len(result) + cfg.OUTPUT_TOKENS > cfg.CONTEXT_TOKENS:
        raise ValueError("complete prompt outside registered context")
    return result, offsets


def shape_cells(tokenizer, fields):
    payload, offsets = grounded.indexed_spans({key: fields[key] for key in cfg.FIELDS})
    targets = {key: len(tokenizer.encode(dumps(payload[name]), add_special_tokens=False))
               for key, name in cfg.FIELDS.items()}
    return payload, offsets, targets


def placeholders(tokenizer, fields):
    original, offsets, field_targets = shape_cells(tokenizer, fields)
    expected, _ = prompt(tokenizer, fields)
    simple = {}
    for key, name in cfg.FIELDS.items():
        entries = original[name]
        if not entries:
            raise ValueError("registered shape has an empty source field")
        # Preserve native span segmentation and match the complete JSON field token footprint.
        pieces = []
        weights = [len(tokenizer.encode(text, add_special_tokens=False)) for _, text in entries]
        order = sorted(range(len(entries)), key=weights.__getitem__, reverse=True)
        force = []
        for i, ((_, text), weight) in enumerate(zip(entries, weights, strict=True)):
            ends = i + 1 < len(entries) or text.rstrip().endswith((".", "!", "?", ";"))
            ending = "." if ends else ""
            if i + 1 < len(entries):
                ending += " "
            force.append(ending)
            pieces.append((SUFFIX * max(1, weight - len(tokenizer.encode(ending, add_special_tokens=False)))).lstrip()
                          + ending)

        def field_length():
            local, _ = grounded.indexed_spans({key: "".join(pieces)})
            return len(tokenizer.encode(dumps(local[name]), add_special_tokens=False))

        delta = field_targets[key] - field_length()
        while delta:
            revised = False
            for i in order:
                ending = force[i]
                words = pieces[i][:-len(ending)] if ending else pieces[i]
                count = len(words.split())
                step = max(-count + 1, delta)
                if step == 0:
                    continue
                old = pieces[i]
                pieces[i] = (SUFFIX * (count + step)).lstrip() + ending
                next_delta = field_targets[key] - field_length()
                if abs(next_delta) < abs(delta):
                    revised = True
                    delta = next_delta
                    break
                pieces[i] = old
            if not revised:
                raise ValueError("cannot reproduce registered JSON field token footprint")
        simple[key] = "".join(pieces)

    result, placeholder_offsets = prompt(tokenizer, simple)
    _, _, field_actual = shape_cells(tokenizer, simple)
    # Field encodings match exactly. At the whole-chat level, an original quote
    # can merge with surrounding JSON punctuation differently than "alpha".
    if result == expected or abs(len(result) - len(expected)) > 1 or offsets.keys() != placeholder_offsets.keys():
        raise ValueError("placeholder prompt does not match the complete original shape")
    if field_targets != field_actual:
        raise ValueError("placeholder fields do not match target token footprints")
    return {"fields": simple, "prompt_tokens": len(result), "original_prompt_tokens": len(expected),
            "input_ids_sha256": pf.ae.digest(result),
            "field_json_tokens": field_actual, "span_count": len(placeholder_offsets)}


def load_tokenizer():
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(SNAPSHOT, local_files_only=True, trust_remote_code=False)


def profiles(tokenizer):
    import psycopg
    from api.litigation import load_published_analogies
    from api.reference_index import inventory

    with psycopg.connect("postgresql://quantify:quantify@localhost:5432/quantify", autocommit=True,
                         options="-c default_transaction_read_only=on") as conn:
        rows, fingerprint = inventory(load_published_analogies(conn))
    lending = max((row for row in rows if row[0][0] == LENDING),
                  key=lambda row: len(tokenizer.encode(row[1][3], add_special_tokens=False)))
    drafts = [example["input"]["text"] for example in pf.selected_examples("wording_dev",
              sorted(pf.GROUNDED_SPLITS["wording_dev"]))[0]]

    def fields_for(draft, row):
        _, issue, basis, quote, differences = row[1]
        return dict(D=draft, Q=quote, B=basis, I=issue, M=differences)

    # Choose a registered draft matching the known full lending prompt length; reuse it in every row.
    draft = min(drafts, key=lambda value: abs(len(prompt(tokenizer, fields_for(value, lending))[0]) - SIZE_TARGETS[1]))
    candidates = [(len(prompt(tokenizer, fields_for(draft, row))[0]), row) for row in rows if row is not lending]
    if len(candidates) < 11:
        raise ValueError("insufficient published shapes")
    nearby = sorted(candidates, key=lambda pair: (abs(pair[0] - SIZE_TARGETS[0]), pair[1][0]))[:5]
    longer = sorted((pair for pair in candidates if pair not in nearby),
                    key=lambda pair: (abs(pair[0] - SIZE_TARGETS[1]), pair[1][0]))[:6]
    compact = [lending, *(row for _, row in nearby)]
    expanded = [*compact, *(row for _, row in longer)]
    shapes = {row[0]: placeholders(tokenizer, fields_for(draft, row)) for row in expanded}
    return {"source_sha256": committed_sources(), "published_inventory_sha256": fingerprint,
            "long_lending_reference": list(lending[0]), "pad_token_id": tokenizer.pad_token_id,
            "unions": {"6": [shapes[row[0]] for row in compact], "12": [shapes[row[0]] for row in expanded]}}


def metadata(folder):
    folder.mkdir(exist_ok=False)
    config = profiles(load_tokenizer())
    pf.write_new(folder / "shapes.json", config)


def checked_plan(name):
    path = pf.run_dir(name) / "shapes.json"
    raw = path.read_bytes()
    shapes = json.loads(raw)
    if shapes["source_sha256"] != committed_sources():
        raise ValueError("placeholder metadata source differs from committed helper")
    return shapes, hashlib.sha256(raw).hexdigest()


def verify_prompts(tokenizer, plan):
    if plan["pad_token_id"] != tokenizer.pad_token_id or tokenizer.pad_token_id is None:
        raise ValueError("tokenizer pad sentinel changed")
    if set(plan["unions"]) != {"6", "12"} or plan["unions"]["6"] != plan["unions"]["12"][:6]:
        raise ValueError("registered six/twelve shapes differ")
    result = {}
    for size, rows in plan["unions"].items():
        if len(rows) != int(size):
            raise ValueError("registered union size differs")
        result[size] = []
        for row in rows:
            fields = row["fields"]
            if set(fields) != set(cfg.FIELDS) or any(not v or set(v.split()) - {"alpha", "alpha."} for v in fields.values()):
                raise ValueError("prefill accepts neutral five-field placeholders only")
            ids, offsets = prompt(tokenizer, fields)
            _, _, field_tokens = shape_cells(tokenizer, fields)
            if (abs(len(ids) - row["original_prompt_tokens"]) > 1 or pf.ae.digest(ids) != row["input_ids_sha256"]
                    or field_tokens != row["field_json_tokens"]
                    or len(ids) != row["prompt_tokens"] or len(offsets) != row["span_count"]):
                raise ValueError("sealed placeholder prompt changed")
            result[size].append(ids)
    return result


def seal(folder, metadata_name):
    folder.mkdir(exist_ok=False)
    plan, digest = checked_plan(metadata_name)
    verify_prompts(load_tokenizer(), plan)
    path = folder / "manifest.json"
    pf.write_new(path, {"metadata": metadata_name, "metadata_sha256": digest, "identity": identity(),
                        "source_sha256": plan["source_sha256"]})
    pf.write_new(folder / "seal.json", {"manifest_sha256": pf.ae.file_hash(path)})


def verify_seal(name):
    folder = pf.run_dir(name)
    manifest_path = folder / "manifest.json"
    digest = pf.ae.file_hash(manifest_path)
    if json.loads((folder / "seal.json").read_bytes())["manifest_sha256"] != digest:
        raise ValueError("prefill manifest digest mismatch")
    manifest = json.loads(manifest_path.read_bytes())
    plan, shape_hash = checked_plan(manifest["metadata"])
    if shape_hash != manifest["metadata_sha256"] or plan["source_sha256"] != manifest["source_sha256"]:
        raise ValueError("placeholder metadata changed since seal")
    if pf.ae.digest(identity()) != pf.ae.digest(manifest["identity"]):
        raise ValueError("prefill runtime identity changed since seal")
    return manifest, plan, digest


def left_pad(rows, pad):
    width = max(map(len, rows))
    tokens, masks, positions = [], [], []
    for row in rows:
        prefix = width - len(row)
        tokens.append([pad] * prefix + row)
        masks.append([0] * prefix + [1] * len(row))
        positions.append([1] * prefix + list(range(len(row))))
    return {"input_ids": tokens, "attention_mask": masks, "position_ids": positions}


class Memory:
    def __init__(self, torch):
        self.cuda = torch.cuda
        self.samples = []
        p = self.cuda.get_device_properties(DEVICE)
        if {"name": p.name, "capability": [p.major, p.minor], "bytes": p.total_memory} != GPU:
            raise ValueError("wrong CUDA device")
        if not self.cuda.is_bf16_supported(including_emulation=False):
            raise ValueError("native BF16 unavailable")
        self.uuid = str(p.uuid).lower().removeprefix("gpu-")
        self.cuda.set_per_process_memory_fraction(ALLOCATOR / p.total_memory, DEVICE)

    def check(self, phase, admission=False):
        free, total = self.cuda.mem_get_info(DEVICE)
        reserved = self.cuda.memory_reserved(DEVICE)
        minimum = HEADROOM + (max(0, ALLOCATOR - reserved) if admission else 0)
        data = {"phase": phase, "cuda_free_bytes": free, "total_bytes": total, "gpu_uuid": self.uuid,
                "peak_allocated_bytes": self.cuda.max_memory_allocated(DEVICE),
                "peak_reserved_bytes": self.cuda.max_memory_reserved(DEVICE), "reserved_bytes": reserved,
                "required_free_bytes": minimum}
        self.samples.append(data)
        cmd = ["nvidia-smi", "-i", "0", "--query-gpu=name,uuid,memory.free", "--format=csv,noheader,nounits"]
        reading = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=1,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        name, uuid, amount = (value.strip() for value in reading.stdout.split(","))
        if name != GPU["name"] or uuid.lower().removeprefix("gpu-") != self.uuid:
            raise ValueError("physical GPU identity changed")
        nvidia_free = int(amount) * 1024 ** 2
        effective = min(free, nvidia_free)
        data.update(nvsmi_free_bytes=nvidia_free, effective_free_bytes=effective,
                    safe=effective >= minimum and reserved <= ALLOCATOR)
        if not data["safe"]:
            raise ValueError("GPU memory guard rejected prefill")


def trial(torch, model, rows, pad, memory):
    from psutil import Process

    cuda = torch.cuda
    cuda.synchronize(DEVICE)
    cuda.reset_peak_memory_stats(DEVICE)
    first_check = len(memory.samples)
    started = time.perf_counter()
    completed, masks, forwards = 0, [], []
    for i in range(0, len(rows), BATCH):
        micro = rows[i:i + BATCH]
        memory.check("before_forward", admission=True)
        batch = {name: torch.tensor(values, dtype=torch.long).to(DEVICE) for name, values in left_pad(micro, pad).items()}
        with torch.inference_mode():
            begin = time.perf_counter()
            output = model(**batch, use_cache=True, logits_to_keep=1)
            cuda.synchronize(DEVICE)
            forwards.append(time.perf_counter() - begin)
            lengths = batch["attention_mask"].sum(dim=1).tolist()
            if (lengths != list(map(len, micro)) or output.logits.shape[:2] != (len(micro), 1)
                    or not bool(torch.isfinite(output.logits).all()) or output.cache is None
                    or output.cache.get_seq_length() != batch["input_ids"].shape[1]):
                raise ValueError("prefill output or native padded context incomplete")
            masks.append(lengths)
        del output, batch
        memory.check("after_forward")
        completed += len(micro)
    cuda.synchronize(DEVICE)
    elapsed = time.perf_counter() - started
    proc = Process().memory_info()
    return {"wall_s": elapsed, "model_forward_s": forwards, "completed": completed, "mask_lengths": masks,
            "rss_bytes": proc.rss, "peak_working_set_bytes": getattr(proc, "peak_wset", None),
            "memory": memory.samples[first_check:]}


def run(folder, seal_name):
    folder.mkdir(exist_ok=False)
    receipt = {"state": "failed", "decode_steps": 0, "warmup": {}, "timed": {}}
    memory = model = None
    try:
        manifest, plan, digest = verify_seal(seal_name)
        receipt["manifest_sha256"] = digest
        receipt["metadata_sha256"] = manifest["metadata_sha256"]
        prompts = verify_prompts(load_tokenizer(), plan)
        import torch
        from transformers import AutoModelForCausalLM

        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        memory = Memory(torch)
        memory.check("before_load", admission=True)
        start = time.perf_counter()
        model = AutoModelForCausalLM.from_pretrained(
            SNAPSHOT, local_files_only=True, trust_remote_code=False, use_safetensors=True,
            device_map=DEVICE, dtype=torch.bfloat16, attn_implementation=ATTENTION,
        ).eval()
        torch.cuda.synchronize(DEVICE)
        memory.check("after_load")
        if model.config._attn_implementation != ATTENTION or any(
            str(p.device) != DEVICE or p.dtype != torch.bfloat16 for p in model.parameters()
        ):
            raise ValueError("loaded model device, dtype or attention differs from registration")
        receipt["cold"] = {"wall_s": time.perf_counter() - start, "memory": memory.samples.copy(),
                           "device": DEVICE, "dtype": "bfloat16", "attention": ATTENTION,
                           "torch_threads": torch.get_num_threads(),
                           "torch_interop_threads": torch.get_num_interop_threads(), "torch_cuda": torch.version.cuda}
        for size in ("6", "12"):
            rows = prompts[size]
            receipt["warmup"][size] = trial(torch, model, rows, plan["pad_token_id"], memory)
            receipt["timed"][size] = []
            for _ in range(REPETITIONS):
                receipt["timed"][size].append(trial(torch, model, rows, plan["pad_token_id"], memory))
        gate = all(t["completed"] == int(size) and t["wall_s"] <= LIMIT_S
                   for size, trials in receipt["timed"].items() for t in trials)
        receipt["state"] = "passed_prefill_only" if gate else "latency_gate_failed"
    except BaseException as exc:
        receipt["error"] = {"class": type(exc).__name__, "message": str(exc)[:500]}
        raise
    finally:
        if memory is not None and receipt["state"] == "failed":
            model = None
            torch.cuda.empty_cache()
            try:
                memory.check("after_disposal")
            except Exception:
                pass
            receipt["memory_on_failure"] = memory.samples
        pf.write_new(folder / "prefill-receipt.json", receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("metadata", "seal", "run"))
    parser.add_argument("name")
    parser.add_argument("--from-name")
    args = parser.parse_args()
    if (args.command == "metadata") == bool(args.from_name):
        parser.error("seal and run require --from-name; metadata uses no input directory")
    folder = pf.run_dir(args.name)
    os.environ.update(pf.ENV)
    os.environ.update(RUNTIME_ENV)
    for key in pf.ae.SECRETS:
        os.environ.pop(key, None)

    def no_network(event, unused):
        if event == "socket.connect":
            raise PermissionError("offline prefill allows no Python socket connections")

    # Only metadata reads the published inventory from the local read-only database.
    sys.addaudithook(no_network)
    if args.command == "metadata":
        metadata(folder)
    elif args.command == "seal":
        seal(folder, args.from_name)
    else:
        run(folder, args.from_name)


if __name__ == "__main__":
    main()
