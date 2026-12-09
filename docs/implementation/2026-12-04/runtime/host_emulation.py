"""Emulate host dependency exclusions and exercise the actual serverless entrypoint."""
import argparse
import hashlib
import importlib.abc
import json
import os
import sys
from pathlib import Path

from eval import preflight as pf, api_eval as ae

parser = argparse.ArgumentParser()
parser.add_argument('--manifest', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
manifest = pf.verify(args.manifest.resolve())
blocked = ('torch', 'transformers', 'sentence_transformers')
attempts = []

class Exclude(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in blocked:
            attempts.append(fullname)
            raise ModuleNotFoundError('host-emulation excluded ' + fullname)

sys.meta_path.insert(0, Exclude())
for key in ae.SECRETS:
    os.environ.pop(key, None)
os.environ.update({'SPEND_CAP_USD': '0', 'PYTHON_DOTENV_DISABLED': '1', 'VERCEL': '1',
                   'DATABASE_URL': 'postgresql://quantify:quantify@localhost:5432/quantify',
                   'QUANTIFY_DATA_DIR': str(args.output.parent / 'hostlike-empty-data')})

def guard(event, args):
    if event == 'socket.connect':
        address = args[1]
        if not (isinstance(address, tuple) and address[0] in ('localhost', '127.0.0.1', '::1')):
            raise PermissionError('non-loopback forbidden')
sys.addaudithook(guard)

from fastapi.testclient import TestClient
from api import main
from api.index import app
from api.repo import PgRepo
examples, _ = pf.selected_examples(manifest['split'], ['ex_101'])
if 'ex_101' not in manifest['ids']:
    raise ValueError('manifest must explicitly name ex_101')
conn = ae.isolated_connection()
try:
    main._repo = PgRepo(conn, embedder=False)
    with TestClient(app, raise_server_exceptions=False) as client:
        responses = {'health': client.get('/api/health')}
        for endpoint in ('score', 'analyze'):
            responses[endpoint] = client.post('/api/' + endpoint, json={'text': examples[0]['input']['text']})
    recorded = {name: {'status': response.status_code, 'body': response.json()}
                for name, response in responses.items()}
finally:
    conn.close()
result = {'scope': 'local host dependency emulation, not deployed host',
          'manifest_sha256': hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
          'probe_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'manifest_policy': manifest['policy'], 'responses': recorded,
          'excluded_modules': blocked, 'excluded_import_attempts': attempts,
          'excluded_loaded': [x for x in sys.modules if x.split('.')[0] in blocked]}
with args.output.open('x', encoding='utf-8') as stream:
    json.dump(result, stream, indent=2)
    stream.write('\n')
