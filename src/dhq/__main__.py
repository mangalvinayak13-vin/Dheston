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
    mf = sub.add_parser("manifest", help="hash every raw file and print the one manifest hash (writes <dir>/MANIFEST.json with --write)")
    mf.add_argument("--dir", default="data/nse_index")
    mf.add_argument("--write", action="store_true")
    vf = sub.add_parser("verify-manifest", help="report changed, missing and added files against <dir>/MANIFEST.json")
    vf.add_argument("--dir", default="data/nse_index")
    args = ap.parse_args(argv)
    if args.cmd == "manifest":
        from pathlib import Path
        from .data.ingest import build_manifest, manifest_hash, write_manifest
        d = Path(args.dir)
        print(write_manifest(d, d / "MANIFEST.json") if args.write else manifest_hash(build_manifest(d)))
        return 0
    if args.cmd == "verify-manifest":
        from pathlib import Path
        from .data.ingest import verify_manifest
        d = Path(args.dir)
        diff = verify_manifest(d, d / "MANIFEST.json")
        print(diff)
        return 0 if not any(diff.values()) else 1
    if args.cmd == "version":
        print(__version__)
    elif args.cmd == "holdout-status":
        print(f"locked holdout: {HOLDOUT_START} to {HOLDOUT_END}; today ({date.today()}) is {'inside' if in_holdout(date.today()) else 'outside'} it")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
