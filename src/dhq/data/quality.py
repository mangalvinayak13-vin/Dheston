"""Data-quality counts for the option table (charter 7.1). Every non-zero count must be explained before the data is used for a result.

A contract-day with zero volume has no traded price: NSE still lists it with a settlement-style close, and high/low are 0. Those rows are counted in
`traded_zero_volume` (they are stale prices, not trades) and are excluded from the high/low range check, which only makes sense for rows that traded.
"""
from __future__ import annotations

import pandas as pd


def quality_report(df: pd.DataFrame) -> dict:
    traded = df["volume"] > 0
    return {
        "rows": int(len(df)),
        "rows_traded": int(traded.sum()),
        "duplicate_contract_days": int(df.duplicated(["date", "contract"]).sum()),
        "nonpositive_close": int((df["close"] <= 0).sum()),
        "close_outside_high_low": int((traded & ((df["close"] > df["high"]) | (df["close"] < df["low"]))).sum()),
        "traded_zero_volume": int((~traded).sum()),
        "expired_before_trade_date": int((df["expiry"] < df["date"]).sum()),
    }
