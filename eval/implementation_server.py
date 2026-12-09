"""Serve the frozen candidate over loopback using the existing isolated DB guard."""
import argparse
from pathlib import Path
from eval import preflight as pf, api_eval as ae
from eval.implementation_regression import restrict_process, check_modules

p = argparse.ArgumentParser()
p.add_argument('--manifest', required=True, type=Path)
p.add_argument('--port', required=True, type=int)
p.add_argument('--receipt', required=True, type=Path)
a = p.parse_args()
manifest = pf.verify(a.manifest.resolve())
root = Path(manifest['candidate']['root'])
pf.write_new(a.receipt, {'manifest_sha256': ae.file_hash(a.manifest), 'port': a.port, 'policy': manifest['policy'], 'candidate': manifest['candidate']['commit']})
restrict_process(root, manifest['policy'], manifest['prepared_index'], manifest['environment'])
from api import main
from api.repo import PgRepo
from api.index import app
import uvicorn
check_modules(root, manifest, 'candidate')
conn = ae.isolated_connection()
try:
    main._repo = PgRepo(conn)
    uvicorn.run(app, host='127.0.0.1', port=a.port, log_level='info', workers=1)
finally:
    conn.close()
