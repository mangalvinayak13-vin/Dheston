"""Backtest engine with explicit timing.

A signal row says: at the close of `date` we decide to be long (+1) or short (-1) `lots` lots of `contract`.
Execution convention (research/DECISIONS.md D4): enter at the close of the NEXT trading day, exit at the close `horizon` trading days after entry.
Only those two prices are read: the decision-day price and any price after the exit are never used. A missing or non-positive price means no fill,
and the signal is recorded in `unfilled` with the reason (never silently dropped, never filled from another day).
The same `run` code must be used by the live simulator (charter 7.7) so backtest and live fills cannot drift apart.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal as D

import pandas as pd

from ..costs.charges import Rates, trade_costs

ZERO = D("0.00")


@dataclass
class Result:
    trades: pd.DataFrame
    unfilled: pd.DataFrame
    gross_pnl: D = ZERO
    total_costs: D = ZERO
    net_pnl: D = ZERO
    notes: list = field(default_factory=list)


TRADE_COLS = ["decision_date", "contract", "direction", "lots", "entry_date", "exit_date", "entry_price", "exit_price",
              "gross_pnl", "cost_entry", "cost_exit", "costs", "net_pnl"]


def _price(lookup: dict, day, contract):
    p = lookup.get((day, contract))
    return p if p is not None and p > 0 else None


def run(signals: pd.DataFrame, prices: pd.DataFrame, calendar: list, lot_size: int, rates: Rates, horizon: int = 1) -> Result:
    if horizon < 1:
        raise ValueError("horizon must be at least 1 day")
    days = sorted(calendar)
    index = {d: i for i, d in enumerate(days)}
    lookup, untraded = {}, set()
    volumes = prices["volume"] if "volume" in prices.columns else [None] * len(prices)
    for d, c, p, v in zip(prices["date"], prices["contract"], prices["close"], volumes):
        if pd.notna(p):
            lookup[(d, c)] = D(str(p))
            if v is not None and not v > 0:       # zero volume = stale settlement-style close, not a traded price
                untraded.add((d, c))
    notes = [] if rates.verified else ["WARNING: some cost rates are not yet verified against official sources; results are provisional"]

    rows, unfilled = [], []
    for sig in signals.itertuples(index=False):
        if sig.direction not in (1, -1):
            raise ValueError(f"direction must be +1 or -1, got {sig.direction!r}")
        if sig.lots < 1 or int(sig.lots) != sig.lots:
            raise ValueError(f"lots must be a positive whole number, got {sig.lots!r}")
        if sig.date not in index:
            raise ValueError(f"decision date {sig.date} is not in the trading calendar")
        i_entry = index[sig.date] + 1
        i_exit = i_entry + horizon
        if i_exit >= len(days):
            unfilled.append((sig.date, sig.contract, "no room before the end of the calendar"))
            continue
        entry_day, exit_day = days[i_entry], days[i_exit]
        p_in, p_out = _price(lookup, entry_day, sig.contract), _price(lookup, exit_day, sig.contract)
        if p_in is None:
            unfilled.append((sig.date, sig.contract, "no entry price"))
            continue
        if (entry_day, sig.contract) in untraded:
            unfilled.append((sig.date, sig.contract, "no traded price at entry"))
            continue
        if p_out is None:
            unfilled.append((sig.date, sig.contract, "no exit price"))
            continue
        if (exit_day, sig.contract) in untraded:
            unfilled.append((sig.date, sig.contract, "no traded price at exit"))
            continue
        units = int(sig.lots) * lot_size
        side_in, side_out = ("buy", "sell") if sig.direction == 1 else ("sell", "buy")
        cost_in = trade_costs(side_in, p_in, units, rates)["total"]
        cost_out = trade_costs(side_out, p_out, units, rates)["total"]
        gross = (p_out - p_in) * units * sig.direction
        rows.append((sig.date, sig.contract, int(sig.direction), int(sig.lots), entry_day, exit_day, p_in, p_out,
                     gross, cost_in, cost_out, cost_in + cost_out, gross - cost_in - cost_out))

    trades = pd.DataFrame(rows, columns=TRADE_COLS)
    unf = pd.DataFrame(unfilled, columns=["decision_date", "contract", "reason"])
    gross = sum(trades["gross_pnl"], ZERO)
    costs = sum(trades["costs"], ZERO)
    return Result(trades=trades, unfilled=unf, gross_pnl=gross, total_costs=costs, net_pnl=gross - costs, notes=notes)
