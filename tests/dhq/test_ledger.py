"""The sealed ledger is a hash chain: any edit, deletion, reordering or hole is detected by `verify`."""
import json
from datetime import date

import pytest

from dhq.live.ledger import GENESIS, append, entry_hash, verify


def body(day, **extra):
    return {"date": day.isoformat(), "status": "ok", "model_version": "v1-frozen", "data_sha256": "ab" * 32,
            "predictions": {"NIFTY|2026-10-27|25000|CE": 1.25}, "planned_trades": [], **extra}


@pytest.fixture
def ledger(tmp_path):
    d = tmp_path / "ledger"
    for day in (date(2026, 12, 14), date(2026, 12, 15), date(2026, 12, 16)):
        append(d, body(day))
    return d


def test_a_clean_chain_verifies_and_links_to_genesis(ledger):
    assert verify(ledger) == []
    first = json.loads((ledger / "2026-12-14.json").read_text())
    assert first["prev_hash"] == GENESIS


def test_each_entry_links_to_the_previous_hash(ledger):
    a = json.loads((ledger / "2026-12-14.json").read_text())
    b = json.loads((ledger / "2026-12-15.json").read_text())
    assert b["prev_hash"] == a["hash"]


def test_hash_does_not_depend_on_key_order():
    a = {"date": "2026-12-14", "x": 1, "y": [1, 2]}
    b = {"y": [1, 2], "x": 1, "date": "2026-12-14"}
    assert entry_hash(a, GENESIS) == entry_hash(b, GENESIS)


def test_editing_a_prediction_is_detected(ledger):
    p = ledger / "2026-12-15.json"
    e = json.loads(p.read_text())
    e["predictions"]["NIFTY|2026-10-27|25000|CE"] = 9.99
    p.write_text(json.dumps(e))
    errs = verify(ledger)
    assert any("2026-12-15" in m and "hash" in m for m in errs)


def test_deleting_a_middle_entry_is_detected(ledger):
    (ledger / "2026-12-15.json").unlink()
    assert any("2026-12-16" in m and "prev_hash" in m for m in verify(ledger))


def test_rewriting_an_entry_and_its_own_hash_still_breaks_the_next_link(ledger):
    p = ledger / "2026-12-15.json"
    e = json.loads(p.read_text())
    e["predictions"] = {"x": 0}
    e["hash"] = entry_hash({k: v for k, v in e.items() if k not in ("hash", "prev_hash")}, e["prev_hash"])
    p.write_text(json.dumps(e))
    errs = verify(ledger)
    assert any("2026-12-16" in m and "prev_hash" in m for m in errs)


def test_a_date_cannot_be_appended_twice_or_out_of_order(ledger):
    with pytest.raises(ValueError):
        append(ledger, body(date(2026, 12, 16)))
    with pytest.raises(ValueError):
        append(ledger, body(date(2026, 12, 10)))


def test_gaps_are_reported_against_the_trading_calendar(ledger):
    cal = [date(2026, 12, d) for d in (14, 15, 16, 17)]
    assert verify(ledger, calendar=cal) == ["no ledger entry for trading day 2026-12-17 (record it as 'missed', never backfill later)"]


def test_a_missed_day_is_a_valid_entry(tmp_path):
    d = tmp_path / "ledger"
    append(d, body(date(2026, 12, 14)))
    append(d, {"date": "2026-12-15", "status": "missed", "reason": "NSE file not published by 20:00 IST"})
    assert verify(d, calendar=[date(2026, 12, 14), date(2026, 12, 15)]) == []


def test_the_body_must_carry_a_date_and_status(tmp_path):
    with pytest.raises(ValueError):
        append(tmp_path / "ledger", {"status": "ok"})
    with pytest.raises(ValueError):
        append(tmp_path / "ledger", {"date": "2026-12-14"})
