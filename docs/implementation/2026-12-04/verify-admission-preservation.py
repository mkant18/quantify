from copy import deepcopy
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path('docs/implementation/2026-12-04')
RUNS = ROOT / 'runs'
COMPARISON_OUT = ROOT / 'protected-comparison-admission-03.json'
PRESERVATION_OUT = ROOT / 'preservation-check-final-03.json'
PROTECTED = [
    'matched', 'pattern_id', 'clause_type', 'rate', 'severity', 'caveats',
    'covariates_adjusted', 'sources', 'matching_method', 'encoder_classification',
    'verification', 'unusual_wording', 'exemplar', 'similarity', 'margin',
    'alternatives', 'model_run',
]
IDENTITY_FIELDS = [
    'id', 'group_id', 'task', 'lane', 'mechanism', 'polarity', 'mode',
    'endpoint', 'input_sha256', 'first_request_in_mode',
]
LOOKUP_EXCLUSIONS = {'spend', 'trace', 'plain', 'plain_run'}
ANALYZE_COUNTS = ('total_clauses', 'flagged_count', 'abstained_count')
CLAUSE_FIELDS = ('text', 'position', 'heading', 'matched')


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def load_jsonl(path):
    with Path(path).open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream if line.strip()]


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def equal(left, right):
    return canonical(left) == canonical(right)


def identity(row):
    return tuple(row.get(field) for field in IDENTITY_FIELDS)


def safe_identity(row):
    return {field: row.get(field) for field in IDENTITY_FIELDS}


def select_fields(value, fields):
    return {key: value[key] for key in fields if key in value}


def clause_projection(clauses):
    if not isinstance(clauses, list):
        return clauses
    result = []
    for clause in clauses:
        if 'flags' in clause:
            raise ValueError('/analyze capture uses unexpected plural clause flags')
        projection = select_fields(clause, CLAUSE_FIELDS)
        if 'flag' in clause:
            flag = clause['flag']
            projection['flag'] = select_fields(flag, PROTECTED) if isinstance(flag, dict) else flag
        result.append(projection)
    return result


def response_projection(row):
    response = row['response']
    endpoint = row['endpoint']
    if endpoint == '/lookup':
        return {key: value for key, value in response.items() if key not in LOOKUP_EXCLUSIONS}
    if endpoint == '/analyze':
        projection = {'counts': select_fields(response, ANALYZE_COUNTS)}
        if 'clauses' in response:
            projection['clauses'] = clause_projection(response['clauses'])
        return projection
    if endpoint == '/score':
        return select_fields(response, PROTECTED)
    raise ValueError(f'Unexpected admission endpoint {endpoint!r}')


def check_projection():
    flag = {
        'rate': {'estimate': 0.25},
        'sources': [{'citation': 'fixture A'}],
        'encoder_classification': {'label': 'fixture A'},
    }
    analyze = {'flagged_count': 1, 'clauses': [{'position': 0, 'flag': flag}]}
    score_row = {'endpoint': '/score', 'response': flag}
    analyze_row = {'endpoint': '/analyze', 'response': analyze}

    def detected(row, change):
        updated = deepcopy(row)
        change(updated['response'])
        return not equal(response_projection(row), response_projection(updated))

    checks = {}
    for endpoint, row in (('score', score_row), ('analyze_flag', analyze_row)):
        for field, value in (
            ('rate', {'estimate': 0.5}),
            ('sources', [{'citation': 'fixture B'}]),
            ('encoder_classification', {'label': 'fixture B'}),
        ):
            def mutate(response):
                target = response if endpoint == 'score' else response['clauses'][0]['flag']
                target[field] = value

            checks[f'{endpoint}_{field}_mutation_detected'] = detected(row, mutate)
    checks['analyze_count_mutation_detected'] = detected(
        analyze_row, lambda response: response.update(flagged_count=2)
    )
    checks['analyze_missing_vs_null_count_distinguished'] = detected(
        analyze_row, lambda response: response.update(abstained_count=None)
    )
    checks['analyze_flag_missing_vs_null_field_distinguished'] = detected(
        analyze_row, lambda response: response['clauses'][0]['flag'].update(severity=None)
    )
    checks['score_missing_vs_null_field_distinguished'] = detected(
        score_row, lambda response: response.update(severity=None)
    )
    if not all(checks.values()):
        raise AssertionError(f'Projection self-check failed: {checks}')
    return checks


def run_compare(name):
    folder = RUNS / name
    baseline = load_jsonl(folder / 'baseline.jsonl')
    candidate = load_jsonl(folder / 'candidate.jsonl')
    baseline_map = {identity(row): row for row in baseline}
    candidate_map = {identity(row): row for row in candidate}
    duplicates = {
        'baseline': len(baseline) - len(baseline_map),
        'candidate': len(candidate) - len(candidate_map),
    }
    baseline_only = sorted(baseline_map.keys() - candidate_map.keys(), key=str)
    candidate_only = sorted(candidate_map.keys() - baseline_map.keys(), key=str)
    differences = []
    counts = {
        'score_object_mismatches': 0,
        'http_status_mismatches': 0,
        'protected_response_mismatches': 0,
        'analyze_count_mismatches': 0,
        'lookup_projection_mismatches': 0,
        'clause_projection_mismatches': 0,
        'clause_projection_pairs': 0,
    }

    for key in sorted(baseline_map.keys() & candidate_map.keys(), key=str):
        left, right = baseline_map[key], candidate_map[key]
        safe = safe_identity(left)
        if not equal(select_fields(left, ('score',)), select_fields(right, ('score',))):
            counts['score_object_mismatches'] += 1
            differences.append({'identity': safe, 'kind': 'score_object'})
        if not equal(select_fields(left, ('http_status',)), select_fields(right, ('http_status',))):
            counts['http_status_mismatches'] += 1
            differences.append({'identity': safe, 'kind': 'http_status'})

        endpoint = left['endpoint']
        left_result = response_projection(left)
        right_result = response_projection(right)
        if endpoint == '/analyze':
            if not equal(left_result['counts'], right_result['counts']):
                counts['analyze_count_mismatches'] += 1
                differences.append({'identity': safe, 'kind': 'analyze_count_fields'})
            left_clauses = left_result.get('clauses')
            right_clauses = right_result.get('clauses')
            if isinstance(left_clauses, list) and isinstance(right_clauses, list):
                counts['clause_projection_pairs'] += min(len(left_clauses), len(right_clauses))
            if not equal(select_fields(left_result, ('clauses',)), select_fields(right_result, ('clauses',))):
                counts['clause_projection_mismatches'] += 1
                differences.append({'identity': safe, 'kind': 'analyze_clause_text_position_heading_matched_protected_flag'})
        elif endpoint == '/lookup':
            if not equal(left_result, right_result):
                counts['lookup_projection_mismatches'] += 1
                differences.append({'identity': safe, 'kind': 'lookup_response_projection'})
        elif not equal(left_result, right_result):
            counts['protected_response_mismatches'] += 1
            differences.append({'identity': safe, 'kind': 'protected_response_fields'})

    paired = json.loads((folder / 'paired.json').read_text(encoding='utf-8'))
    grouped = paired.get('grouped', [])
    nonzero_gains = [
        {key: group.get(key) for key in ('lane', 'mode', 'endpoint', 'paired_gain')}
        for group in grouped if group.get('paired_gain') not in (None, 0, 0.0)
    ]
    safety_errors = paired.get('new_safety_errors', [])
    unique_inputs = {
        'baseline_ids': len({row.get('id') for row in baseline}),
        'candidate_ids': len({row.get('id') for row in candidate}),
        'baseline_input_sha256': len({row.get('input_sha256') for row in baseline}),
        'candidate_input_sha256': len({row.get('input_sha256') for row in candidate}),
    }
    unique_inputs['id_count_matches'] = unique_inputs['baseline_ids'] == unique_inputs['candidate_ids']
    unique_inputs['input_sha256_count_matches'] = unique_inputs['baseline_input_sha256'] == unique_inputs['candidate_input_sha256']
    passed = (
        len(baseline) == len(candidate)
        and not any(duplicates.values())
        and not baseline_only and not candidate_only
        and unique_inputs['id_count_matches'] and unique_inputs['input_sha256_count_matches']
        and not differences and not safety_errors and not nonzero_gains
    )
    return {
        'run': name,
        'raw_jsonl_sha256': {
            'baseline': sha(folder / 'baseline.jsonl'),
            'candidate': sha(folder / 'candidate.jsonl'),
        },
        'request_rows': {
            'baseline': len(baseline), 'candidate': len(candidate),
            'paired_identity_count': len(baseline_map.keys() & candidate_map.keys()),
            'identity_fields': IDENTITY_FIELDS,
            'duplicate_identities': duplicates,
            'unpaired': {
                'baseline_only': [safe_identity(baseline_map[key]) for key in baseline_only],
                'candidate_only': [safe_identity(candidate_map[key]) for key in candidate_only],
            },
            'unique_inputs': unique_inputs,
        },
        'comparison': {
            'protected_fields': PROTECTED,
            'analyze_count_fields_compared': ANALYZE_COUNTS,
            'clause_fields_compared': (*CLAUSE_FIELDS, 'flag'),
            'lookup_exclusions': sorted(LOOKUP_EXCLUSIONS),
            **counts,
            'differences': differences,
        },
        'paired_summary': {
            'grouped_count': len(grouped),
            'nonzero_paired_gain_count': len(nonzero_gains),
            'nonzero_paired_gains': nonzero_gains,
            'new_safety_errors_count': len(safety_errors),
            'new_safety_errors': safety_errors,
        },
        'passed': passed,
    }


if COMPARISON_OUT.exists() or PRESERVATION_OUT.exists():
    raise FileExistsError('Refusing to overwrite a prior report; -03 output path already exists.')
comparison = {
    'scope': 'Exposed admission runs only; raw JSONL hashes recorded; values withheld in mismatch summaries; no models or browser.',
    'projection_self_checks': check_projection(),
    'checked_runs': [run_compare('dispatch-dev-admission-01'), run_compare('dispatch-val-admission-01')],
}
comparison['passed'] = all(run['passed'] for run in comparison['checked_runs'])

# Hash-only preservation recheck. File contents are streamed only into SHA-256.
integrity = json.loads((ROOT / 'baseline-integrity.json').read_text(encoding='utf-8'))
baseline_root = Path(integrity['baseline_root'])
expected_files = integrity['preserved_files']
changed, missing = [], []
for relative, expected_hash in expected_files.items():
    path = baseline_root / Path(relative)
    if not path.is_file():
        missing.append(relative)
    elif sha(path) != expected_hash:
        changed.append(relative)
source_changed = []
for relative, expected_hash in integrity['source_files'].items():
    path = baseline_root / Path(relative)
    if not path.is_file() or sha(path) != expected_hash:
        source_changed.append(relative)

baseline_head = subprocess.check_output(['git', '-C', str(baseline_root), 'rev-parse', 'HEAD'], text=True).strip()
candidate_head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
candidate_branch = subprocess.check_output(['git', 'branch', '--show-current'], text=True).strip()
expected_candidate_head = 'df7fd00e66e747027f5a657656754d2905daafd6'
frozen_commit_exists = subprocess.run(
    ['git', '-C', str(baseline_root), 'cat-file', '-e', integrity['frozen_application_commit'] + '^{commit}'],
    capture_output=True,
).returncode == 0
frozen_app_tree_matches = subprocess.run(
    ['git', '-C', str(baseline_root), 'diff', '--quiet', integrity['frozen_application_commit'], '--', 'api', 'pipeline', 'web'],
).returncode == 0
preservation = {
    'checked_files': len(expected_files),
    'baseline_source_root': str(baseline_root),
    'expected_baseline_head': integrity['baseline_head'],
    'observed_baseline_head': baseline_head,
    'baseline_head_matches': baseline_head == integrity['baseline_head'],
    'frozen_application_commit': integrity['frozen_application_commit'],
    'frozen_application_commit_exists': frozen_commit_exists,
    'frozen_application_tree_matches_expected_commit': frozen_app_tree_matches,
    'candidate_worktree': 'M:/Coding_Projects/quantify/.worktrees/substantial-improvement',
    'candidate_branch': candidate_branch,
    'candidate_head': candidate_head,
    'expected_candidate_head': expected_candidate_head,
    'changed': changed,
    'missing': missing,
    'frozen_source_changed': source_changed,
    'paid_calls': 0,
    'historical_campaigns_rerun': False,
    'hash_only': True,
    'reserved_data_opened': False,
    'passed': (
        len(expected_files) == 241 and not changed and not missing and not source_changed
        and baseline_head == integrity['baseline_head'] and frozen_commit_exists and frozen_app_tree_matches
        and candidate_branch == 'codex/substantial-improvement' and candidate_head == expected_candidate_head
    ),
}

for output, report in ((COMPARISON_OUT, comparison), (PRESERVATION_OUT, preservation)):
    with output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write('\n')
print(json.dumps({
    'comparison_passed': comparison['passed'],
    'runs': [{
        'run': run['run'], 'rows': run['request_rows'],
        'mismatches': {key: value for key, value in run['comparison'].items() if key.endswith('_mismatches')},
        'clause_projection_pairs': run['comparison']['clause_projection_pairs'],
        'nonzero_paired_gain_count': run['paired_summary']['nonzero_paired_gain_count'],
        'new_safety_errors_count': run['paired_summary']['new_safety_errors_count'],
        'passed': run['passed'],
    } for run in comparison['checked_runs']],
    'preservation': preservation,
}, indent=2))
