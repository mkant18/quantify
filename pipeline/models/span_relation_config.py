"""Pinned native schema and context limits for the span-relation experiment."""

import hashlib
import importlib.metadata
import json
from pathlib import Path

REPO = "fastino/gliner2-base-v1"
REVISION = "f9634218e53580c56edf0de97ca1a7d3f1c2354e"
SNAPSHOT_ENV = "QUANTIFY_SPAN_RELATION_SNAPSHOT"
DIGEST_ENV = "QUANTIFY_SPAN_RELATION_SHA256"
QUALIFIED_ENV = "QUANTIFY_SPAN_RELATION_STRUCTURAL_RECEIPT"
FIELDS = {"D": "draft", "Q": "quote", "B": "basis", "I": "issue", "M": "differences"}
FIELD_FORMAT = "[{key}]\n{text}\n[/{key}]\n"
SUFFIX = "."
RELATIONS = {
    "supports_actor": "The draft head and reviewed tail identify corresponding operative roles, including who acts and who benefits or is bound.",
    "conflicts_actor": "The draft head and reviewed tail place the relevant power or burden on incompatible roles.",
    "supports_object": "The draft head and reviewed tail identify corresponding rights, duties or subject matter acted upon.",
    "conflicts_object": "The draft head and reviewed tail expressly concern different objects that make the stated analogy inapplicable.",
    "supports_trigger": "The draft head and reviewed tail identify corresponding conditions or events that activate the operative provision.",
    "conflicts_trigger": "The draft head and reviewed tail state incompatible activating conditions or events for the operative provision.",
    "supports_effect": "The draft head and reviewed tail impose corresponding operative consequences in the same direction.",
    "conflicts_effect": "The draft head and reviewed tail impose incompatible operative consequences, permissions or prohibitions.",
    "supports_qualification": "The draft head and reviewed tail expressly establish corresponding limits, exceptions or unconditional scope of the operative provision.",
    "conflicts_qualification": "The draft head and reviewed tail expressly establish incompatible limits or exceptions that change the operative provision.",
}
NATIVE_PROMPTS = {label: f"{label}: {description}" for label, description in RELATIONS.items()}
FACETS = tuple(label.removeprefix("supports_") for label in RELATIONS if label.startswith("supports_"))
THRESHOLD = 0.5
ENCODER_POSITIONS = 512
CONTEXT_TOKENS = 2048
MAX_WIDTH = 8
WORD_CAP = None
BATCH = 2
MAX_CANDIDATES = 12
NUM_WORKERS = 0
MAX_CLAUSES = 4
LOCK_WAIT_S = 0.05
DEADLINE_S = 65
DEVICE = "cuda:0"
DTYPE = "float32"
ATTENTION_BACKEND = "standard"
GPU_NAME = "NVIDIA GeForce RTX 4080 SUPER"
GPU_CAPABILITY = (8, 9)
GPU_TOTAL_BYTES = 17170956288
ALLOCATOR_BYTES = 4 * 1024 ** 3
HEADROOM_BYTES = 2 * 1024 ** 3
WARM_REPLICATES = 3
WARM_LIMIT_SECONDS = 3.0
STRUCTURAL_RECEIPT = "span-relation-structural-01.json"
WORD_SPLITTER = "whitespace"


def snapshot_identity(directory):
    """Bind cached model and tokenizer bytes and the native runtime settings."""
    required = {"config.json", "encoder_config/config.json", "model.safetensors", "tokenizer.json",
                "tokenizer_config.json", "added_tokens.json", "special_tokens_map.json", "spm.model"}
    if (directory.name != REVISION or any(not (directory / name).is_file() for name in required)
            or (directory / "model.safetensors").stat().st_size != 833938108):
        raise ValueError("incomplete pinned span-relation snapshot")
    files = {}
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            with path.open("rb") as stream:
                files[path.relative_to(directory).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    libraries = {name: importlib.metadata.version(name) for name in
                 ("gliner2", "transformers", "torch", "safetensors", "tokenizers", "peft", "huggingface-hub")}
    if libraries["gliner2"] != "2.2.0":
        raise ValueError("unexpected GLiNER2 version")
    dist_root = Path(importlib.metadata.distribution("gliner2").locate_file("gliner2"))
    native_files = {}
    for path in sorted(dist_root.rglob("*.py")):
        with path.open("rb") as stream:
            native_files[path.relative_to(dist_root).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    identity = {
        "repo": REPO, "revision": REVISION, "files": files, "libraries": libraries, "native_files": native_files,
        "serialization": {"fields": list(FIELDS.items()), "field_format": FIELD_FORMAT, "suffix": SUFFIX},
        "relations": list(RELATIONS.items()), "native_prompts": list(NATIVE_PROMPTS.items()),
        "threshold": THRESHOLD, "context_tokens": CONTEXT_TOKENS, "encoder_positions": ENCODER_POSITIONS,
        "word_cap": WORD_CAP, "max_width": MAX_WIDTH, "batch": BATCH, "num_workers": NUM_WORKERS,
        "device": DEVICE, "dtype": DTYPE, "attention_backend": ATTENTION_BACKEND, "word_splitter": WORD_SPLITTER,
        "gpu_name": GPU_NAME, "gpu_capability": list(GPU_CAPABILITY), "gpu_total_bytes": GPU_TOTAL_BYTES,
        "allocator_bytes": ALLOCATOR_BYTES, "headroom_bytes": HEADROOM_BYTES, "tf32": False, "autocast": False,
        "max_candidates": MAX_CANDIDATES, "warm_replicates": WARM_REPLICATES, "warm_limit_s": WARM_LIMIT_SECONDS,
        "max_clauses": MAX_CLAUSES, "lock_wait_s": LOCK_WAIT_S, "deadline_s": DEADLINE_S,
        "strict_extraction": True, "include_spans": True, "format_results": False, "include_confidence": False,
        "local_files_only": True, "compile": False,
    }
    encoded = json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
    return {**identity, "sha256": hashlib.sha256(encoded).hexdigest()}


def qualification(receipt, identity_sha):
    """Allow semantic workloads only after the registered structural run passed."""
    if receipt.get("state") != "passed" or receipt.get("identity_sha256") != identity_sha:
        raise ValueError("span-relation structural qualification required")
    max_context = 0
    for size in (6, 12):
        rows = receipt["timed"][str(size)]
        if len(rows) != WARM_REPLICATES or any(
            row.get("pairs") != size or row.get("completed") != size or row.get("problems")
            or not 0 <= row["wall_s"] <= WARM_LIMIT_SECONDS for row in rows
        ):
            raise ValueError("span-relation structural qualification incomplete")
        for row in rows:
            lengths = [n for batch in row["mask_lengths"] for n in batch]
            expected = [cell["prompt_tokens"] for cell in row["rows"]]
            if len(lengths) != size or lengths != expected or any(not 0 < n <= CONTEXT_TOKENS for n in lengths):
                raise ValueError("span-relation native masks differ from structural shapes")
            max_context = max(max_context, *lengths)
    if receipt["qualified_context_tokens"] != max_context:
        raise ValueError("span-relation qualified context differs from successful probes")
    return max_context
