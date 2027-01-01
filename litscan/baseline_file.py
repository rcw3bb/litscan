"""Read and write the baseline JSON file.

Author: Ron Webb
Since: 3.0.0
"""

from __future__ import annotations

import json
import os
import uuid
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path

from . import __version__
from .baseline import Baseline
from .reporter import DATE_FORMAT

_APPLICATION = "litscan"
_TYPE = "baseline"
_FORMAT_VERSION = 1


def _read_document(path: Path) -> dict[str, object]:
    """Return the JSON object in *path* if it identifies itself as a baseline.

    Raises :class:`ValueError` for any other content.

    Author: Ron Webb
    Since: 3.0.0
    """
    try:
        document = json.loads(path.read_text(encoding="utf-8-sig"))
    except RecursionError as exc:
        raise ValueError("not a litscan baseline") from exc
    if (
        not isinstance(document, dict)
        or document.get("application") != _APPLICATION
        or document.get("type") != _TYPE
    ):
        raise ValueError("not a litscan baseline")
    return document


def _is_count(value: object) -> bool:
    """Return ``True`` when *value* is a positive whole number.

    Author: Ron Webb
    Since: 3.0.0
    """
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _is_findings(findings: object) -> bool:
    """Return ``True`` when *findings* maps literals to per-file counts.

    Author: Ron Webb
    Since: 3.0.0
    """
    return isinstance(findings, dict) and all(
        isinstance(files, dict) and all(map(_is_count, files.values()))
        for files in findings.values()
    )


def load_baseline(path: Path) -> Baseline:
    """Load the baseline stored at *path*.

    Raises :class:`OSError` when it cannot be read and :class:`ValueError` when
    it is not a valid baseline.

    Author: Ron Webb
    Since: 3.0.0
    """
    document = _read_document(path)
    findings = document.get("findings")
    if document.get("format-version") != _FORMAT_VERSION or not _is_findings(findings):
        raise ValueError("not a valid litscan baseline")
    return Baseline(path, findings)


def is_baseline_file(path: Path) -> bool:
    """Return ``True`` when *path* holds a litscan baseline of any format version.

    Author: Ron Webb
    Since: 3.0.0
    """
    try:
        _read_document(path)
    except OSError, ValueError:
        return False
    return True


def save_baseline(path: Path, findings: Mapping[str, Mapping[str, int]]) -> None:
    """Write *findings* to *path*, replacing any previous baseline atomically.

    Author: Ron Webb
    Since: 3.0.0
    """
    document = {
        "application": _APPLICATION,
        "type": _TYPE,
        "format-version": _FORMAT_VERSION,
        "version": __version__,
        "run-date": datetime.now().strftime(DATE_FORMAT),
        "findings": findings,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(document, stream, indent=2, sort_keys=True)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
