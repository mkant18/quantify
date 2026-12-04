"""Run a create-once, offline placeholder-only Qwen prefill feasibility check."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
RUN = ROOT / "docs/implementation/2026-12-04/runs/wording-grounded-02"
LENGTHS = (700, 941)
PAIRS = 6
REPEATS = 3
CHECK_SECONDS = 3.0


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(tokenizer, torch, cfg, length, pair):
    payload = {field: [[f"{field_code}1", f"Placeholder {field_code} {pair}."]]
               for field_code, field in cfg.FIELDS.items()}
    messages = [{"role": "system", "content": cfg.SYSTEM + cfg.GRAMMAR},
                {"role": "user", "content": cfg.USER_FORMAT.format(json.dumps(payload, ensure_ascii=False))}]
    ids = tokenizer.apply_chat_template(messages, enable_thinking=False, tokenize=True, truncation=False,
                                        add_generation_prompt=True, return_dict=True)["input_ids"]
    anchor = [i for i, token in enumerate(ids) if token == tokenizer.convert_tokens_to_ids("<|im_end|>")]
    if len(anchor) != 2 or len(ids) >= length:
        raise ValueError("unexpected placeholder prompt template")
    pad = tokenizer.encode(" placeholder stripe square circle", add_special_tokens=False)
    extra = length - len(ids)
    padding = (pad * ((extra + len(pad) - 1) // len(pad)))[:extra]
    ids = ids[:anchor[1]] + padding + ids[anchor[1]:]
    tensor = torch.tensor([ids], dtype=torch.long)
    if tensor.shape != (1, length) or length + cfg.OUTPUT_TOKENS > cfg.CONTEXT_TOKENS:
        raise ValueError("placeholder token count mismatch")
    description = {"tokens": length, "pair": pair,
                   "prompt_text_sha256": hashlib.sha256(tokenizer.decode(
                       ids, skip_special_tokens=False, clean_up_tokenization_spaces=False
                   ).encode()).hexdigest(),
                   "token_ids_sha256": hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()}
    return {"input_ids": tensor, "attention_mask": torch.ones_like(tensor)}, description


def run(output):
    def record(event, **data):
        output.write(json.dumps({"event": event, **data}, sort_keys=True) + "\n")
        output.flush()

    def block_network(event, args):
        if event == "socket.connect":
            raise PermissionError("prefill feasibility allows no network connections")

    sys.addaudithook(block_network)
    manifest_file = RUN / "manifest.json"
    manifest_digest = file_hash(manifest_file)
    if json.loads((RUN / "seal.json").read_bytes())["manifest_sha256"] != manifest_digest:
        raise ValueError("manifest seal mismatch")
    manifest = json.loads(manifest_file.read_bytes())
    if manifest["policy"] != "grounded":
        raise ValueError("expected grounded manifest")
    sources = {
        name: file_hash(ROOT / name) for name in (
            "pipeline/models/grounded_reference.py", "pipeline/models/grounded_reference_config.py"
        )
    }
    if any(manifest["candidate"]["source"][name] != digest for name, digest in sources.items()):
        raise ValueError("grounded source mismatch")
    relative_evidence = HERE.relative_to(ROOT).as_posix()
    evidence_names = [f"{relative_evidence}/{name}" for name in ("prefill.py", "preregistration.md")]
    if subprocess.run(["git", "-C", str(ROOT), "diff", "--quiet", "HEAD", "--", *evidence_names],
                      check=False).returncode:
        raise ValueError("benchmark files must match committed bytes")
    for name in evidence_names:
        subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", name],
                       check=True, stdout=subprocess.DEVNULL)
    secret_keys = ("OPENROUTER_API_KEY", "TYPESAFE_API_KEY", "AI_GATEWAY_API_KEY", "VERCEL_OIDC_TOKEN",
                   "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "VOYAGE_API_KEY", "COHERE_API_KEY",
                   "ISAACUS_API_KEY", "EMBED_API_URL", "EMBED_API_TOKEN")
    for key in secret_keys:
        os.environ.pop(key, None)
    keys = ("HF_HOME", "HF_HUB_CACHE", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "TOKENIZERS_PARALLELISM",
            "QUANTIFY_GROUNDED_SNAPSHOT", "QUANTIFY_GROUNDED_SHA256")
    os.environ.update({key: manifest["environment"][key] for key in keys})
    os.environ.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
                       "USE_HUB_KERNELS": "NO", "PYTHON_DOTENV_DISABLED": "1", "CUDA_VISIBLE_DEVICES": "-1",
                       "SPEND_CAP_USD": "0"})
    sys.path.insert(0, str(ROOT))

    import psutil
    import torch
    from pipeline.models.grounded_reference import _LocalEngine, cfg

    process = psutil.Process()

    def memory():
        info = process.memory_info()
        return {"rss_bytes": info.rss, "peak_working_set_bytes": getattr(info, "peak_wset", None)}

    packages = {name: importlib.metadata.version(name) for name in manifest["reranker"]["libraries"]}
    if packages != manifest["reranker"]["libraries"]:
        raise ValueError("model packages differ from the grounded manifest")
    model_setting = manifest["reranker"]
    if any(model_setting[key] != value for key, value in
           {"device": "cpu", "dtype": "float32", "batch": 1, "use_cache": True}.items()):
        raise ValueError("unexpected model prefill settings")
    record("identity", manifest_sha256=manifest_digest, candidate_commit=manifest["candidate"]["commit"],
           source_sha256=sources, evidence_sha256={name: file_hash(ROOT / name) for name in evidence_names},
           model_sha256=model_setting["sha256"], model_file_sha256=model_setting["files"],
           snapshot=model_setting["snapshot"], model_revision=model_setting["revision"], libraries=packages,
           cpu=platform.processor(), platform=platform.platform(), python=sys.version, interval="wall_seconds",
           torch_threads=torch.get_num_threads(), torch_interop_threads=torch.get_num_interop_threads(),
           omp_threads=os.environ["OMP_NUM_THREADS"], mkl_threads=os.environ["MKL_NUM_THREADS"],
           paid_cap_usd=0, device="cpu", dtype="float32", batch=1, cache=True, logits_to_keep=1,
           prompt_lengths=LENGTHS, pairs=PAIRS, repeats=REPEATS, **memory())
    start = perf_counter()
    engine = _LocalEngine()
    cold_load = perf_counter() - start
    tokenizer, model = engine.tokenizer, engine.model
    if any(parameter.device.type != "cpu" or parameter.dtype != torch.float32 for parameter in model.parameters()):
        raise ValueError("model parameters are not CPU float32")
    record("cold_load", elapsed_s=cold_load, includes_snapshot_rehash=True,
           attention_implementation=model.config._attn_implementation, **memory())

    def forward(prepared):
        inputs, _ = prepared
        start = perf_counter()
        with torch.inference_mode():
            result = model(**inputs, use_cache=True, logits_to_keep=1)
        duration = perf_counter() - start
        if result.logits.shape[1] != 1 or result.past_key_values is None:
            raise ValueError("forward did not produce last-position logits and KV cache")
        return duration

    prompts = {length: [prepare(tokenizer, torch, cfg, length, pair) for pair in range(1, PAIRS + 1)] for length in LENGTHS}
    warm = prompts[LENGTHS[0]][0]
    record("warmup", elapsed_s=forward(warm), **warm[1], **memory())
    unions = []
    for length, prepared in prompts.items():
        for repetition in range(1, REPEATS + 1):
            calls = []
            union_start = perf_counter()
            try:
                for pair in prepared:
                    calls.append(forward(pair))
            finally:
                union_elapsed = perf_counter() - union_start
                for duration, (_, description) in zip(calls, prepared[:len(calls)], strict=True):
                    record("prefill", repetition=repetition, elapsed_s=duration, **description)
            unions.append(union_elapsed)
            record("union", tokens_per_pair=length, repetition=repetition, elapsed_s=union_elapsed,
                   sum_forward_s=sum(calls), **memory())
    samples_fail = all(elapsed > CHECK_SECONDS for elapsed in unions)
    record("verdict", threshold_s=CHECK_SECONDS, all_samples_over_threshold=samples_fail,
           fastest_union_s=min(unions), union_samples=len(unions), decoded_tokens=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_name", help="Unique .jsonl filename in the preregistered evidence directory")
    args = parser.parse_args()
    if Path(args.result_name).name != args.result_name or not args.result_name.endswith(".jsonl"):
        parser.error("result must be a local .jsonl filename")
    with (HERE / args.result_name).open("x", encoding="utf-8", newline="\n") as output:
        try:
            run(output)
        except Exception as exc:
            output.write(json.dumps({"event": "failure", "error_class": type(exc).__name__}) + "\n")
            raise
