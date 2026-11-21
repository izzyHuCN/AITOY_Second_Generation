"""Keep independent/mechanical report writes inside their assigned outputs."""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def output_dir(default):
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    target = (args.out if args.out else default).resolve()
    allowed = [(ROOT/'harness/en-holiday-verify-001').resolve(), Path(__file__).resolve().parent]
    if not any(target == p or target.is_relative_to(p) for p in allowed):
        raise ValueError('Review output outside assigned directories')
    target.mkdir(parents=True, exist_ok=True)
    return target
