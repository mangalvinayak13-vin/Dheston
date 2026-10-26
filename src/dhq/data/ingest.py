"""Immutable raw store: every file is hashed and the whole store has one manifest hash.

A rebuild from the same raw files must give the same manifest hash; any changed, missing or added file is reported by `verify_manifest`.
Derived datasets record this hash so every number traces back to an exact data snapshot.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def file_sha256(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def build_manifest(directory: Path, pattern: str = "*.csv") -> dict:
    """{"files": {name: sha256}} for every matching file, sorted by name (order of creation does not matter)."""
    directory = Path(directory)
    files = sorted(p for p in directory.glob(pattern) if p.is_file())
    if not files:
        raise ValueError(f"no files matching {pattern!r} in {directory}")
    return {"files": {p.name: file_sha256(p) for p in files}}


def manifest_hash(manifest: dict) -> str:
    """One SHA-256 over the sorted 'name:hash' lines."""
    lines = "\n".join(f"{name}:{digest}" for name, digest in sorted(manifest["files"].items()))
    return hashlib.sha256(lines.encode("utf-8")).hexdigest()


def write_manifest(directory: Path, out: Path, pattern: str = "*.csv") -> str:
    m = build_manifest(directory, pattern)
    h = manifest_hash(m)
    Path(out).write_text(json.dumps({"manifest_sha256": h, "n_files": len(m["files"]), **m}, indent=1, sort_keys=True), encoding="utf-8")
    return h


def verify_manifest(directory: Path, manifest_path: Path, pattern: str = "*.csv") -> dict:
    """Compare the directory with a saved manifest: {"changed": [...], "missing": [...], "added": [...]}."""
    saved = json.loads(Path(manifest_path).read_text(encoding="utf-8"))["files"]
    now = build_manifest(directory, pattern)["files"]
    return {
        "changed": sorted(n for n in saved if n in now and saved[n] != now[n]),
        "missing": sorted(n for n in saved if n not in now),
        "added": sorted(n for n in now if n not in saved),
    }
