"""Command-line parameter validation for litscan.

Author: Ron Webb
Since: 3.0.0
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

import click

from .baseline import Baseline
from .scanner import EXTENSION_TO_LANGUAGE

_BASELINE = "--baseline"
_WRITE_BASELINE = "--write-baseline"


def _fail(parameter: str, reason: str) -> NoReturn:
    """Reject the run because *parameter* has an invalid value.

    Author: Ron Webb
    Since: 3.0.0
    """
    raise click.BadParameter(reason, param_hint=parameter)


def _same_file(first: Path, second: Path) -> bool:
    """Return ``True`` when both paths name the same file, existing or not.

    Author: Ron Webb
    Since: 3.0.0
    """
    return os.path.normcase(first.resolve()) == os.path.normcase(second.resolve())


def _has_folder_ancestor(folder: Path) -> bool:
    """Return ``True`` when *folder*, or its nearest existing parent, is a folder.

    Author: Ron Webb
    Since: 3.0.0
    """
    for candidate in (folder, *folder.parents):
        if candidate.exists():
            return candidate.is_dir()
    return False


def _is_legal_name(name: str) -> bool:
    """Return ``True`` when a file or folder may be called *name* on this platform.

    Author: Ron Webb
    Since: 3.0.0
    """
    is_reserved = getattr(os.path, "isreserved", None)  # Windows only
    return "\0" not in name and (
        is_reserved is None or not (is_reserved(name) or ":" in name)
    )


def _check_new_names(parameter: str, path: Path) -> None:
    """Reject *path* when a part that would have to be created has an illegal name.

    Author: Ron Webb
    Since: 3.0.0
    """
    for part in (path, *path.parents):
        if part.name and not part.exists() and not _is_legal_name(part.name):
            _fail(parameter, f"'{path}' is not a legal file or folder name.")


def _check_baseline_path(parameter: str, value: str, reserved: list[Path]) -> Path:
    """Reject a blank baseline path, or one the run itself writes to.

    *reserved* holds the report outputs and the scratch database.

    Author: Ron Webb
    Since: 3.0.0
    """
    if not value.strip():
        _fail(parameter, "a file name is required.")
    path = Path(value)
    if any(_same_file(path, other) for other in reserved):
        _fail(parameter, f"'{value}' is a report output or the scratch database.")
    return path


def check_paths(paths: list[Path]) -> None:
    """Require at least one target, each an existing file or folder.

    Author: Ron Webb
    Since: 3.0.0
    """
    if not paths:
        _fail("PATH", "at least one file or folder is required.")
    for path in paths:
        if not path.is_file() and not path.is_dir():
            _fail("PATH", f"'{path}' does not exist.")


def check_target_list(
    paths: list[Path], read: Callable[[Path], list[Path]]
) -> list[Path]:
    """Return the targets listed in the single file of *paths*, using *read*.

    Author: Ron Webb
    Since: 3.0.0
    """
    parameter = "--target-list"
    if len(paths) != 1 or not paths[0].is_file():
        _fail(parameter, "PATH must be a single existing file.")
    try:
        targets = read(paths[0])
    except OSError, UnicodeDecodeError:
        _fail(parameter, f"'{paths[0]}' cannot be read as a UTF-8 text file.")
    if not targets:
        _fail(parameter, f"'{paths[0]}' lists no targets.")
    # Never echo a line: the wrong file, even one holding secrets, may be given.
    for number, target in enumerate(targets, start=1):
        if not target.is_file() and not target.is_dir():
            _fail(parameter, f"target {number} in '{paths[0]}' does not exist.")
    return targets


def check_extensions(raw: str | None, extensions: list[str]) -> None:
    """Require a given ``--ext`` to name supported file types only.

    Author: Ron Webb
    Since: 3.0.0
    """
    if raw is None:
        return
    if not extensions:
        _fail("--ext", "at least one file type is required.")
    unsupported = [e for e in extensions if e not in EXTENSION_TO_LANGUAGE]
    if unsupported:
        _fail("--ext", f"unsupported file type(s): {', '.join(unsupported)}.")


def check_output_name(output: str) -> None:
    """Require ``--output`` to be a plain, legal file name.

    Author: Ron Webb
    Since: 3.0.0
    """
    if not output.strip():
        _fail("--output", "a file name is required.")
    if any(separator in output for separator in (os.sep, os.altsep) if separator):
        _fail("--output", "must not contain folders; use --output-dir.")
    if output in (".", "..") or not _is_legal_name(output):
        _fail("--output", f"'{output}' is not a legal file name.")


def check_output_dir(output_dir: Path) -> None:
    """Require ``--output-dir`` to be a folder, or one that can be created.

    Author: Ron Webb
    Since: 3.0.0
    """
    if not _has_folder_ancestor(output_dir):
        _fail("--output-dir", f"'{output_dir}' is not a folder and cannot be one.")
    _check_new_names("--output-dir", output_dir)


def check_workers(workers: int) -> None:
    """Require at least one worker thread.

    Author: Ron Webb
    Since: 3.0.0
    """
    if workers < 1:
        _fail("--workers", "must be 1 or greater.")


def check_db(db_path: Path, check_database: Callable[[Path], None]) -> None:
    """Require ``--db`` to be usable, as judged by *check_database*.

    Author: Ron Webb
    Since: 3.0.0
    """
    if db_path.is_dir():
        _fail("--db", f"'{db_path}' is a folder.")
    if not db_path.parent.is_dir():
        _fail("--db", f"the folder of '{db_path}' does not exist.")
    _check_new_names("--db", db_path)
    try:
        check_database(db_path)
    except ValueError:
        _fail("--db", f"'{db_path}' cannot be used as the scratch database.")


def check_min_count(min_count: int) -> None:
    """Require a ``--min`` of zero or more.

    Author: Ron Webb
    Since: 3.0.0
    """
    if min_count < 0:
        _fail("--min", "must be 0 or greater.")


def check_literals(raw: str | None, literals: set[str]) -> None:
    """Require a given ``--literals`` to name at least one value.

    Author: Ron Webb
    Since: 3.0.0
    """
    if raw is not None and not literals:
        _fail("--literals", "at least one literal value is required.")


def check_mutually_exclusive(baseline: str | None, write_baseline: str | None) -> None:
    """Reject using a baseline and recording one in the same run.

    Author: Ron Webb
    Since: 3.0.0
    """
    if baseline is not None and write_baseline is not None:
        raise click.UsageError(
            f"{_BASELINE} and {_WRITE_BASELINE} cannot be used together."
        )


def check_baseline(
    value: str, reserved: list[Path], load: Callable[[Path], Baseline]
) -> Baseline:
    """Return the baseline named by ``--baseline``, loaded with *load*.

    Author: Ron Webb
    Since: 3.0.0
    """
    path = _check_baseline_path(_BASELINE, value, reserved)
    try:
        return load(path)
    except OSError as exc:
        _fail(_BASELINE, f"cannot read '{value}': {exc.strerror}.")
    except ValueError:
        _fail(_BASELINE, f"'{value}' is not a valid litscan baseline.")


def check_write_baseline(
    value: str, reserved: list[Path], is_baseline: Callable[[Path], bool]
) -> Path:
    """Return the ``--write-baseline`` target if it is safe to write.

    Only a previous baseline, recognised by *is_baseline*, may be overwritten.

    Author: Ron Webb
    Since: 3.0.0
    """
    path = _check_baseline_path(_WRITE_BASELINE, value, reserved)
    if path.is_dir():
        _fail(_WRITE_BASELINE, f"'{value}' is a folder.")
    if not _has_folder_ancestor(path.parent):
        _fail(_WRITE_BASELINE, f"the folder of '{value}' cannot be created.")
    _check_new_names(_WRITE_BASELINE, path)
    if path.exists() and not is_baseline(path):
        _fail(
            _WRITE_BASELINE,
            f"'{value}' exists and is not a litscan baseline; it was not overwritten.",
        )
    return path
