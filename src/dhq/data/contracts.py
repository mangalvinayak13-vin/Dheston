"""Read the raw NSE files (old and UDiFF formats share one schema after dh2.fetch_nse*) into a clean NIFTY option table.

contract id = SYMBOL|expiry|strike|type, e.g. NIFTY|2026-10-27|25000|CE. The trading calendar is the set of dates that have a file (NSE publishes none for holidays).
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

REQUIRED = ["TradDt", "FinInstrmTp", "TckrSymb", "XpryDt", "StrkPric", "OptnTp", "OpnPric", "HghPric", "LwPric", "ClsPric", "SttlmPric", "OpnIntrst", "TtlTradgVol"]


def contract_id(symbol: str, expiry: date, strike: float, kind: str) -> str:
    return f"{symbol}|{expiry.isoformat()}|{strike:g}|{kind}"


def load_day(path: Path, symbol: str = "NIFTY") -> pd.DataFrame:
    """One day's index options for `symbol`: columns date, contract, expiry, strike, kind, open, high, low, close, settle, oi, volume."""
    raw = pd.read_csv(path, dtype=str)
    missing = [c for c in REQUIRED if c not in raw.columns]
    if missing:
        raise ValueError(f"{path} lacks columns {missing}")
    raw = raw[(raw["FinInstrmTp"] == "IDO") & (raw["TckrSymb"] == symbol)].copy()
    out = pd.DataFrame({
        "date": pd.to_datetime(raw["TradDt"]).dt.date,
        "expiry": pd.to_datetime(raw["XpryDt"]).dt.date,
        "strike": raw["StrkPric"].astype(float),
        "kind": raw["OptnTp"],
        "open": raw["OpnPric"].astype(float), "high": raw["HghPric"].astype(float), "low": raw["LwPric"].astype(float),
        "close": raw["ClsPric"].astype(float), "settle": raw["SttlmPric"].astype(float),
        "oi": raw["OpnIntrst"].astype(float), "volume": raw["TtlTradgVol"].astype(float),
    })
    out["contract"] = [contract_id(symbol, e, k, t) for e, k, t in zip(out["expiry"], out["strike"], out["kind"])]
    cols = ["date", "contract", "expiry", "strike", "kind", "open", "high", "low", "close", "settle", "oi", "volume"]
    return out[cols].reset_index(drop=True)


def trading_calendar(directory: Path) -> list:
    """Sorted dates that have a raw file (NSE publishes none for holidays and weekends)."""
    return sorted(date.fromisoformat(p.stem) for p in Path(directory).glob("2*.csv"))
