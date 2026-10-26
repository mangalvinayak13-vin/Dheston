"""Print the headline results from the files already stored in results/ (no data download, no fitting, under a second).

    python3 -m dh2.demo

Every number is read from a CSV in results/, never typed in here. Add --open to open the summary figure.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "results" / "tables"
STRONG = ROOT / "results" / "benchmark_strong" / "summary.csv"
FIGURE = ROOT / "results" / "figures" / "01_summary_panel.png"


def headline() -> pd.DataFrame:
    """Next-day forecast error on the test period, one row per method (vol points, lower is better)."""
    return pd.read_csv(TABLES / "forecast_scores.csv")


def benchmark_ladder() -> pd.DataFrame:
    """Model minus benchmark against each benchmark, all quotes (negative = model better)."""
    s = pd.read_csv(STRONG)
    return s[s["quotes"] == "all"]


def show() -> None:
    h = headline()
    days = int(h["n_test_days"].iloc[0])
    print(f"Next-day forecast of the NIFTY 50 implied-volatility surface, {days} test days (error in volatility points, lower is better)\n")
    print(f"  {'method':<28}{'error':>8}   95% interval")
    for _, r in h.iterrows():
        print(f"  {r['label']:<28}{r['test_mean']:>8.3f}   [{r['test_mean_ci_lo']:.3f}, {r['test_mean_ci_hi']:.3f}]")
    print("\nModel (jump model + yesterday's misfit) minus each benchmark, all quotes (negative = model better):\n")
    print(f"  {'benchmark':<38}{'difference':>11}   95% interval          verdict")
    for _, r in benchmark_ladder().iterrows():
        print(f"  {r['benchmark']:<38}{r['model_minus_benchmark']:>+11.4f}   [{r['ci95_lo']:+.4f}, {r['ci95_hi']:+.4f}]   {r['verdict']}")
    print("\nSources: results/tables/forecast_scores.csv, results/benchmark_strong/summary.csv. The tuned linear wing ties the model overall;")
    print("the model's gain is at strikes yesterday did not quote. Full report: RESULTS.md.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--open", action="store_true", help="also open results/figures/01_summary_panel.png")
    args = ap.parse_args(argv)
    try:
        show()
    except FileNotFoundError as e:
        print(f"missing result file: {e.filename}\nThis demo only reads files stored in the repository; check that the clone is complete.", file=sys.stderr)
        return 1
    if args.open:
        subprocess.run(["open" if sys.platform == "darwin" else "xdg-open", str(FIGURE)], check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
