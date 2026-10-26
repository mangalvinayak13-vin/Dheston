"""Where the Sealed Smile project stands against research/ROADMAP.md (read-only, standard library only).

    python3 tools/dhq_progress.py            # snapshot
    python3 tools/dhq_progress.py --tests    # also run the fast tests (takes about 40 s)

Reads: research/ROADMAP.md (status lines), research/NEXT.md, research/TRIALS.md, research/RESEARCH_LOG.md, git, the latest GitHub Actions run (if `gh` works),
and the live ledger folder when it exists. It never starts, stops or changes anything.
"""
from __future__ import annotations

import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "research"
WEEK1 = date(2026, 10, 26)
GATES = [  # (date, name), fixed by research/ROADMAP.md
    (date(2026, 11, 22), "Gate A: validation harness + honest rebaseline"),
    (date(2026, 12, 6), "Gate B: model selection"),
    (date(2026, 12, 13), "Gate C: go-live ready (holdout used, v1 frozen)"),
    (date(2026, 12, 14), "GO LIVE (first sealed ledger entry for the open)"),
    (date(2027, 1, 3), "Gate D: evidence lock (paper + model card)"),
    (date(2027, 1, 17), "Gate E: exhibit ready"),
    (date(2027, 1, 24), "Final freeze"),
    (date(2027, 2, 1), "EXHIBITION"),
]


def sh(*cmd: str, timeout: int = 20) -> str:
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        return (r.stdout or r.stderr).strip()
    except Exception as e:  # missing tool, offline, timeout
        return f"(unavailable: {e.__class__.__name__})"


def read(name: str) -> str:
    p = RES / name
    return p.read_text(encoding="utf-8") if p.exists() else ""


def week_of(today: date) -> int:
    return (today - WEEK1).days // 7 + 1


def main() -> int:
    today = date.today()
    wk = week_of(today)
    print(f"Sealed Smile (Double Heston on NIFTY options), {today:%a %d %b %Y}")
    if wk < 1:
        print("Project has not started (week 1 begins Mon 26 Oct 2026).")
    else:
        start = WEEK1 + timedelta(days=7 * (wk - 1))
        print(f"Week {min(wk, 14)} of 14 ({start:%d %b} to {start + timedelta(days=6):%d %b})" + ("  [past the exhibition]" if wk > 14 else ""))
    print()

    print("Next gates")
    shown = 0
    for d, name in GATES:
        if d >= today and shown < 3:
            print(f"  {d:%a %d %b}  in {(d - today).days:>3} days  {name}")
            shown += 1
    print()

    status = re.findall(r"^- Week (\d+): (✅|⚠️|❌) (.*)$", read("ROADMAP.md"), flags=re.M)
    counts = {"✅": 0, "⚠️": 0, "❌": 0}
    for _, mark, _ in status:
        counts[mark] += 1
    print(f"Weekly status (from ROADMAP.md): {counts['✅']} done, {counts['⚠️']} partial, {counts['❌']} not done of {len(status)}")
    for n, mark, text in status:
        if int(n) <= max(wk, 1) + 1 and int(n) <= 14:
            print(f"  Week {n}: {mark} {text[:150]}")
    print()

    trials = re.search(r"N = (\d+)", read("TRIALS.md"))
    holdout_log = RES / "HOLDOUT_ACCESS.log"
    unlocks = len(holdout_log.read_text().splitlines()) if holdout_log.exists() else 0
    print(f"Trial count for the deflated Sharpe ratio: {trials.group(1) if trials else 'unknown'}  |  holdout unlocks logged: {unlocks} (should be 0 until week 7)")
    ledger = ROOT / "ledger"
    if ledger.exists():
        days = sorted(p for p in ledger.glob("*.json"))
        print(f"Sealed ledger entries: {len(days)}" + (f" (latest {days[-1].stem})" if days else ""))
    else:
        print("Sealed ledger: not started (go-live is Mon 14 Dec)")
    print()

    print(f"Git: branch {sh('git', 'rev-parse', '--abbrev-ref', 'HEAD')}, {len(sh('git', 'status', '--short').splitlines())} uncommitted file(s)")
    sh("git", "fetch", "--quiet", timeout=30)
    behind = sh("git", "rev-list", "--count", "HEAD..@{u}")
    if behind.isdigit() and int(behind):
        print(f"  behind its remote by {behind} commit(s): pull before working")
    for line in sh("git", "log", "--oneline", "-5").splitlines():
        print("  " + line)
    ci = sh("gh", "run", "list", "--limit", "1", "--json", "status,conclusion,displayTitle,headBranch", "-q",
            '.[0] | "\\(.headBranch): \\(.status) \\(.conclusion) \\(.displayTitle)"')
    print(f"Latest CI run: {ci[:140]}")
    print()

    nxt = read("NEXT.md")
    m = re.search(r"Next three steps.*?\n(.*?)(?:\n\n|\Z)", nxt, flags=re.S)
    print("Next steps (research/NEXT.md)")
    for line in (m.group(1) if m else nxt[:400]).splitlines()[:6]:
        print("  " + line[:170])

    if "--tests" in sys.argv:
        print("\nFast tests")
        print("  " + sh(sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", timeout=300).splitlines()[-1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
