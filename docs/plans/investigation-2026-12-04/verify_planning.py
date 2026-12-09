"""Read-only planning verification; no application import, inference, or campaign run."""
from pathlib import Path
import importlib.util
import importlib.metadata
import json
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from eval import api_eval as ev

E = ROOT / 'docs/evidence/2026-12-04-wording'
read = lambda p: json.loads(p.read_text(encoding='utf-8'))
git = lambda *args, root=ROOT: subprocess.check_output(['git', '-C', str(root), *args]).decode().strip()
lock = read(E / 'challenge-lock-repaired.json')
history = read(E / 'challenge-resume-history.json')
checks = {}
details = {}
for role in ('candidate', 'baseline'):
    frozen = lock[role]
    source = Path(frozen['source_root'])
    files = ev.source_files(source)
    actual = ev.digest(files)
    checks[role + '_source'] = actual == frozen['source_sha256']
    details[role] = {'head': git('rev-parse', 'HEAD', root=source), 'source_sha256': actual,
                     'file_count': len(files), 'changed_files': [p for p in sorted(set(files) | set(frozen['source_files']))
                        if files.get(p) != frozen['source_files'].get(p)]}
checks['baseline_head'] = details['baseline']['head'] == lock['baseline']['head']
checks['baseline_clean'] = not git('status', '--porcelain', root=Path(lock['baseline']['source_root']))
fp = ev.evaluator_fingerprint(ROOT)
checks['evaluator'] = fp['sha256'] == lock['candidate']['evaluator_sha256']
details['evaluator'] = {'sha256': fp['sha256'], 'file_count': len(fp['files'])}
models = ev.model_fingerprints(ROOT)
checks['models'] = models == lock['candidate']['models']
details['models'] = {'sha256': models['sha256'], 'file_count': len(models['files']),
                     'encoder_backend': models['encoder_backend'], 'embedder_model': models['embedder_model']}
checks['original_lock'] = ev.file_hash(E / 'challenge-lock.json') == history['previous_lock_sha256']
checks['original_parent_marker'] = ev.file_hash(E / 'challenge.started') == history['previous_marker_sha256']
checks['resume_history'] = ev.file_hash(E / 'challenge-resume-history.json') == lock['resume']['history_sha256']
for name in ('challenge-resumed.started', 'challenge-baseline.started', 'challenge-candidate.started'):
    checks[name] = read(E / name)['lock_sha256'] == ev.digest(lock)
checks['original_attempts_empty'] = (E / 'paired-challenge-attempts').is_dir() and not any((E / 'paired-challenge-attempts').iterdir())
checks['challenge_query_bytes'] = ev.file_hash(Path(lock['queries_path'])) == lock['queries_sha256']
checks['challenge_label_bytes'] = ev.file_hash(Path(lock['label_overlay_path'])) == lock['label_overlay_sha256']
for name in ('final-baseline.started', 'final-candidate.started'):
    checks[name] = (ROOT / 'eval/results' / name).is_file()
details['custody_hashes'] = {str(p.relative_to(ROOT)): ev.file_hash(p) for p in [
    E / 'budget.json', E / 'challenge-lock.json', E / 'challenge-lock-repaired.json',
    E / 'challenge-resume-history.json', E / 'challenge.started', E / 'challenge-resumed.started',
    E / 'challenge-baseline.started', E / 'challenge-candidate.started',
    ROOT / 'eval/results/final-baseline.started', ROOT / 'eval/results/final-candidate.started',
    ROOT / 'docs/evidence/2026-12-04-continuation/final-lock.json']}
budget = read(E / 'budget.json')
checks['budget_exhausted'] = budget['total_charged'] == budget['ceiling'] == 200 and budget['remaining'] == 0
details['budget'] = {k: budget[k] for k in ('ceiling', 'total_charged', 'remaining', 'new_excluded_but_charged')}
details['remote_head'] = git('ls-remote', 'origin', 'refs/heads/codex/improve-wording-retrieval').split()[0]
checks['remote_matches_local'] = details['remote_head'] == details['candidate']['head']
details['branch'] = git('branch', '--show-current')
details['python'] = {'executable': sys.executable, 'version': platform.python_version()}
details['packages'] = {}
for package in ('fastapi', 'pydantic', 'psycopg', 'pgvector', 'numpy', 'torch', 'transformers',
                'sentence-transformers', 'onnxruntime', 'tokenizers', 'pytest', 'httpx'):
    try:
        details['packages'][package] = importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        details['packages'][package] = 'missing'
try:
    import psycopg
    with psycopg.connect('postgresql://quantify:quantify@localhost:5432/quantify', autocommit=True,
                         options='-c default_transaction_read_only=on -c statement_timeout=10000', connect_timeout=5) as conn:
        checks['index_connection_read_only'] = conn.execute('SHOW transaction_read_only').fetchone()[0] == 'on'
        index = ev.index_fingerprint(conn)
    checks['local_index'] = index == lock['candidate']['index']
    details['index'] = index
except Exception as exc:
    checks['local_index'] = False
    details['index_error_type'] = type(exc).__name__

spec = importlib.util.spec_from_file_location('saved_summary', E / 'summarize_results.py')
summary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(summary)
saved = read(E / 'results-summary.json')
metrics = {}
for arm in ('baseline', 'candidate'):
    rows = []
    for name in ('paired-dev-v4.json', 'paired-extra-v3.json', 'paired-challenge-resumed.json'):
        rows.extend(read(E / name)[arm]['requests'])
    for split in ('dev', 'val'):
        suffix = '-v2' if arm == 'candidate' else ''
        rows.extend(read(E / f'exposed-{arm}-{split}{suffix}.json')['requests'])
    metrics[arm] = summary.request_metrics(rows)
    checks[arm + '_saved_metrics'] = metrics[arm] == saved['per_arm_selected_request_metrics'][arm]
details['recomputed_selected_metrics'] = metrics
result = {'scope': 'Read-only files, package metadata, live Git remote and local index SELECTs; zero inference/API requests. Original summary main() was not executed because it overwrites frozen results.',
          'checks': checks, 'details': details}
target = OUT / 'baseline-verification.json'
target.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'artifact': str(target), 'passed': sum(checks.values()), 'total': len(checks),
                  'failed': [k for k,v in checks.items() if not v], 'source_sha256': details['candidate']['source_sha256'],
                  'evaluator_sha256': fp['sha256'], 'models_sha256': models['sha256']}, indent=2))
