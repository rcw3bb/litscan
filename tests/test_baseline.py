"""Tests for baseline module.

Author: Ron Webb
Since: 3.0.0
"""

from __future__ import annotations

import os
from pathlib import Path

from litscan.baseline import (
    Baseline,
    compare,
    count_findings,
    file_key,
    literal_key,
)
from litscan.scanner import LiteralGroup


def _group(literal: str, *locations: str) -> LiteralGroup:
    """Return a finding for *literal* at ``file:line`` *locations* (column 0)."""
    return LiteralGroup(
        count=len(locations),
        literal=literal,
        files=[f"{location}:0" for location in locations],
    )


def _baseline(tmp_path: Path, *groups: LiteralGroup) -> Baseline:
    """Return a baseline in *tmp_path* that accepts *groups*."""
    return Baseline(tmp_path / "base.json", count_findings(list(groups), tmp_path))


def _at(tmp_path: Path, name: str, line: int) -> str:
    """Return a ``file:line`` location for *name* under *tmp_path*."""
    return f"{tmp_path / name}:{line}"


def test_literal_key_normalises_line_endings() -> None:
    """Multi-line literals must match whatever the checkout's line endings are."""
    assert literal_key('"a\r\nb"') == literal_key('"a\nb"')


def test_file_key_is_relative_with_forward_slashes(tmp_path: Path) -> None:
    """File keys must be portable between checkouts and platforms."""
    assert file_key(str(tmp_path / "src" / "a.py"), tmp_path) == "src/a.py"
    assert file_key(str(tmp_path / "a.py"), tmp_path / "reports") == "../a.py"


def test_file_key_falls_back_to_absolute(tmp_path: Path, monkeypatch) -> None:
    """A file with no relative path, e.g. on another drive, is stored absolute."""

    def _no_relative_path(_path: object, _start: object) -> str:
        raise ValueError("path is on mount 'D:', start on mount 'C:'")

    monkeypatch.setattr(os.path, "relpath", _no_relative_path)
    target = tmp_path / "a.py"

    assert file_key(str(target), tmp_path) == target.resolve().as_posix()


def test_count_findings_counts_per_literal_and_file(tmp_path: Path) -> None:
    """A baseline records how often each literal occurs in each file."""
    group = _group(
        '"abc"',
        _at(tmp_path, "a.py", 1),
        _at(tmp_path, "a.py", 2),
        _at(tmp_path, "b.py", 1),
    )

    assert count_findings([group], tmp_path) == {'"abc"': {"a.py": 2, "b.py": 1}}


def test_compare_ignores_unchanged_and_moved_lines(tmp_path: Path) -> None:
    """Line numbers do not matter, only counts."""
    recorded = _group('"abc"', _at(tmp_path, "a.py", 1))
    moved = _group('"abc"', _at(tmp_path, "a.py", 40))

    assert compare([moved], _baseline(tmp_path, recorded)) == []


def test_compare_reports_excess_with_totals(tmp_path: Path) -> None:
    """Three accepted and five current gives two, with all five locations."""
    lines = [_at(tmp_path, "a.py", line) for line in range(1, 6)]
    recorded = _group('"abc"', *lines[:3])

    (finding,) = compare([_group('"abc"', *lines)], _baseline(tmp_path, recorded))

    assert finding["count"] == 2
    assert finding["baseline-count"] == 3
    assert finding["current-count"] == 5
    assert len(finding["files"]) == 5


def test_compare_does_not_offset_a_moved_literal(tmp_path: Path) -> None:
    """A removal in one file must not hide an addition in another."""
    recorded = _group('"abc"', _at(tmp_path, "a.py", 1))
    current = _group('"abc"', _at(tmp_path, "b.py", 1))

    (finding,) = compare([current], _baseline(tmp_path, recorded))

    assert (finding["count"], finding["baseline-count"]) == (1, 0)
    assert finding["files"] == current["files"]


def test_compare_lists_only_the_files_that_exceeded(tmp_path: Path) -> None:
    """Files still within the baseline are left out of the finding."""
    recorded = _group('"abc"', _at(tmp_path, "a.py", 1))
    current = _group('"abc"', _at(tmp_path, "a.py", 1), _at(tmp_path, "b.py", 2))

    (finding,) = compare([current], _baseline(tmp_path, recorded))

    assert finding["current-count"] == 1
    assert finding["files"] == [f"{tmp_path / 'b.py'}:2:0"]


def test_compare_merges_literals_differing_in_line_endings(tmp_path: Path) -> None:
    """Both spellings must share one allowance and report the first in order."""
    crlf = _group('"a\r\nb"', _at(tmp_path, "a.py", 1))
    unix = _group('"a\nb"', _at(tmp_path, "a.py", 5))

    (finding,) = compare([unix, crlf], _baseline(tmp_path, unix))

    assert finding["count"] == 1
    assert finding["literal"] == min('"a\nb"', '"a\r\nb"')


def test_compare_orders_by_excess_then_literal(tmp_path: Path) -> None:
    """The largest excess comes first; ties are alphabetical."""
    groups = [
        _group('"b"', _at(tmp_path, "a.py", 1)),
        _group('"c"', _at(tmp_path, "a.py", 2), _at(tmp_path, "a.py", 3)),
        _group('"a"', _at(tmp_path, "a.py", 4)),
    ]

    result = compare(groups, _baseline(tmp_path))

    assert [g["literal"] for g in result] == ['"c"', '"a"', '"b"']
