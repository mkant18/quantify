"""Exposed dev/validation regression against the previous locked candidate.

The original final is deliberately unreachable. The only adaptation to the
existing runner is its immutable baseline commit; its original file is unchanged.
"""
import argparse
from eval import api_eval
from eval.wording_eval import LOCKED_BASELINE


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', required=True)
    parser.add_argument('--split', choices=['dev', 'val'], required=True)
    parser.add_argument('--tag', choices=['baseline', 'candidate'], required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    args.modes = ','.join(api_eval.DEFAULT_MODES)
    args.limit = args.lock = None
    api_eval.BASELINE_COMMIT = LOCKED_BASELINE
    api_eval.run(args)
