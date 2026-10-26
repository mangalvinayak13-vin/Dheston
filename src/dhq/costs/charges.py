"""Statutory and broker charges for one NIFTY option order. All money is Decimal; every component is rounded to the paisa (half up).

Components (research/PREREG_WEEK1.md item 4): brokerage (flat per order), exchange transaction charge and SEBI turnover fee (percent of premium turnover),
stamp duty (buy side only), STT (sell side only), GST on brokerage + exchange + SEBI fee. Rates are inputs; `Rates.verified` is False until each one has been
checked against an official source (see configs/dhq/costs.yaml).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal as D

PAISA = D("0.01")


@dataclass(frozen=True)
class Rates:
    brokerage_per_order: D
    exchange_pct: D
    sebi_pct: D
    stamp_buy_pct: D
    stt_sell_pct: D
    gst_pct: D
    verified: bool = True


def _paisa(x: D) -> D:
    return x.quantize(PAISA, rounding=ROUND_HALF_UP)


def trade_costs(side: str, price: D, units: int, rates: Rates) -> dict:
    """Costs of one order: side 'buy' or 'sell', premium per unit, number of units (lots x lot size)."""
    if side not in ("buy", "sell"):
        raise ValueError(f"side must be 'buy' or 'sell', got {side!r}")
    price = D(price)
    if price < 0 or units < 0:
        raise ValueError("price and units must not be negative")
    zero = D("0.00")
    if units == 0:
        return {k: zero for k in ("brokerage", "exchange", "sebi", "stamp", "stt", "gst", "total")}
    turnover = price * units
    c = {
        "brokerage": _paisa(rates.brokerage_per_order),
        "exchange": _paisa(turnover * rates.exchange_pct),
        "sebi": _paisa(turnover * rates.sebi_pct),
        "stamp": _paisa(turnover * rates.stamp_buy_pct) if side == "buy" else zero,
        "stt": _paisa(turnover * rates.stt_sell_pct) if side == "sell" else zero,
    }
    c["gst"] = _paisa((c["brokerage"] + c["exchange"] + c["sebi"]) * rates.gst_pct)
    c["total"] = sum(c.values(), zero)
    return c


def load_rates(on, path=None) -> Rates:
    """The charge rates in force on date `on`, from a dated YAML schedule (default configs/dhq/costs.yaml).
    `verified` is True only if every component row in force is marked verified."""
    from pathlib import Path

    import yaml

    path = Path(path) if path else Path(__file__).resolve().parents[3] / "configs" / "dhq" / "costs.yaml"
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    chosen = {}
    for name, rows in cfg.items():
        in_force = [r for r in rows if r["from"] <= on]
        if not in_force:
            raise ValueError(f"no {name} rate in force on {on} (first entry starts {min(r['from'] for r in rows)})")
        chosen[name] = max(in_force, key=lambda r: r["from"])
    return Rates(**{n: D(str(r["value"])) for n, r in chosen.items()}, verified=all(r["verified"] for r in chosen.values()))
