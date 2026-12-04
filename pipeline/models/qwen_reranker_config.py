"""Pinned Qwen reranker snapshot and card-format prompt identity. Uses only the standard library."""

import hashlib
import json
from pathlib import Path

REPO = "Qwen/Qwen3-Reranker-0.6B"
REVISION = "e61197ed45024b0ed8a2d74b80b4d909f1255473"
WEIGHT_BYTES = 1191588280
MAX_PAIR_TOKENS = 1024
SNAPSHOT_ENV = "QUANTIFY_QWEN_RERANKER_SNAPSHOT"
DIGEST_ENV = "QUANTIFY_QWEN_RERANKER_SHA256"

INSTRUCTION = "Given a contract drafting query, retrieve the contract clause that best answers it"
JOINT_INSTRUCTION = (
    "Decide whether the draft provides affirmative evidence that the reviewed case issue applies by analogy. "
    "Compare the object, actor, trigger, operative effect and exceptions where stated. "
    "Treat unstated draft facts as unknown. "
    "The similarity and differences describe the stored reference clause compared with the case. "
    "Answer yes only when the draft itself supports the material connection. "
    "Answer no for topic overlap alone, a material conflict, or insufficient evidence."
)
JOINT_DOCUMENT = (
    "Reviewed case issue: {issue}\n"
    "Stored reference clause: {quote}\n"
    "Reviewed similarity of stored reference clause to case: {basis}\n"
    "Reviewed material differences between stored reference clause and case: {differences}"
)
PREFIX = ('<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the Instruct provided. '
          'Note that the answer can only be "yes" or "no".<|im_end|>\n<|im_start|>user\n')
BODY = "<Instruct>: {instruction}\n\n<Query>: {query}\n\n<Document>: {doc}"
SUFFIX = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


def snapshot_identity(directory: Path, *, joint: bool = False) -> dict:
    """Hash the pinned cache files and the actual prompt, without importing a model or tokenizer."""
    required = {"config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt"}
    if (directory.name != REVISION or any(not (directory / f).is_file() for f in required)
            or (directory / "model.safetensors").stat().st_size != WEIGHT_BYTES):
        raise ValueError("Incomplete pinned Qwen reranker snapshot")
    files = {}
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            with path.open("rb") as stream:
                files[path.relative_to(directory).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    template = {"prefix": PREFIX, "body": BODY, "suffix": SUFFIX}
    identity = {"repo": REPO, "revision": REVISION, "files": files, "template": template, "instruction": INSTRUCTION}
    if joint:
        template["document"] = JOINT_DOCUMENT
        identity["instruction"] = JOINT_INSTRUCTION
    encoded = json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
    return {**identity, "sha256": hashlib.sha256(encoded).hexdigest()}
