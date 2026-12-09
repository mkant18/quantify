# Kev-9B locally on MKs_PC (RTX 4080 Super, 16 GB): plan

Needs Michael's OK before the downloads (about 30 GB in total). No paid API calls at any step: local runs are free.

## Why 9B, 8-bit
- Kev-9B (jaredpalmer/kev-9b, model card v2, 2026-09-30) is a LoRA + pointer head on Qwen/Qwen3.5-9B-Base. bf16 backbone 19.3 GB, 21.9 GB resident: too big for 16 GB.
- Kev-27B: 51 GB bf16, even 4-bit is about 15 GB of weights with nothing left for activations; would need CPU offload; not validated by the author. Skipped.
- Plan: merge the adapter in bf16 on the CPU once (kev's own merge, 64 GB RAM is enough), save the merged backbone, load it 8-bit (bitsandbytes) on the GPU, about 10 GB. Kev's server code (same /v1/systemone API) serves it. CUDA graphs and fused kernels off.
- Risk: the author validated only bf16/fp32. 8-bit can move probabilities, so step 4 checks parity on the CPU bf16 path first.

## Downloads (estimates, not measured)
| Item | Size |
|---|---|
| Docker base nvidia/cuda:12.8.1-cudnn-runtime-ubuntu24.04 | ~3.5 GB |
| torch 2.8.0 cu128 wheel + kev deps + bitsandbytes | ~5 GB |
| Qwen/Qwen3.5-9B-Base weights (HF) | ~19.3 GB |
| kev-9b adapter + head (HF) | under 1 GB (guess) |
| Merged backbone saved locally (no download) | ~19 GB disk |
Memory: Docker has 31 GB of RAM via WSL2. The bf16 CPU merge peaks around 20 to 25 GB (guess); if it is killed, raise `memory=` in `%UserProfile%\.wslconfig` to 48GB and run `wsl --shutdown`.
Total download about 28 to 30 GB; disk about 50 GB (C: has 302 GB free, M: 630 GB). Time: download depends on bandwidth (about 40 min at 100 Mbit/s); build about 10 min; merge about 10 to 20 min on CPU.

## Steps (Git Bash / PowerShell on MKs_PC)
```bash
cd M:/Coding_Projects/kev-local   # copy Dockerfile + serve_int8.py here
docker build -t kev9b-int8 .
docker volume create kev-hf
# 1. merge once (CPU, no GPU needed)
docker run --rm -v kev-hf:/hf kev9b-int8 python3 /opt/serve_int8.py --merge-only
# 2. serve 8-bit on the GPU
docker run -d --name kev9b --gpus all -p 127.0.0.1:8009:8009 -v kev-hf:/hf kev9b-int8
docker logs -f kev9b     # wait for "serving ... 8-bit weights"; note GPU memory
curl -s localhost:8009/v1/models
```
3. Smoke from the Quantify worktree (free; model name must match what the server echoes, default kev-latest):
```bash
cd M:/Coding_Projects/quantify/.worktrees/kev
C=M:/Coding_Projects/quantify-ri
DEV=$(python -c "import json;print(','.join(json.load(open('docs/evidence/recursive-improvement/splits.json'))['ids']['dev-fast']))")
KEV_LOCAL_MODEL=kev-9b-int8 python -m pipeline.eval run --backend kev-local --ids "$DEV" --limit 3 --cache $C/kev9b-smoke --max-calls 60 --budget-usd 1 --predictions $C/out/kev9b-smoke.predictions.jsonl --output $C/out/kev9b-smoke.run.json
```
4. Parity: start a CPU bf16 server (`docker run -d --name kev9b-cpu -p 127.0.0.1:8010:8009 -v kev-hf:/hf -e KEV_DTYPE=bf16 kev9b-int8 python3 -m kev.serve --run jaredpalmer/kev-9b --device cpu --host 0.0.0.0 --port 8009`), rerun the smoke with `KEV_LOCAL_URL=http://127.0.0.1:8010/v1/systemone` into `kev9b-smoke-cpu`, and compare the raw responses in the two `budget-responses` folders (same request order). Accept 8-bit if max probability difference is under about 0.05 and no more than 1 in 50 choices flip (my threshold, not the author's).
5. dev-fast (free): same command without `--limit`, cache `kev9b-dev`, `--max-calls 900`. Compare with Jev's 81/150. Val x2 only if dev-fast is at least 70.
