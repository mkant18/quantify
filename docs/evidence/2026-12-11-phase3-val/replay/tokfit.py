
import json, glob, sys
xs = []
for f in sorted(glob.glob(sys.argv[1] + '/*.json')):
    r = json.load(open(f))['response']; u = r.get('usage') or {}
    t = u.get('input_tokens') or u.get('prompt_tokens') or u.get('total_tokens')
    a = r.get('answers') or r.get('results') or {}
    if t: xs.append((len(a), t))
n = len(xs); mx = sum(x for x, _ in xs) / n; my = sum(y for _, y in xs) / n
b = sum((x - mx) * (y - my) for x, y in xs) / sum((x - mx) ** 2 for x, _ in xs); a = my - b * mx
single = sorted(y for x, y in xs if x <= 2)
print(json.dumps({'n': n, 'per_call': round(a), 'per_question': round(b, 1), 'keys': list(json.load(open(sorted(glob.glob(sys.argv[1] + '/*.json'))[0]))['response'].keys()),
  'median_tokens_calls_le2q': single[len(single)//2] if single else None, 'total': sum(y for _, y in xs)}))
