"""Tests for validation module.

Author: Ron Webb
Since: 3.0.0
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import click
import pytest

from litscan import validation


def _rejected(parameter: str, check: Callable[..., object], *args: object) -> str:
    """Assert *check* rejects *parameter* and return the reason."""
    with pytest.raises(click.BadParameter) as caught:
        check(*args)
    assert caught.value.param_hint == parameter
    return caught.value.message


def _read_lines(list_file: Path) -> list[Path]:
    """Minimal target list reader."""
    return [Path(line) for line in list_file.read_text(encoding="utf-8").split()]


def test_check_paths(tmp_path: Path) -> None:
    """Every target must exist and there must be at least one."""
    validation.check_paths([tmp_path])

    _rejected("PATH", validation.check_paths, [])
    reason = _rejected("PATH", validation.check_paths, [tmp_path / "missing"])
    assert "missing" in reason


def test_check_target_list(tmp_path: Path) -> None:
    """The list must be one readable file naming existing targets."""
    listing = tmp_path / "targets.txt"
    listing.write_text(str(tmp_path), encoding="utf-8")
    assert validation.check_target_list([listing], _read_lines) == [tmp_path]

    check = validation.check_target_list
    _rejected("--target-list", check, [listing, listing], _read_lines)
    _rejected("--target-list", check, [tmp_path], _read_lines)
    listing.write_text("", encoding="utf-8")
    _rejected("--target-list", check, [listing], _read_lines)
    listing.write_text(str(tmp_path / "missing"), encoding="utf-8")
    _rejected("--target-list", check, [listing], _read_lines)
    listing.write_bytes(b"\xff\xfe\x00")
    _rejected("--target-list", check, [listing], _read_lines)


def test_check_extensions() -> None:
    """Only supported file types may be requested."""
    validation.check_extensions(None, [])
    validation.check_extensions("py,js", [".py", ".js"])

    _rejected("--ext", validation.check_extensions, "", [])
    reason = _rejected("--ext", validation.check_extensions, "py,md", [".py", ".md"])
    assert ".md" in reason


@pytest.mark.parametrize("name", ["report", "report.json", "my report"])
def test_check_output_name_accepts_file_names(name: str) -> None:
    """Names that work today keep working."""
    validation.check_output_name(name)


@pytest.mark.parametrize("name", ["", "  ", ".", "..", f"a{os.sep}b", "a/b", "a\0b"])
def test_check_output_name_rejects_non_names(name: str) -> None:
    """Blank names and folder parts are rejected on every platform."""
    _rejected("--output", validation.check_output_name, name)


@pytest.mark.skipif(os.name != "nt", reason="Windows file name rules")
@pytest.mark.parametrize("name", ["con", "a:b", "a*b", "trailing."])
def test_check_output_name_rejects_windows_reserved(name: str) -> None:
    """Windows reserved names and characters are rejected there."""
    _rejected("--output", validation.check_output_name, name)


def test_check_output_dir(tmp_path: Path) -> None:
    """The folder, or its nearest existing parent, must be a folder."""
    (tmp_path / "file").write_text("x", encoding="utf-8")
    validation.check_output_dir(tmp_path / "new" / "deep")

    _rejected("--output-dir", validation.check_output_dir, tmp_path / "file")
    _rejected("--output-dir", validation.check_output_dir, tmp_path / "file" / "x")


@pytest.mark.parametrize("workers", [0, -1])
def test_check_workers(workers: int) -> None:
    """At least one worker is needed."""
    validation.check_workers(1)
    _rejected("--workers", validation.check_workers, workers)


def test_check_min_count() -> None:
    """The minimum count cannot be negative."""
    validation.check_min_count(0)
    _rejected("--min", validation.check_min_count, -1)


def test_check_db(tmp_path: Path) -> None:
    """The database must be a usable file in an existing folder."""

    def _unusable(_path: Path) -> None:
        raise ValueError("bad")

    def _usable(_path: Path) -> None:
        return None

    validation.check_db(tmp_path / "x.db", _usable)

    _rejected("--db", validation.check_db, tmp_path, _usable)
    _rejected("--db", validation.check_db, tmp_path / "no" / "x.db", _usable)
    _rejected("--db", validation.check_db, tmp_path / "x.db", _unusable)


def test_check_new_names_are_legal(tmp_path: Path) -> None:
    """A name that cannot be created is rejected before anything is scanned."""

    def _usable(_path: Path) -> None:
        return None

    def _not_baseline(_path: Path) -> bool:
        return False

    names = ["bad\0name"]
    if os.name == "nt":
        names += ["bad?name", "bad|name", "a:b", "nul.txt", "trailing."]
    for name in names:
        target = tmp_path / "new" / name
        _rejected("--output-dir", validation.check_output_dir, target)
        _rejected("--db", validation.check_db, tmp_path / name, _usable)
        _rejected(
            "--write-baseline",
            validation.check_write_baseline,
            str(target),
            [],
            _not_baseline,
        )


def test_check_new_names_leaves_existing_folders_alone(tmp_path: Path) -> None:
    """Only names that would have to be created are judged."""
    (tmp_path / "some dir").mkdir()

    validation.check_output_dir(tmp_path / "some dir" / "new folder")
    validation.check_output_dir(tmp_path / "some dir" / ".." / "reports")


def test_check_literals() -> None:
    """An explicit --literals must name a value."""
    validation.check_literals(None, set())
    validation.check_literals("a", {"a"})
    _rejected("--literals", validation.check_literals, " ; ", set())
