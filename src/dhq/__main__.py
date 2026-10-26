"""CLI: python -m dhq <command>. Commands are added milestone by milestone (research/ROADMAP.md)."""
from __future__ import annotations

import argparse
from datetime import date

from . import __version__
from .holdout import HOLDOUT_END, HOLDOUT_START, in_holdout


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="dhq", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("version", help="print the package version")
    sub.add_parser("holdout-status", help="show the locked holdout period and whether today is inside it")
    args = ap.parse_args(argv)
    if args.cmd == "version":
        print(__version__)
    elif args.cmd == "holdout-status":
        print(f"locked holdout: {HOLDOUT_START} to {HOLDOUT_END}; today ({date.today()}) is {'inside' if in_holdout(date.today()) else 'outside'} it")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
