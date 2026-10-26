"""Dated charge rates: the rate in force on a date is used, and unverified rates are flagged."""
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

from dhq.costs.charges import load_rates

CFG = """
brokerage_per_order: [{from: 2016-01-01, value: 20, verified: true, source: test}]
exchange_pct: [{from: 2016-01-01, value: 0.0003, verified: true, source: test}]
sebi_pct: [{from: 2016-01-01, value: 0.000001, verified: true, source: test}]
stamp_buy_pct: [{from: 2016-01-01, value: 0.00003, verified: true, source: test}]
stt_sell_pct:
  - {from: 2016-01-01, value: 0.0006, verified: true, source: test}
  - {from: 2024-10-01, value: 0.001, verified: false, source: test}
  - {from: 2026-04-01, value: 0.0015, verified: true, source: test}
gst_pct: [{from: 2016-01-01, value: 0.18, verified: true, source: test}]
"""


@pytest.fixture
def cfg(tmp_path):
    p = tmp_path / "costs.yaml"
    p.write_text(CFG)
    return p


def test_rate_in_force_on_each_date(cfg):
    assert load_rates(date(2024, 9, 30), cfg).stt_sell_pct == D("0.0006")
    assert load_rates(date(2024, 10, 1), cfg).stt_sell_pct == D("0.001")
    assert load_rates(date(2026, 3, 31), cfg).stt_sell_pct == D("0.001")
    assert load_rates(date(2026, 4, 1), cfg).stt_sell_pct == D("0.0015")


def test_verified_flag_reflects_every_component_in_force(cfg):
    assert load_rates(date(2024, 9, 30), cfg).verified is True
    assert load_rates(date(2025, 1, 1), cfg).verified is False      # the 2024-10-01 STT row is unverified
    assert load_rates(date(2026, 4, 1), cfg).verified is True


def test_date_before_the_first_entry_is_refused(cfg):
    with pytest.raises(ValueError):
        load_rates(date(2015, 1, 1), cfg)


def test_shipped_stt_history_matches_the_nse_circulars():
    """NSE/FATAX/32385 (2016), 56235 (2023), 63809 (2024), 73524 (2026): rate on the sale of an option, as a fraction of premium."""
    shipped = Path(__file__).resolve().parents[2] / "configs" / "dhq" / "costs.yaml"
    expected = {date(2016, 10, 3): "0.0005", date(2023, 3, 31): "0.0005", date(2023, 4, 1): "0.000625", date(2024, 9, 30): "0.000625",
                date(2024, 10, 1): "0.001", date(2026, 3, 31): "0.001", date(2026, 4, 1): "0.0015"}
    for d, rate in expected.items():
        assert load_rates(d, shipped).stt_sell_pct == D(rate), d


def test_shipped_exchange_charge_matches_the_nse_circular_from_march_2026():
    """NSE/FA/73061: Rs 3,553 per crore of premium each side from 1 Mar 2026 (0.03553%)."""
    shipped = Path(__file__).resolve().parents[2] / "configs" / "dhq" / "costs.yaml"
    assert load_rates(date(2026, 3, 1), shipped).exchange_pct == D("0.0003553")


def test_the_shipped_config_loads_for_the_whole_data_range_and_is_flagged_unverified():
    shipped = Path(__file__).resolve().parents[2] / "configs" / "dhq" / "costs.yaml"
    for d in (date(2016, 10, 3), date(2024, 10, 1), date(2026, 10, 23)):
        r = load_rates(d, shipped)
        assert r.verified is False      # flip only after each rate is checked against its official source
