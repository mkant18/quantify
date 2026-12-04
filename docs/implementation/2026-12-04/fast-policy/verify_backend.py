"""Run model-free backend checks against only the owned scratch database."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
if Path.cwd().resolve() != ROOT:
    raise ValueError("Use the isolated worktree as cwd")
output = Path(sys.argv[1]).resolve()
if output.parent != Path(__file__).resolve().parent or output.exists():
    raise ValueError("Use a new evidence log filename")
info = json.loads(subprocess.check_output(["docker", "inspect", "quantify-accounting-20261204-sol"], text=True))[0]
ports = info["NetworkSettings"]["Ports"]["5432/tcp"]
if not any(row["HostIp"] == "127.0.0.1" and row["HostPort"] == "55634" for row in ports):
    raise ValueError("Scratch database binding changed")
values = dict(row.split("=", 1) for row in info["Config"]["Env"] if "=" in row)
password = values["POSTGRES_PASSWORD"]
from psycopg.conninfo import make_conninfo
dsn = make_conninfo(host="127.0.0.1", port=55634, user=values["POSTGRES_USER"],
                    password=password, dbname=values["POSTGRES_DB"])
env = os.environ.copy()
for key in ("OPENROUTER_API_KEY", "TYPESAFE_API_KEY", "AI_GATEWAY_API_KEY", "VERCEL_OIDC_TOKEN",
            "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "VOYAGE_API_KEY", "COHERE_API_KEY", "ISAACUS_API_KEY",
            "EMBED_API_URL", "EMBED_API_TOKEN"):
    env.pop(key, None)
temp = ROOT / (".pytest-" + output.stem)
temp.mkdir(exist_ok=False)
(temp / "tmp").mkdir()
env.update(DATABASE_URL=dsn, QUANTIFY_TEST_ACCOUNTING_DSN=dsn, SPEND_CAP_USD="10",
           PYTHON_DOTENV_DISABLED="1", CUDA_VISIBLE_DEVICES="-1", HF_HUB_OFFLINE="1",
           TRANSFORMERS_OFFLINE="1", USE_HUB_KERNELS="NO", HF_HUB_DISABLE_TELEMETRY="1",
           HF_HOME="M:/Coding_Projects/quantify/data/hf_cache", OMP_NUM_THREADS="4", MKL_NUM_THREADS="4",
           TMP=str(temp / "tmp"), TEMP=str(temp / "tmp"), PYTHONPATH=str(ROOT))
runner = """import sys

def guard(event, args):
    if event == 'socket.connect':
        address = args[1]
        if not isinstance(address, tuple) or address[0] not in {'127.0.0.1', 'localhost', '::1'}:
            raise PermissionError('Verification permits loopback connections only')
sys.addaudithook(guard)
import pytest
raise SystemExit(pytest.main(['-q','api/tests','pipeline/tests','eval','--basetemp',sys.argv[1]]))
"""
result = subprocess.run([sys.executable, "-B", "-c", runner, str(temp / "pytest")],
                        env=env, cwd=ROOT, capture_output=True, text=True, errors="replace")
log = result.stdout + result.stderr
log = log.replace(password, "[REDACTED_SCRATCH_PASSWORD]")
output.write_text(log, encoding="utf-8", newline="\n")
print(json.dumps({"exit_code": result.returncode, "log": str(output),
                  "fixture_allowance_usd": 10, "real_provider_calls": 0,
                  "summary": log.splitlines()[-3:]}))
raise SystemExit(result.returncode)
