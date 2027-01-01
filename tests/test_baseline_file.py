"""Tests for baseline_file module.

Author: Ron Webb
Since: 3.0.0
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from litscan.baseline_file import is_baseline_file, load_baseline, save_baseline


def _write(path: Path, document: object) -> Path:
    """Write *document* to *path* as JSON."""
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def _document(**overrides: object) -> dict:
    """Return a valid baseline document with *overrides* applied."""
    document = {
        "application": "litscan",
        "type": "baseline",
        "format-version": 1,
        "findings": {'"abc"': {"a.py": 1}},
    }
    return {**document, **overrides}


def test_save_then_load_round_trips_with_sorted_keys(tmp_path: Path) -> None:
    """What is saved is what is loaded, and re-recording gives small diffs."""
    path = tmp_path / "base.json"
    counts = {'"b"': {"z.py": 1, "a.py": 2}, '"a"': {"a.py": 3}}

    save_baseline(path, counts)
    text = path.read_text(encoding="utf-8")

    assert load_baseline(path).counts == counts
    assert text.index('\\"a\\"') < text.index('\\"b\\"')
    assert text.index("a.py") < text.index("z.py")


def test_load_tolerates_a_byte_order_mark(tmp_path: Path) -> None:
    """Some Windows editors add a BOM when saving UTF-8."""
    path = tmp_path / "base.json"
    path.write_text(json.dumps(_document()), encoding="utf-8-sig")

    assert load_baseline(path).counts == {'"abc"': {"a.py": 1}}


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        "[]",
        json.dumps({"application": "litscan", "findings": []}),
        json.dumps(_document(**{"format-version": 2})),
        json.dumps(_document(findings=[])),
        json.dumps(_document(findings={'"a"': 1})),
        json.dumps(_document(findings={'"a"': {"a.py": 0}})),
        json.dumps(_document(findings={'"a"': {"a.py": True}})),
        json.dumps(_document(findings={'"a"': {"a.py": 1.5}})),
        "[" * 100_000,
    ],
)
def test_load_rejects_anything_but_a_baseline(tmp_path: Path, content: str) -> None:
    """Reports, damaged files and bad counts must not be accepted."""
    path = tmp_path / "base.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError):
        load_baseline(path)


def test_is_baseline_file_recognises_any_format_version(tmp_path: Path) -> None:
    """A baseline from another format version may still be overwritten."""
    assert is_baseline_file(
        _write(tmp_path / "old.json", _document(**{"format-version": 9}))
    )
    assert not is_baseline_file(_write(tmp_path / "other.json", {"findings": []}))
    assert not is_baseline_file(tmp_path / "missing.json")


def test_save_creates_missing_folders(tmp_path: Path) -> None:
    """A baseline can be written into a folder that does not exist yet."""
    path = tmp_path / "new" / "deep" / "base.json"

    save_baseline(path, {})

    assert load_baseline(path).counts == {}


def test_failed_save_keeps_the_old_file(tmp_path: Path, monkeypatch) -> None:
    """A save that fails must leave the old baseline and no temporary file."""
    path = tmp_path / "base.json"
    save_baseline(path, {'"old"': {"a.py": 1}})

    def _fail_replace(_source: object, _target: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", _fail_replace)

    with pytest.raises(OSError):
        save_baseline(path, {'"new"': {"a.py": 1}})

    assert load_baseline(path).counts == {'"old"': {"a.py": 1}}
    assert list(tmp_path.iterdir()) == [path]
