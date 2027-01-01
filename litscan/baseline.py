"""Compare literal findings with a recorded baseline.

A baseline records how often each literal occurs in each file. Files are keyed
relative to the folder holding the baseline, so it can be shared between
checkouts and platforms.

Author: Ron Webb
Since: 3.0.0
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .scanner import LiteralGroup
from .store import location_file


@dataclass(frozen=True)
class Baseline:
    """The accepted occurrence counts, as literal key → file key → count.

    Author: Ron Webb
    Since: 3.0.0
    """

    path: Path
    counts: Mapping[str, Mapping[str, int]]


def literal_key(literal: str) -> str:
    """Return *literal* with the line endings that identify it in a baseline.

    Author: Ron Webb
    Since: 3.0.0
    """
    return literal.replace("\r\n", "\n")


def file_key(file_path: str, base_dir: Path) -> str:
    """Return how *file_path* is identified in a baseline held in *base_dir*.

    *base_dir* must be resolved. The key is relative with ``/`` separators, or
    absolute when no relative path exists (another Windows drive).

    Author: Ron Webb
    Since: 3.0.0
    """
    resolved = Path(file_path).resolve()
    try:
        return Path(os.path.relpath(resolved, base_dir)).as_posix()
    except ValueError:
        return resolved.as_posix()


def _index_groups(
    groups: list[LiteralGroup], base_dir: Path
) -> dict[str, tuple[str, dict[str, list[str]]]]:
    """Map each literal key to its reported text and its locations per file key.

    Groups that differ only in line endings are merged under the text that
    sorts first.

    Author: Ron Webb
    Since: 3.0.0
    """
    index: dict[str, tuple[str, dict[str, list[str]]]] = {}
    file_keys: dict[str, str] = {}
    for group in groups:
        key = literal_key(group["literal"])
        literal, by_file = index.get(key, (group["literal"], {}))
        index[key] = (min(literal, group["literal"]), by_file)
        for location in group["files"]:
            file_path = location_file(location)
            if file_path not in file_keys:
                file_keys[file_path] = file_key(file_path, base_dir)
            by_file.setdefault(file_keys[file_path], []).append(location)
    return index


def count_findings(
    groups: list[LiteralGroup], base_dir: Path
) -> dict[str, dict[str, int]]:
    """Count the occurrences in *groups* per literal and file.

    Author: Ron Webb
    Since: 3.0.0
    """
    return {
        key: {name: len(locations) for name, locations in by_file.items()}
        for key, (_, by_file) in _index_groups(groups, base_dir).items()
    }


def compare(groups: list[LiteralGroup], baseline: Baseline) -> list[LiteralGroup]:
    """Return only what *groups* holds beyond *baseline*.

    A finding's ``count`` is the excess; its totals and locations cover the
    files whose count rose. Line and column positions play no part.

    Author: Ron Webb
    Since: 3.0.0
    """
    index = _index_groups(groups, baseline.path.parent.resolve())
    findings: list[LiteralGroup] = []
    for key, (literal, by_file) in index.items():
        accepted = baseline.counts.get(key, {})
        exceeded = {
            name: locations
            for name, locations in by_file.items()
            if len(locations) > accepted.get(name, 0)
        }
        if not exceeded:
            continue
        current = sum(len(locations) for locations in exceeded.values())
        recorded = sum(accepted.get(name, 0) for name in exceeded)
        findings.append(
            {
                "count": current - recorded,
                "literal": literal,
                "files": [loc for locations in exceeded.values() for loc in locations],
                "baseline-count": recorded,
                "current-count": current,
            }
        )
    return sorted(findings, key=lambda g: (-g["count"], g["literal"]))
