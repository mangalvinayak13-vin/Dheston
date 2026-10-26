"""Tamper-evident daily ledger (charter 7.7): one JSON file per trading day, each entry carrying the previous entry's hash and its own.

hash = SHA-256 over the previous hash and the entry body (everything except `hash` and `prev_hash`) written as canonical JSON (sorted keys, no spaces).
Editing, deleting or reordering any entry breaks the chain at that point; a missing trading day is reported against the calendar.
Missed days are written as status "missed" at the time (never backfilled), closed days as "closed".
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

GENESIS = "0" * 64


def _canonical(body: dict) -> str:
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def entry_hash(body: dict, prev_hash: str) -> str:
    return hashlib.sha256((prev_hash + _canonical(body)).encode("utf-8")).hexdigest()


def _read_all(directory: Path) -> list:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(directory).glob("2*.json"))]


def append(directory: Path, body: dict) -> dict:
    """Seal one day. Refuses a missing date/status, a repeated date, or a date earlier than the latest entry."""
    if "date" not in body or "status" not in body:
        raise ValueError("an entry needs 'date' and 'status'")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    entries = _read_all(directory)
    if entries and body["date"] <= entries[-1]["date"]:
        raise ValueError(f"date {body['date']} is not after the latest sealed entry {entries[-1]['date']}")
    prev = entries[-1]["hash"] if entries else GENESIS
    entry = {**body, "prev_hash": prev}
    entry["hash"] = entry_hash(body, prev)
    (directory / f"{body['date']}.json").write_text(json.dumps(entry, indent=1, sort_keys=True), encoding="utf-8")
    return entry


def verify(directory: Path, calendar: list | None = None) -> list:
    """Return a list of problems (empty = the chain is intact). With `calendar`, every trading day in range must have an entry."""
    problems, prev, seen = [], GENESIS, set()
    for e in _read_all(directory):
        day = e.get("date", "?")
        body = {k: v for k, v in e.items() if k not in ("hash", "prev_hash")}
        if e.get("prev_hash") != prev:
            problems.append(f"{day}: prev_hash does not match the previous entry's hash (entry deleted, reordered or edited before it)")
        if e.get("hash") != entry_hash(body, e.get("prev_hash", "")):
            problems.append(f"{day}: hash does not match the entry's content (entry edited)")
        prev = e.get("hash", "")
        seen.add(day)
    if calendar:
        lo = min(seen, default=None)    # the caller passes trading days up to today, so a stopped job shows as missing days after the last entry
        for d in sorted(calendar):
            if lo is not None and d.isoformat() >= lo and d.isoformat() not in seen:
                problems.append(f"no ledger entry for trading day {d.isoformat()} (record it as 'missed', never backfill later)")
    return problems
