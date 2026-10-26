"""The holdout (1 Apr 2026 to the freeze date) is locked in code: reading it needs an explicit unlock that leaves a log entry."""
from datetime import date

import pytest

from dhq.holdout import HOLDOUT_END, HOLDOUT_START, HoldoutLocked, guard


def test_dates_before_the_holdout_pass_without_unlock(tmp_path):
    guard([date(2022, 1, 4), date(2026, 3, 31)], log_path=tmp_path / "log.txt")
    assert not (tmp_path / "log.txt").exists()


def test_holdout_dates_are_refused_by_default(tmp_path):
    with pytest.raises(HoldoutLocked):
        guard([date(2026, 3, 31), HOLDOUT_START], log_path=tmp_path / "log.txt")
    with pytest.raises(HoldoutLocked):
        guard([HOLDOUT_END], log_path=tmp_path / "log.txt")


def test_dates_after_the_freeze_are_live_data_not_holdout(tmp_path):
    guard([date(HOLDOUT_END.year, HOLDOUT_END.month, HOLDOUT_END.day + 3)], log_path=tmp_path / "log.txt")


def test_unlock_requires_a_reason_and_writes_a_log_entry(tmp_path):
    log = tmp_path / "log.txt"
    with pytest.raises(ValueError):
        guard([HOLDOUT_START], unlock=True, reason="", log_path=log)
    guard([HOLDOUT_START], unlock=True, reason="final evaluation, approved by the owner", log_path=log)
    text = log.read_text()
    assert "final evaluation" in text and HOLDOUT_START.isoformat() in text


def test_the_backward_holdout_before_oct_2016_is_locked_too(tmp_path):
    from dhq.holdout import PRE_END, PRE_START
    assert (PRE_START, PRE_END) == (date(2008, 1, 2), date(2016, 9, 30))
    for d in (PRE_START, date(2013, 5, 22), PRE_END):
        with pytest.raises(HoldoutLocked):
            guard([d], log_path=tmp_path / "log.txt")
    guard([date(2007, 12, 31), date(2016, 10, 3)], log_path=tmp_path / "log.txt")       # outside both locked periods
    guard([date(2013, 5, 22)], unlock=True, reason="one-time backward evaluation of the frozen v0 rules", log_path=tmp_path / "log.txt")
    assert "backward evaluation" in (tmp_path / "log.txt").read_text()


def test_the_period_matches_the_pre_registered_decision():
    assert HOLDOUT_START == date(2026, 4, 1)
    assert HOLDOUT_END == date(2026, 12, 11)
