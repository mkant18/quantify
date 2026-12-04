"""Bounded loopback HTTP probe; inputs come only from a verified exposed manifest."""
import argparse
import concurrent.futures
import hashlib
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from eval import preflight as pf

PROBE_HASH = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
parser = argparse.ArgumentParser()
parser.add_argument('--manifest', required=True, type=Path)
parser.add_argument('--case', required=True, choices=['semantic', 'heading', 'chunk', 'limit', 'over', 'concurrent', 'many_sections', 'sections32', 'sections33'])
parser.add_argument('--endpoint', required=True, choices=['/score', '/analyze'])
parser.add_argument('--id', choices=['ex_101', 'ex_112', 'ex_113', 'wd_009'])
parser.add_argument('--output', required=True, type=Path)
parser.add_argument('--port', type=int, default=8877)
parser.add_argument('--server-pid', type=int, required=True)
parser.add_argument('--receipt', type=Path, required=True)
args = parser.parse_args()
manifest = pf.verify(args.manifest.resolve())
import psutil
receipt = json.loads(args.receipt.read_text(encoding='utf-8-sig'))
manifest_hash = hashlib.sha256(args.manifest.read_bytes()).hexdigest()
if receipt['manifest_sha256'] != manifest_hash or receipt['policy'] != manifest['policy'] or receipt['port'] != args.port:
    raise RuntimeError('server receipt mismatch')
process = psutil.Process(args.server_pid)
command = process.cmdline()
if (not any(x == 'eval.implementation_server' or x.endswith('fault_server.py') for x in command)
        or str(args.manifest.resolve()).lower() not in [x.lower() for x in command]
        or str(args.receipt.resolve()).lower() not in [x.lower() for x in command]):
    raise RuntimeError('server command identity mismatch')
if not any(c.status == psutil.CONN_LISTEN and c.laddr.port == args.port and c.laddr.ip == '127.0.0.1'
           for c in process.net_connections(kind='tcp')):
    raise RuntimeError('verified process does not own loopback listener')
if args.case in ('semantic', 'concurrent'):
    if not args.id or args.id not in manifest['ids']:
        raise ValueError('semantic input must be explicitly named in manifest')
    examples, _ = pf.selected_examples(manifest['split'], [args.id])
    text = examples[0]['input']['text']
else:
    text = {'heading': '1.', 'chunk': ('neutral ' * 1500)[:12000],
            'limit': ('neutral ' * 12500)[:100000],
            'over': ('neutral ' * 12501)[:100001],
            'many_sections': ''.join(f'{i}. ' + 'neutral ' * 100 + '\n' for i in range(1, 121)),
            'sections32': ''.join(f'{i}. ' + 'neutral ' * 100 + '\n' for i in range(1, 33)),
            'sections33': ''.join(f'{i}. ' + 'neutral ' * 100 + '\n' for i in range(1, 34))}[args.case]

def request(_):
    data = json.dumps({'text': text}).encode()
    req = urllib.request.Request(f'http://127.0.0.1:{args.port}{args.endpoint}', data=data,
                                 headers={'Content-Type': 'application/json'}, method='POST')
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=80) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as exc:
        status, raw = exc.code, exc.read()
    except Exception as exc:
        return {'elapsed_ms': round((time.perf_counter()-start)*1000, 3), 'error': type(exc).__name__}
    elapsed = round((time.perf_counter()-start)*1000, 3)
    try:
        body = json.loads(raw)
    except ValueError:
        body = {'non_json_sha256': hashlib.sha256(raw).hexdigest()}
    return {'elapsed_ms': elapsed, 'status': status, 'body': body}

def memory():
    if args.server_pid is None:
        return None
    import psutil
    process = psutil.Process(args.server_pid)
    vm = psutil.virtual_memory()
    return {'server_rss_bytes': process.memory_info().rss, 'system_available_bytes': vm.available}

before = memory()
started = time.perf_counter()
with concurrent.futures.ThreadPoolExecutor(max_workers=4 if args.case == 'concurrent' else 1) as pool:
    results = list(pool.map(request, range(4 if args.case == 'concurrent' else 1)))
record = {'manifest_sha256': hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
          'probe_sha256': PROBE_HASH,
          'policy': manifest['policy'], 'endpoint': args.endpoint, 'case': args.case,
          'server_pid': args.server_pid, 'server_command': command, 'receipt': receipt,
          'memory_before': before, 'memory_after': memory(),
          'concurrency_scope': 'warm process only' if args.case == 'concurrent' else None,
          'id': args.id, 'input_chars': len(text), 'input_sha256': hashlib.sha256(text.encode()).hexdigest(),
          'wall_ms': round((time.perf_counter()-started)*1000, 3), 'results': results}
with args.output.open('x', encoding='utf-8') as stream:
    json.dump(record, stream, indent=2, ensure_ascii=False)
    stream.write('\n')
