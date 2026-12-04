"""One create-once GPU capacity check; no model parameters or inference."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
OUT = HERE / "qwen-whole-union-admission-01.json"
if OUT.exists():
    raise FileExistsError("The registered one-shot admission check was already recorded")
os.environ.update(CUDA_VISIBLE_DEVICES="0", PYTHON_DOTENV_DISABLED="1", HF_HUB_OFFLINE="1",
                  TRANSFORMERS_OFFLINE="1", SPEND_CAP_USD="0")
record = {"state": "resource_stop", "weights_loaded": False, "decoded_tokens": 0,
          "required_free_bytes": int(7.5 * 1024**3), "paid_cap_usd": 0,
          "prereg_sha256": hashlib.sha256((HERE / "qwen-whole-union-prereg-01.md").read_bytes()).hexdigest(),
          "probe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
with OUT.open("x", encoding="utf-8", newline="\n") as target:
    try:
        import torch
        torch.cuda.init()
        p = torch.cuda.get_device_properties(0)
        if (p.name != "NVIDIA GeForce RTX 4080 SUPER" or p.total_memory != 17170956288
                or (p.major,p.minor) != (8,9)):
            raise ValueError("Unexpected physical device")
        free, total = torch.cuda.mem_get_info(0)
        reserved = torch.cuda.memory_reserved(0)
        cmd = ["nvidia-smi", "-i", "0", "--query-gpu=name,uuid,memory.free", "--format=csv,noheader,nounits"]
        raw = subprocess.check_output(cmd, text=True, timeout=2,
                                      creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        name, uuid, amount = [v.strip() for v in raw.split(",")]
        if name != p.name or uuid.lower().removeprefix("gpu-") != str(p.uuid).lower().removeprefix("gpu-"):
            raise ValueError("GPU UUID mismatch")
        physical = int(amount)*1024**2
        record.update(torch_version=torch.__version__, cuda_version=torch.version.cuda,
                      cuda_free_bytes=free, physical_free_bytes=physical, effective_free_bytes=min(free,physical),
                      reserved_bytes=reserved,total_bytes=total,gpu_uuid=uuid,checked_at_unix=time.time())
        if reserved == 0 and min(free,physical) >= record["required_free_bytes"]:
            record["state"] = "admitted_prefill_only"
        else:
            record["reason"] = "Initial resource gate failed; no resampling or model load authorized by this registration"
    except Exception as exc:
        record["reason"] = type(exc).__name__ + ": " + str(exc)[:200]
    finally:
        json.dump(record,target,indent=2); target.write("\n")
print(json.dumps(record))
