
"""Apply one mutation to pipeline/defects.py, run the reliability suites, restore. Prints caught/missed per mutation."""
import subprocess, sys, pathlib
P = pathlib.Path('pipeline/defects.py'); orig = P.read_text()
M = {
 'radius_shrunk': ('RESAMPLE_RADIUS = 0.10', 'RESAMPLE_RADIUS = 0.05'),
 'gate_absent_lenient': ('return "absent" if gate == "not_applicable" and p >= CUTS["not_applicable"] else "insufficient_context"', 'return "absent" if gate != "assessable" else "insufficient_context"'),
 'no_soundness_check': ('            assert_sound(findings, {', '            0 and assert_sound(findings, {'),
 'tie_not_conservative': ('            decision = conservative\n', '            pass\n'),
 'state_extra_key': ('"authorities": authorities}', '"authorities": authorities, "symbolic_checks": {}}'),
 'argmax_unchecked': ('    if probs[value] < max(probs.values()):', '    if False:'),
 'radius_ignores_margin': ('    return min(abs(ps[0] - cut), (ps[0] - ps[1]) / 2 if len(ps) > 1 else 0.0)', '    return abs(ps[0] - cut)'),
 'cut_moved': ('"location": 0.5', '"location": 0.4'),
 'resample_separate_calls': ('            extra = self.ask(state, batch)\n', '            extra = self.ask(state, batch); self.ask(state, {k: questions[k] for k in borderline})\n'),
 'mean_not_order_invariant': ('    return {"choice": max(labels, key=lambda l: (probs[l], l)), "probabilities": probs}', '    return {"choice": samples[0]["choice"], "probabilities": probs}'),
}
tests = ['pipeline/tests/test_reliability_redesign.py', 'pipeline/tests/test_reliability_failbefore.py', 'pipeline/tests/test_defect_applicability_vote.py', 'pipeline/tests/test_grounded_location_vote.py']
try:
    for name, (a, b) in M.items():
        assert orig.count(a) == 1, name
        P.write_text(orig.replace(a, b))
        r = subprocess.run([sys.executable, '-m', 'pytest', *tests, '-q', '-x', '--no-header', '-p', 'no:cacheprovider'], capture_output=True, text=True)
        fails = [l.split('::')[-1].split(' ')[0] for l in r.stdout.splitlines() if l.startswith('FAILED')]
        print(f"{name}: {'CAUGHT' if r.returncode else 'MISSED'} {fails[:2]}")
finally:
    P.write_text(orig)
