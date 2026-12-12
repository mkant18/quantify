"""Import independently reviewed clause analogies, without asserting contract identity.

python -m pipeline.ingest.analogous_litigation --directory docs/research/litigation-2026-12-03/analogous
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from psycopg.types.json import Jsonb

from pipeline.ingest.litigation_research import public_url, validate_record
from pipeline.ingest.loaders.common import upsert_source

MONEY_STATUS = {'claimed', 'historical', 'affirmed', 'reported_paid', 'contract_term', 'unreconciled'}

def record_hash(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def resolve_clause(conn, link):
    """Ids in a reviewed case file go stale when the graph is rebuilt; the reviewed identity
    (non-corpus contract external id, clause type, exact quote) does not. Keep the recorded id while it
    still carries that identity, else accept exactly one clause that does; anything else fails closed."""
    identity = (link['contract_external_id'], link['clause_type'], link['clause_quote'])
    rows = conn.execute(
        'SELECT c.id,c.contract_id,c.id=%s FROM clause_instance c JOIN contract t ON t.id=c.contract_id '
        'WHERE t.external_id=%s AND c.clause_type=%s AND c.text=%s AND NOT t.is_corpus',
        (link['clause_id'], *identity)).fetchall()
    same = [r for r in rows if r[2] and r[1] == link['contract_id']]
    match = same or (rows if len(rows) == 1 else [])
    if not match:
        raise ValueError(f"clause identity/text mismatch: {link['clause_id']}")
    return {'clause_id': match[0][0], 'contract_id': match[0][1]}


def ingest(conn, cases, reviews, directory=Path('.')):
    """Caller owns the transaction; unreviewed proposals do not enter the graph."""
    checked = {r['case_key']: r for r in reviews}
    seen = set()
    counts = {'cases': 0, 'clause_links': 0}
    for case in cases:
        key = case['case_key']
        if key in seen:
            raise ValueError('duplicate analogous case key')
        seen.add(key)
        review = checked.get(key)
        if review and review.get('disposition') == 'withhold':
            if not review.get('checked_at') or not review.get('source_observation'):
                raise ValueError('withholding an analogy requires a recorded review')
            conn.execute("UPDATE analogous_litigation_evidence SET verification=%s,imported_at=now() WHERE record->>'case_key'=%s",
                         (Jsonb(review), key))
            continue
        if not review or review.get('disposition') != 'publish':
            continue
        if (review.get('record_sha256') != record_hash(case) or not review.get('checked_at')
                or not review.get('source_observation') or review.get('source_url') != case.get('source_url')):
            raise ValueError('independent analogy review missing or content changed')
        urls = {s['url'] for s in case['sources'] if public_url(s.get('url'))}
        if case['source_url'] not in urls or not any(
                s['url'] == case['source_url'] and s.get('kind') in {'opinion', 'court_order'} for s in case['sources']):
            raise ValueError('analogy requires a primary judicial source')
        if not all(case.get(k) for k in ('case_name', 'court', 'decision_date', 'issue', 'holding', 'posture', 'finality', 'limitations')) or not (case.get('docket') or case.get('citation')):
            raise ValueError('case identity, holding, posture and limitations required')
        validate_record({'contract_id': 1, 'status': 'candidate_match', 'queries': case['queries'], 'cases': [case]})
        for amount in case.get('amounts', []):
            if amount.get('status') not in MONEY_STATUS or not amount.get('basis'):
                raise ValueError('monetary events require explicit procedural/payment status and basis')
            if (amount['kind'] == 'paid') != (amount['status'] == 'reported_paid'):
                raise ValueError('reported payment must be explicit; an award is not payment')
        links = case['links']
        if not links or len({l['clause_id'] for l in links}) != len(links):
            raise ValueError('distinct concrete clause links required')
        links = [{**link, **resolve_clause(conn, link)} for link in links]
        if len({l['clause_id'] for l in links}) != len(links):
            raise ValueError('distinct concrete clause links required')
        for link in links:
            if not link.get('similarity_basis') or not link.get('material_differences'):
                raise ValueError('specific analogy and material differences required')
        text = None
        if review.get('source_text_path'):
            path = directory / review['source_text_path']
            content = path.read_bytes()
            if hashlib.sha256(content).hexdigest() != review.get('source_text_sha256'):
                raise ValueError('judicial text hash changed')
            text = content.decode('utf-8')
        sid = upsert_source(conn, 'analogous_litigation_research', case['source_url'],
                            reliability='primary judicial source; clause analogy is a research judgment')
        did = conn.execute(
            'INSERT INTO dispute (source_id,forum,docket,decision_text) VALUES (%s,%s,%s,%s) '
            'ON CONFLICT (forum,docket) DO UPDATE SET decision_text=CASE WHEN dispute.source_id=EXCLUDED.source_id '
            'THEN COALESCE(EXCLUDED.decision_text,dispute.decision_text) '
            'ELSE COALESCE(dispute.decision_text,EXCLUDED.decision_text) END '
            'RETURNING id', (sid, case['court'], case.get('docket') or 'source:' + hashlib.sha256(case['source_url'].encode()).hexdigest()[:24], text)).fetchone()[0]
        superseded = {**review, 'disposition': 'withhold',
                      'source_observation': 'Comparison removed by the current case review. ' + review['source_observation']}
        conn.execute("UPDATE analogous_litigation_evidence SET verification=%s,imported_at=now() "
                     "WHERE record->>'case_key'=%s AND (dispute_id<>%s OR NOT(clause_id=ANY(%s)))",
                     (Jsonb(superseded), key, did, [link['clause_id'] for link in links]))
        for link in links:
            record = {k: v for k, v in case.items() if k != 'links'}
            record.update(link)
            conn.execute(
                'INSERT INTO analogous_litigation_evidence (dispute_id,clause_id,record,verification) VALUES (%s,%s,%s,%s) '
                'ON CONFLICT (dispute_id,clause_id) DO UPDATE SET record=EXCLUDED.record,verification=EXCLUDED.verification,imported_at=now()',
                (did, link['clause_id'], Jsonb(record), Jsonb(review)))
            counts['clause_links'] += 1
        counts['cases'] += 1
    return counts


if __name__ == '__main__':
    from pipeline.db import connect
    from pipeline.ingest.migrate import migrate
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--directory', type=Path, required=True)
    args = ap.parse_args()
    cases = json.loads((args.directory / 'curated-cases.json').read_text(encoding='utf-8'))
    reviews = json.loads((args.directory / 'verified-matches.json').read_text(encoding='utf-8'))
    with connect() as conn:
        migrate(conn)
        print(json.dumps(ingest(conn, cases, reviews, args.directory)))
