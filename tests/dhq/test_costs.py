"""Cost model known-answer tests. Rates here are TEST rates chosen for easy hand arithmetic, not the real NSE rates.

Rounding rule: each component is rounded to the paisa (half up); GST is charged on the rounded brokerage + exchange + SEBI fee.
"""
from decimal import Decimal as D

import pytest

from dhq.costs.charges import Rates, trade_costs

R = Rates(brokerage_per_order=D("20"), exchange_pct=D("0.0003"), sebi_pct=D("0.000001"), stamp_buy_pct=D("0.00003"),
          stt_sell_pct=D("0.0015"), gst_pct=D("0.18"))


def test_buy_75_units_at_100_by_hand():
    c = trade_costs("buy", D("100"), 75, R)          # turnover 7,500
    assert (c["brokerage"], c["exchange"], c["sebi"], c["stamp"], c["stt"], c["gst"]) == (D("20.00"), D("2.25"), D("0.01"), D("0.23"), D("0.00"), D("4.01"))
    assert c["total"] == D("26.50")


def test_sell_75_units_at_110_by_hand():
    c = trade_costs("sell", D("110"), 75, R)         # turnover 8,250
    assert (c["brokerage"], c["exchange"], c["sebi"], c["stamp"], c["stt"], c["gst"]) == (D("20.00"), D("2.48"), D("0.01"), D("0.00"), D("12.38"), D("4.05"))
    assert c["total"] == D("38.92")


def test_stt_only_on_sell_and_stamp_only_on_buy():
    assert trade_costs("buy", D("50"), 75, R)["stt"] == 0
    assert trade_costs("sell", D("50"), 75, R)["stamp"] == 0


def test_zero_quantity_costs_nothing():
    assert trade_costs("buy", D("100"), 0, R)["total"] == 0


def test_total_is_the_sum_of_the_components():
    c = trade_costs("sell", D("37.35"), 150, R)
    assert c["total"] == sum(c[k] for k in ("brokerage", "exchange", "sebi", "stamp", "stt", "gst"))


def test_bad_side_and_negative_price_are_refused():
    with pytest.raises(ValueError):
        trade_costs("hold", D("1"), 1, R)
    with pytest.raises(ValueError):
        trade_costs("buy", D("-1"), 1, R)
