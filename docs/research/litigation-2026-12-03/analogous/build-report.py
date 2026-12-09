"""Build the reviewed analogy ledger; unlinked means open work, never no analogous law."""
import csv
import json
from pathlib import Path

root = Path(__file__).resolve().parent
cases = json.loads((root / 'curated-cases.json').read_text(encoding='utf-8'))
reviews = {r['case_key']: r for r in json.loads((root / 'verified-matches.json').read_text(encoding='utf-8'))}
published = [c for c in cases if reviews[c['case_key']]['disposition'] == 'publish']
inventory = json.loads((root.parent / 'inventory.json').read_text(encoding='utf-8'))
by_contract = {}
for case in published:
    for link in case['links']:
        by_contract.setdefault(link['contract_id'], []).append((case, link))
with (root / 'coverage.csv').open('w', encoding='utf-8-sig', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['contract_id', 'external_id', 'analogy_status', 'reviewed_clause_comparisons', 'cases', 'remaining_work'])
    for c in inventory:
        links = by_contract.get(c['id'], [])
        writer.writerow([c['id'], c['external_id'], 'reviewed_comparison_linked' if links else 'not_linked_in_this_pass', len(links),
                         ' | '.join(sorted({case['case_name'] for case, _ in links})),
                         'Broader precedent, jurisdiction, exact wording and subsequent-history research remain open. No absence finding.'])
with (root / 'monetary-events.csv').open('w', encoding='utf-8-sig', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['case_key', 'case_name', 'kind', 'status', 'value', 'currency', 'approximate', 'basis', 'source_url'])
    for c in published:
        for a in c.get('amounts', []):
            writer.writerow([c['case_key'], c['case_name'], a['kind'], a['status'], a['value'], a['currency'], a.get('approximate', False), a['basis'], a['source_url']])
summary = {'cases_evaluated': len(cases), 'published_cases': len(published),
           'published_clause_links': sum(len(c['links']) for c in published), 'linked_contracts': len(by_contract),
           'unlinked_contracts_in_this_pass': len(inventory) - len(by_contract),
           'withheld_cases': [c['case_key'] for c in cases if c not in published],
           'scope': 'Specific clause analogies; different agreements and parties; not exhaustive precedent coverage or adjudicated defects.'}
(root / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
lines = ['# Analogous litigation — 3 December 2026', '',
         f"Evaluated {len(cases)} judicial cases: three Luna workers researched 18 cases and the parent added contrasting renewal authority. "
         f"Published {len(published)} cases with {summary['published_clause_links']} specific clause comparisons across {len(by_contract)} CUAD contracts. "
         'All 510 retain the earlier exact-contract search record. This selected precedent pass does not establish analogous-law coverage for every contract; '
         'the coverage CSV explicitly leaves unlinked contracts open.', '',
         'These edges compare clauses from different agreements and parties. They establish a source-backed research comparison, not that the CUAD contract was litigated, '
         'that its wording is defective, or that a decision governs it. Published comparisons were read by the parent against primary judicial text or identified judicial reproductions. '
         'Four separate cross-challenge files preserve independent objections and dispositions. Hashes bind each review to its entire curated record and retained source text.', '',
         'Kimble and MDY links were withheld for insufficiently specific shared mechanisms. Other weak links were removed: a generic revenue split, '
         'a standalone cure window, an aggregate fee cap and a resale-window provision. All drafts, source documents and rejection reasons remain inspectable. '
         'ABC v Wolf uses a nonofficial transcription; its judicial quotation is withheld pending stronger provenance. Its comparison is qualified by the contrasting official Lafarge trial decision.', '',
         'SIGA is the clearest new reported payment: its 2016 SEC filing reports USD217 million paid, including interest, fully satisfying the judgment. '
         'The approximately USD195 million judgment is included in that payment, not additional. Cincom reports an affirmed USD459,530 stipulated judgment; payment is unknown. '
         'MetLife reports an affirmed USD204,000 plus interest/costs after a larger verdict was reduced; Rang reports an affirmed USD30,000. '
         'Vacated/remanded amounts in Landsman remain historical. No claimed amount, contractual limit or award is converted into paid recovery.', '',
         '[All-contract analogy coverage](coverage.csv) · [Monetary event ledger](monetary-events.csv) · [Curated cases](curated-cases.json) · '
         '[Independent publication reviews](verified-matches.json) · [Rejected links](rejected-links.json)', '']
for c in published:
    lines += [f"## {c['case_name']}", '', f"{c['court']} · {c.get('docket') or c.get('citation')} · {c['decision_date']}", '',
              c['holding'], '', c['finality'], '',
              'Compared clauses: ' + ', '.join(f"contract {l['contract_id']} / clause {l['clause_id']} ({l['clause_type']})" for l in c['links']) + '.', '',
              'Sources: ' + '; '.join(f"[{s.get('title') or s['kind']}]({s['url']})" for s in c['sources']) + '.', '', c['limitations'], '']
(root / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
print(json.dumps(summary, indent=2))
