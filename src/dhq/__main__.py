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
    qp = sub.add_parser("quality", help="data-quality counts over the whole raw store, per year, written to --out")
    qp.add_argument("--dir", default="data/nse_index")
    qp.add_argument("--out", default="research/data_quality.json")
    lv = sub.add_parser("verify-ledger", help="verify the hash chain of the sealed ledger (exit 1 if anything is wrong)")
    lv.add_argument("--dir", default="ledger")
    args = ap.parse_args(argv)
    if args.cmd == "verify-ledger":
        from pathlib import Path
        from .live.ledger import verify
        problems = verify(Path(args.dir))
        print("\n".join(problems) if problems else "ledger chain intact")
        return 1 if problems else 0
    if args.cmd == "quality":
        import json
        from collections import defaultdict
        from pathlib import Path
        from .data.contracts import load_day, trading_calendar
        from .data.quality import quality_report
        d, per_year = Path(args.dir), defaultdict(lambda: defaultdict(int))
        days = trading_calendar(d)
        for day in days:
            q = quality_report(load_day(d / f"{day.isoformat()}.csv"))
            for k, v in q.items():
                per_year[str(day.year)][k] += v
            per_year[str(day.year)]["days"] += 1
        total = defaultdict(int)
        for y in per_year.values():
            for k, v in y.items():
                total[k] += v
        out = {"first_day": days[0].isoformat(), "last_day": days[-1].isoformat(), "total": dict(total), "per_year": {y: dict(v) for y, v in sorted(per_year.items())}}
        Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
        print(json.dumps(out["total"]))
        return 0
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
        from .holdout import PRE_END, PRE_START
        print(f"locked periods: {PRE_START} to {PRE_END} (backward) and {HOLDOUT_START} to {HOLDOUT_END}; today ({date.today()}) is {'inside' if in_holdout(date.today()) else 'outside'} them")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
