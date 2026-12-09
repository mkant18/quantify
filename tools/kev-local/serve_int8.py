"""Serve a Kev checkpoint too large for the GPU in bf16, with 8-bit weights.

Step 1 (once, CPU, ~40 GB RAM peak for Kev-9B): load the base + LoRA in bf16 on CPU, merge (kev's own exact merge rule),
save the merged backbone to MERGED_DIR. Step 2: load that backbone with bitsandbytes 8-bit straight onto the GPU, put the
pointer head on the GPU, and hand the model to kev.serve's own Server/app (same /v1/systemone API, same response shape).
CUDA graphs and fused kernels are off: both assume plain bf16 weights.
"""
import argparse
import os
from pathlib import Path

import torch

ap = argparse.ArgumentParser()
ap.add_argument("--run", default=os.environ.get("KEV_RUN", "jaredpalmer/kev-9b"))
ap.add_argument("--merged", default=os.environ.get("KEV_MERGED_DIR", "/hf/kev-merged/kev-9b"))
ap.add_argument("--bits", type=int, default=int(os.environ.get("KEV_BITS", "8")), choices=(4, 8, 16))
ap.add_argument("--host", default="0.0.0.0")
ap.add_argument("--port", type=int, default=8009)
ap.add_argument("--merge-only", action="store_true")
a = ap.parse_args()

from kev.checkpoint import Checkpoint, LoadOptions  # noqa: E402

ck = Checkpoint(a.run)
merged = Path(a.merged)
opts = LoadOptions(dtype=torch.bfloat16, merge=True, cuda_graphs=False, fused=False, backend="torch")
if not (merged / "config.json").exists():
    print(f"merging {a.run} in bf16 on CPU -> {merged}", flush=True)
    tok, cpu_model = ck.load("cpu", opts)
    merged.mkdir(parents=True, exist_ok=True)
    cpu_model.lm.save_pretrained(merged)
    del cpu_model
if a.merge_only:
    raise SystemExit(0)

from transformers import AutoModel, BitsAndBytesConfig  # noqa: E402
from kev.model import load_tokenizer  # noqa: E402

# Reuse kev's DecisionModel class with the quantized backbone swapped in.
quant = None if a.bits == 16 else (BitsAndBytesConfig(load_in_8bit=True) if a.bits == 8 else
                                   BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_quant_type="nf4"))
lm = AutoModel.from_pretrained(merged, dtype=torch.bfloat16, quantization_config=quant, device_map={"": 0},
                               attn_implementation="sdpa", use_kernels=False)  # hub kernels (fla) break on this triton; plain torch path
from kev.model import DecisionModel, PointerHead, is_hybrid, pad_id  # noqa: E402

meta = ck.meta
tok = load_tokenizer(meta.base, meta.base_revision)
m = DecisionModel.__new__(DecisionModel)
torch.nn.Module.__init__(m)
m.lm, m.pad_id, m.hybrid, m.option_isolation = lm, pad_id(tok), is_hybrid(lm.config), meta.option_isolation
m.head = PointerHead(lm.config.hidden_size, dp=meta.head_dim)
m.head.load_state_dict(meta.head)              # same as Checkpoint.load: head weights and calibration from head.pt
m.head.to("cuda")                              # kept in its saved dtype, as kev's own bf16 serving path does
m.head.temperature = meta.temperature
m.device = "cuda"
m.eval()

from kev import serve  # noqa: E402

serve.app.state.server = serve.Server(ck, tok, m, "cuda")
print(f"serving {a.run} merged, {a.bits}-bit weights, on cuda {a.host}:{a.port}; "
      f"GPU memory {torch.cuda.memory_allocated() / 2**30:.1f} GiB", flush=True)
import uvicorn  # noqa: E402

uvicorn.run(serve.app, host=a.host, port=a.port)
