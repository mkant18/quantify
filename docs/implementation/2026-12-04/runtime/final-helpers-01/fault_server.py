"""Verified isolated server with one explicitly recorded dependency fault."""
import argparse
import hashlib
import importlib.abc
import os
import sys
from pathlib import Path
from eval import api_eval as ae, preflight as pf
from eval.implementation_regression import restrict_process, check_modules

p = argparse.ArgumentParser()
p.add_argument('--manifest', type=Path, required=True)
p.add_argument('--receipt', type=Path, required=True)
p.add_argument('--port', type=int, required=True)
p.add_argument('--fault', choices=['missing_index', 'missing_classifier_dependency'], required=True)
a = p.parse_args()
manifest = pf.verify(a.manifest.resolve())
root = Path(manifest['candidate']['root'])
restrict_process(root, manifest['policy'], manifest['prepared_index'], manifest['environment'])
if a.fault == 'missing_index':
    os.environ['QUANTIFY_REFERENCE_INDEX'] = str(a.receipt.parent / 'intentionally-missing-index.npz')
else:
    class MissingClassifierDependency(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if fullname == 'onnxruntime' or fullname.startswith('onnxruntime.'):
                raise ModuleNotFoundError('intentional unavailable classifier dependency')
    sys.meta_path.insert(0, MissingClassifierDependency())
from api import main
from api.repo import PgRepo
from api.index import app
from pipeline import config
import uvicorn
if a.fault == 'missing_classifier_dependency':
    config.DATA_DIR = a.receipt.parent / 'intentionally-empty-data'
check_modules(root, manifest, 'candidate')
pf.write_new(a.receipt, {'manifest_sha256': ae.file_hash(a.manifest), 'port': a.port,
    'policy': manifest['policy'], 'candidate': manifest['candidate']['commit'], 'fault': a.fault,
    'fault_server_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
conn = ae.isolated_connection()
try:
    main._repo = PgRepo(conn)
    uvicorn.run(app, host='127.0.0.1', port=a.port, log_level='info', workers=1)
finally:
    conn.close()
