
import json, sys, collections
sys.path.insert(0, '.')
exec(open(sys.argv[1]).read().split('ex = None')[0])
tab = collections.Counter(); sample = None; per_rule = collections.Counter()
SIG = {'TERM_NOTICE_MISMATCH': lambda f: f['notice_periods'].get('shorter_or_immediate_than_brief'),
       'TERM_CURE_CONFLICT': lambda f: f['statutory_and_drafting_signals'].get('cure_conflict_hint'),
       'UCC_MERCHANTABILITY_LANGUAGE': lambda f: f['statutory_and_drafting_signals'].get('has_as_is') and not f['statutory_and_drafting_signals'].get('has_merchantability'),
       'UCC_REMEDY_NOT_EXCLUSIVE': lambda f: not f['statutory_and_drafting_signals'].get('has_express_exclusivity')}
for cid, c in cases.items():
    parts = clauses(c['text'])
    f = extract_symbolic_facts(c['text'], c.get('brief', ''), parts, jurisdiction=c.get('jurisdiction', ''), facts=c.get('facts') or {})
    truth_rules = {l['rule_id'] for l in gold[cid]['labels'] if l['status'] == 'present'}
    labelled = {l['rule_id'] for l in gold[cid]['labels']}
    for rule, sig in SIG.items():
        if rule not in labelled: continue
        tab[(rule, bool(sig(f)), rule in truth_rules)] += 1
    if sample is None and f['notice_periods']['clauses']: sample = f['notice_periods']['clauses'][:1]
out = collections.defaultdict(dict)
for (r, s, t), n in tab.items(): out[r][f"signal={s},gold_present={t}"] = n
print(json.dumps({'by_rule_case_level': out, 'clause_item': sample}, indent=0)[:2500])
