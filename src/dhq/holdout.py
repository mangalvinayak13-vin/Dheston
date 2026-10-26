"""The final holdout, locked in code.

Dates from HOLDOUT_START to HOLDOUT_END (the freeze date) may not be loaded for research unless `unlock=True` with a written reason.
Every unlock appends a line to research/HOLDOUT_ACCESS.log. It is meant to be unlocked once, for the final evaluation, with the owner's approval.
Dates after HOLDOUT_END are live data, not holdout.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterable

HOLDOUT_START = date(2026, 4, 1)
HOLDOUT_END = date(2026, 12, 11)   # the freeze date proposed in research/DECISIONS.md D5; changing it needs the owner's approval
PRE_START = date(2008, 1, 2)       # backward holdout (research/DECISIONS.md D13): data before the repo's first analysis date, used once for the frozen v0 rules
PRE_END = date(2016, 9, 30)
DEFAULT_LOG = Path(__file__).resolve().parents[2] / "research" / "HOLDOUT_ACCESS.log"


class HoldoutLocked(RuntimeError):
    pass


def in_holdout(d: date) -> bool:
    return HOLDOUT_START <= d <= HOLDOUT_END or PRE_START <= d <= PRE_END


def guard(dates: Iterable[date], unlock: bool = False, reason: str = "", log_path: Path | None = None) -> None:
    """Raise HoldoutLocked if any date is in the holdout and `unlock` is not set; log every unlock."""
    hit = sorted({d for d in dates if in_holdout(d)})
    if not hit:
        return
    if not unlock:
        raise HoldoutLocked(f"{len(hit)} requested date(s) fall in the locked holdout {HOLDOUT_START}..{HOLDOUT_END} (first {hit[0]}). "
                            "Loading it needs unlock=True and a reason; see research/CHARTER.md section 4.")
    if not reason.strip():
        raise ValueError("unlocking the holdout needs a written reason")
    path = Path(log_path) if log_path else DEFAULT_LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{stamp}\tunlocked {len(hit)} date(s) {hit[0]}..{hit[-1]}\t{reason.strip()}\n")
