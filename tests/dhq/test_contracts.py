"""Contract table and data-quality checks on the raw NSE files (both file formats share one schema)."""
from datetime import date

import pandas as pd
import pytest

from dhq.data.contracts import contract_id, load_day, trading_calendar
from dhq.data.quality import quality_report

HEADER = "TradDt,FinInstrmTp,TckrSymb,XpryDt,StrkPric,OptnTp,OpnPric,HghPric,LwPric,ClsPric,LastPric,PrvsClsgPric,UndrlygPric,SttlmPric,OpnIntrst,TtlTradgVol,TtlNbOfTxsExctd\n"
ROWS = [
    "2026-10-19,IDF,NIFTY,2026-10-27,,,25000,25100,24900,25050,,,,25050,1000,10,\n",                  # future: not an option
    "2026-10-19,IDO,NIFTY,2026-10-27,25000.00,CE,120,130,110,125,,,25040,125,5000,300,\n",
    "2026-10-19,IDO,NIFTY,2026-10-27,25000.00,PE,90,95,80,85,,,25040,85,4000,200,\n",
    "2026-10-19,IDO,BANKNIFTY,2026-10-27,55000.00,CE,100,110,90,105,,,56000,105,100,5,\n",           # other index
]


def write(tmp_path, name, rows):
    p = tmp_path / name
    p.write_text(HEADER + "".join(rows))
    return p


def test_contract_id_is_stable_and_readable():
    assert contract_id("NIFTY", date(2026, 10, 27), 25000.0, "CE") == "NIFTY|2026-10-27|25000|CE"
    assert contract_id("NIFTY", date(2026, 10, 27), 24987.5, "PE") == "NIFTY|2026-10-27|24987.5|PE"


def test_load_day_keeps_only_nifty_options_with_ids(tmp_path):
    df = load_day(write(tmp_path, "2026-10-19.csv", ROWS))
    assert list(df["contract"]) == ["NIFTY|2026-10-27|25000|CE", "NIFTY|2026-10-27|25000|PE"]
    assert set(df["date"]) == {date(2026, 10, 19)}
    assert df["expiry"].iloc[0] == date(2026, 10, 27) and df["strike"].iloc[0] == 25000.0


def test_trading_calendar_is_the_set_of_dates_with_files(tmp_path):
    for n in ("2026-10-20.csv", "2026-10-19.csv", "2026-10-22.csv"):
        write(tmp_path, n, ROWS)
    (tmp_path / "MANIFEST.json").write_text("{}")
    assert trading_calendar(tmp_path) == [date(2026, 10, 19), date(2026, 10, 20), date(2026, 10, 22)]


def test_quality_report_counts_each_problem():
    df = pd.DataFrame({
        "date": [date(2026, 10, 19)] * 5, "contract": ["a", "a", "b", "c", "d"], "expiry": [date(2026, 10, 27)] * 5,
        "open": [1, 1, 1, 1, 1], "high": [2, 2, 2, 2, 2], "low": [1, 1, 0, 1, 1], "close": [1.5, 1.5, 0, 3.0, 1.5],
        "oi": [10, 10, 10, 10, 10], "volume": [5, 5, 5, 5, 0],
    })
    q = quality_report(df)
    assert q["rows"] == 5 and q["duplicate_contract_days"] == 1 and q["nonpositive_close"] == 1
    assert q["close_outside_high_low"] == 1 and q["traded_zero_volume"] == 1


def test_a_row_with_no_volume_is_not_counted_as_a_bad_high_low():
    df = pd.DataFrame({"date": [date(2026, 10, 19)], "contract": ["a"], "expiry": [date(2026, 10, 27)], "open": [0.0], "high": [0.0],
                       "low": [0.0], "close": [12.5], "oi": [10], "volume": [0]})
    q = quality_report(df)
    assert q["close_outside_high_low"] == 0 and q["traded_zero_volume"] == 1 and q["rows_traded"] == 0


def test_quality_report_on_clean_data_is_all_zero():
    df = pd.DataFrame({"date": [date(2026, 10, 19)], "contract": ["a"], "expiry": [date(2026, 10, 27)], "open": [1.0], "high": [2.0],
                       "low": [1.0], "close": [1.5], "oi": [1], "volume": [5]})
    q = quality_report(df)
    assert {k: v for k, v in q.items() if k not in ("rows", "rows_traded")} == {"duplicate_contract_days": 0, "nonpositive_close": 0, "close_outside_high_low": 0,
                                                            "traded_zero_volume": 0, "expired_before_trade_date": 0}


def test_expired_before_trade_date_is_flagged():
    df = pd.DataFrame({"date": [date(2026, 10, 28)], "contract": ["a"], "expiry": [date(2026, 10, 27)], "open": [1.0], "high": [2.0],
                       "low": [1.0], "close": [1.5], "oi": [1], "volume": [5]})
    assert quality_report(df)["expired_before_trade_date"] == 1


def test_missing_columns_are_refused(tmp_path):
    p = tmp_path / "2026-10-19.csv"
    p.write_text("a,b\n1,2\n")
    with pytest.raises(ValueError):
        load_day(p)
