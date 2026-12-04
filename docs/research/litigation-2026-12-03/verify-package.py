"""Check retained package hashes and exact-contract coverage; no network or DB writes."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
manifest = json.loads((root / 'package-manifest.json').read_text(encoding='utf-8'))
for item in manifest['files']:
    path = root / item['path']
    assert path.is_relative_to(root) and path.is_file(), item['path']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == item['sha256'], item['path']
canonical = json.loads((root / 'canonical-results.json').read_text(encoding='utf-8'))
identities = json.loads((root / 'contract-identities.json').read_text(encoding='utf-8'))
ids = {x['id'] for x in identities}
assert len(ids) == len(identities) == canonical['contracts'] == 510
assert {x['contract_id'] for x in canonical['records']} == ids
assert all(x.get('deep_pass') for x in canonical['records'])
print(json.dumps({'files_hash_checked': len(manifest['files']), 'contracts': len(ids), 'scope': 'retained package consistency, not legal truth'}))
