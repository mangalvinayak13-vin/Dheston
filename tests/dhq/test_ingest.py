"""Raw data is immutable: every file is hashed, the whole store has one manifest hash, and any change is detected."""
import json

import pytest

from dhq.data.ingest import build_manifest, manifest_hash, verify_manifest, write_manifest


def _store(tmp_path, files):
    d = tmp_path / "raw"
    d.mkdir()
    for name, text in files.items():
        (d / name).write_text(text)
    return d


def test_two_clean_rebuilds_give_identical_hashes(tmp_path):
    d = _store(tmp_path, {"2026-10-19.csv": "a,b\n1,2\n", "2026-10-20.csv": "a,b\n3,4\n"})
    assert manifest_hash(build_manifest(d)) == manifest_hash(build_manifest(d))


def test_hash_does_not_depend_on_file_creation_order(tmp_path):
    a = _store(tmp_path / "x", {"1.csv": "p", "2.csv": "q"}) if (tmp_path / "x").mkdir() is None else None
    b = _store(tmp_path / "y", {"2.csv": "q", "1.csv": "p"}) if (tmp_path / "y").mkdir() is None else None
    assert manifest_hash(build_manifest(a)) == manifest_hash(build_manifest(b))


def test_changing_one_byte_changes_the_manifest_hash(tmp_path):
    d = _store(tmp_path, {"1.csv": "price,10\n"})
    before = manifest_hash(build_manifest(d))
    (d / "1.csv").write_text("price,11\n")
    assert manifest_hash(build_manifest(d)) != before


def test_verify_reports_changed_missing_and_added_files(tmp_path):
    d = _store(tmp_path, {"1.csv": "a", "2.csv": "b"})
    m = tmp_path / "manifest.json"
    write_manifest(d, m)
    assert verify_manifest(d, m) == {"changed": [], "missing": [], "added": []}
    (d / "1.csv").write_text("A")
    (d / "2.csv").unlink()
    (d / "3.csv").write_text("c")
    assert verify_manifest(d, m) == {"changed": ["1.csv"], "missing": ["2.csv"], "added": ["3.csv"]}


def test_known_sha256_of_a_known_string(tmp_path):
    d = _store(tmp_path, {"1.csv": "abc"})
    assert build_manifest(d)["files"]["1.csv"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_manifest_file_records_the_overall_hash(tmp_path):
    d = _store(tmp_path, {"1.csv": "abc"})
    m = tmp_path / "manifest.json"
    h = write_manifest(d, m)
    assert json.loads(m.read_text())["manifest_sha256"] == h


def test_empty_store_is_refused(tmp_path):
    d = tmp_path / "empty"
    d.mkdir()
    with pytest.raises(ValueError):
        build_manifest(d)
