"""Backtest engine known-answer tests: explicit timing (decide at the close of day t, enter at the close of t+1, exit h days later)."""
from datetime import date
from decimal import Decimal as D

import pandas as pd
import pytest

from dhq.backtest.engine import run
from dhq.costs.charges import Rates

R = Rates(brokerage_per_order=D("20"), exchange_pct=D("0.0003"), sebi_pct=D("0.000001"), stamp_buy_pct=D("0.00003"),
          stt_sell_pct=D("0.0015"), gst_pct=D("0.18"))
DAYS = [date(2026, 10, d) for d in (19, 20, 21, 22, 23)]


def prices(rows):
    """rows: {contract: [close on each of DAYS]}"""
    recs = [(d, c, p) for c, ps in rows.items() for d, p in zip(DAYS, ps) if p is not None]
    return pd.DataFrame(recs, columns=["date", "contract", "close"])


def signals(rows):
    return pd.DataFrame(rows, columns=["date", "contract", "direction", "lots"])


def test_zero_signal_makes_no_trades_and_no_costs():
    res = run(signals([]), prices({"A": [100, 100, 100, 100, 100]}), DAYS, lot_size=75, rates=R, horizon=1)
    assert len(res.trades) == 0 and res.net_pnl == 0 and res.total_costs == 0


def test_three_trades_match_the_hand_calculation_to_the_paisa():
    # decided on day 0 (19 Oct): enter day 1 (20 Oct) close, exit day 2 (21 Oct) close
    p = prices({"A": [90, 100, 110, 0, 0], "B": [60, 50, 40, 0, 0], "C": [30, 20, 10, 0, 0]})
    s = signals([(DAYS[0], "A", +1, 1), (DAYS[0], "B", -1, 1), (DAYS[0], "C", +1, 1)])
    res = run(s, p, DAYS, lot_size=75, rates=R, horizon=1)
    net = dict(zip(res.trades["contract"], res.trades["net_pnl"]))
    assert net == {"A": D("684.58"), "B": D("694.69"), "C": D("-799.18")}
    assert res.net_pnl == D("580.09")
    assert res.total_costs == D("65.42") + D("55.31") + D("49.18")


def test_decision_day_price_is_never_used():
    base = prices({"A": [90, 100, 110, 0, 0]})
    s = signals([(DAYS[0], "A", +1, 1)])
    a = run(s, base, DAYS, 75, R, 1).net_pnl
    changed = base.copy()
    changed.loc[changed["date"] == DAYS[0], "close"] = 9999
    assert run(s, changed, DAYS, 75, R, 1).net_pnl == a


def test_prices_after_the_exit_are_never_used():
    base = prices({"A": [90, 100, 110, 0, 0]})
    s = signals([(DAYS[0], "A", +1, 1)])
    a = run(s, base, DAYS, 75, R, 1).net_pnl
    changed = base.copy()
    changed.loc[changed["date"] > DAYS[2], "close"] = 123456
    assert run(s, changed, DAYS, 75, R, 1).net_pnl == a


def test_missing_entry_or_exit_price_means_no_fill_and_is_recorded():
    p = prices({"A": [90, None, 110, 0, 0], "B": [60, 50, None, 0, 0]})
    s = signals([(DAYS[0], "A", +1, 1), (DAYS[0], "B", +1, 1)])
    res = run(s, p, DAYS, 75, R, 1)
    assert len(res.trades) == 0
    assert sorted(res.unfilled["contract"]) == ["A", "B"]
    assert set(res.unfilled["reason"]) == {"no entry price", "no exit price"}


def test_decision_on_the_last_days_without_room_to_exit_is_unfilled():
    p = prices({"A": [90, 100, 110, 120, 130]})
    s = signals([(DAYS[4], "A", +1, 1), (DAYS[3], "A", +1, 1)])
    res = run(s, p, DAYS, 75, R, 1)
    assert len(res.trades) == 0 and len(res.unfilled) == 2


def test_horizon_two_exits_two_days_after_entry():
    p = prices({"A": [90, 100, 110, 130, 0]})
    s = signals([(DAYS[0], "A", +1, 1)])
    res = run(s, p, DAYS, 75, R, horizon=2)
    assert res.trades.iloc[0]["exit_date"] == DAYS[3]
    assert res.trades.iloc[0]["gross_pnl"] == D("2250")        # (130-100) * 75


def test_no_fill_on_a_day_the_contract_did_not_trade():
    """Zero-volume contract-days carry a stale settlement-style close (research/DATA_QUALITY.md): a fill there would use a price nobody traded."""
    p = prices({"A": [90, 100, 110, 0, 0], "B": [60, 50, 40, 0, 0]})
    p["volume"] = 10
    p.loc[(p["contract"] == "A") & (p["date"] == DAYS[1]), "volume"] = 0       # A did not trade on the entry day
    p.loc[(p["contract"] == "B") & (p["date"] == DAYS[2]), "volume"] = 0       # B did not trade on the exit day
    s = signals([(DAYS[0], "A", +1, 1), (DAYS[0], "B", +1, 1)])
    res = run(s, p, DAYS, 75, R, 1)
    assert len(res.trades) == 0
    assert dict(zip(res.unfilled["contract"], res.unfilled["reason"])) == {"A": "no traded price at entry", "B": "no traded price at exit"}


def test_unverified_rates_put_a_warning_in_the_result():
    from dataclasses import replace
    p = prices({"A": [90, 100, 110, 0, 0]})
    s = signals([(DAYS[0], "A", +1, 1)])
    assert run(s, p, DAYS, 75, R, 1).notes == []
    assert "not yet verified" in run(s, p, DAYS, 75, replace(R, verified=False), 1).notes[0]


def test_bad_direction_or_lots_are_refused():
    p = prices({"A": [90, 100, 110, 0, 0]})
    with pytest.raises(ValueError):
        run(signals([(DAYS[0], "A", 2, 1)]), p, DAYS, 75, R, 1)
    with pytest.raises(ValueError):
        run(signals([(DAYS[0], "A", 1, 0)]), p, DAYS, 75, R, 1)
