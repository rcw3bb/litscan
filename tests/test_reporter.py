"""Tests for reporter module.

Author: Ron Webb
Since: 1.0.0
"""

from __future__ import annotations

import json
from pathlib import Path

from litscan.reporter import _build_html, _write_html, _write_json, write_outputs
from litscan.scanner import LiteralGroup


def _make_group(literal: str, count: int, files: list[str]) -> LiteralGroup:
    """Return a minimal LiteralGroup fixture."""
    return LiteralGroup(count=count, literal=literal, files=files)


def test_write_json_creates_file(tmp_path: Path) -> None:
    """It should create a JSON file at the given path."""
    groups = [_make_group("'hello'", 2, ["src/a.js:1:0", "src/a.js:2:0"])]
    out = tmp_path / "report.json"
    _write_json(groups, out, "2026-01-01 00:00:00", ["src"], 0, "both", [])
    assert out.exists()


def test_write_json_structure(tmp_path: Path) -> None:
    """The JSON file should contain application, version, run-date, and findings."""
    groups = [_make_group("42", 1, ["main.py:10:4"])]
    out = tmp_path / "report.json"
    _write_json(groups, out, "2026-05-31 12:00:00", ["src"], 0, "both", [])
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["application"] == "litscan"
    assert "version" in data
    assert data["run-date"] == "2026-05-31 12:00:00"
    assert len(data["findings"]) == 1
    assert data["findings"][0]["literal"] == "42"


def test_write_json_metadata_content(tmp_path: Path) -> None:
    """The JSON file should contain paths-scanned, min-count, mode, and literals."""
    groups = [_make_group("42", 1, ["main.py:10:4"])]
    out = tmp_path / "report.json"
    _write_json(
        groups, out, "2026-05-31 12:00:00", ["src", "tests"], 2, "number", ["42"]
    )
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["paths-scanned"] == ["src", "tests"]
    assert data["min-count"] == 2
    assert data["mode"] == "number"
    assert data["literals"] == ["42"]


def test_write_json_findings_content(tmp_path: Path) -> None:
    """Each finding should preserve count and files from the group."""
    groups = [_make_group('"Ron"', 3, ["a.py:1:0", "b.py:2:4", "c.py:5:8"])]
    out = tmp_path / "report.json"
    _write_json(groups, out, "2026-01-01 00:00:00", ["src"], 0, "both", [])
    data = json.loads(out.read_text(encoding="utf-8"))
    finding = data["findings"][0]
    assert finding["count"] == 3
    assert finding["literal"] == '"Ron"'
    assert finding["files"] == ["a.py:1:0", "b.py:2:4", "c.py:5:8"]


def test_build_html_returns_string(tmp_path: Path) -> None:
    """_build_html should return a non-empty HTML string."""
    groups = [_make_group("'test'", 1, ["f.py:1:0"])]
    result = _build_html(groups, "2026-01-01 00:00:00", ["src"], 0, "both", [])
    assert isinstance(result, str)
    assert result.startswith("<!DOCTYPE html>")


def test_build_html_contains_literal(tmp_path: Path) -> None:
    """The HTML output should contain the literal value."""
    groups = [_make_group("'unique_literal'", 1, ["x.py:5:2"])]
    result = _build_html(groups, "2026-01-01 00:00:00", ["src"], 0, "both", [])
    assert "'unique_literal'" in result


def test_build_html_contains_counts(tmp_path: Path) -> None:
    """The HTML output should include the total and unique literal counts."""
    groups = [
        _make_group("'a'", 3, ["f.py:1:0", "f.py:2:0", "f.py:3:0"]),
        _make_group("'b'", 1, ["f.py:4:0"]),
    ]
    result = _build_html(groups, "2026-01-01 00:00:00", ["src"], 0, "both", [])
    # total = 4, unique = 2
    assert "4 literals" in result
    assert "2 unique" in result


def test_build_html_contains_metadata(tmp_path: Path) -> None:
    """The HTML output should include paths scanned, min count, mode, and literals."""
    groups = [_make_group("'a'", 1, ["f.py:1:0"])]
    result = _build_html(
        groups, "2026-01-01 00:00:00", ["src", "tests"], 3, "string", ["a", "b"]
    )
    assert "src" in result and "tests" in result
    assert "Minimum count: 3" in result
    assert "Mode: string" in result
    assert "a, b" in result


def test_build_html_escapes_special_chars() -> None:
    """The HTML output should escape angle brackets in literal data cells."""
    groups = [_make_group("<script>", 1, ["evil.js:1:0"])]
    result = _build_html(groups, "2026-01-01 00:00:00", ["src"], 0, "both", [])
    assert "&lt;script&gt;" in result
    # The unescaped value must not appear inside a <code> element
    assert "<code><script>" not in result


def test_write_html_creates_file(tmp_path: Path) -> None:
    """It should create an HTML file at the given path."""
    groups = [_make_group("'hi'", 1, ["f.py:1:0"])]
    out = tmp_path / "report.html"
    _write_html(groups, out, "2026-01-01 00:00:00", ["src"], 0, "both", [])
    assert out.exists()
    content = out.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in content


def test_write_outputs_json_format(tmp_path: Path) -> None:
    """write_outputs with fmt='json' should write only a .json file."""
    groups = [_make_group("1", 1, ["f.py:1:0"])]
    written = write_outputs(groups, tmp_path, "out", "json", paths_scanned=["src"])
    assert len(written) == 1
    assert written[0].suffix == ".json"
    assert (tmp_path / "out.json").exists()
    assert not (tmp_path / "out.html").exists()


def test_write_outputs_html_format(tmp_path: Path) -> None:
    """write_outputs with fmt='html' should write only an .html file."""
    groups = [_make_group("1", 1, ["f.py:1:0"])]
    written = write_outputs(groups, tmp_path, "out", "html", paths_scanned=["src"])
    assert len(written) == 1
    assert written[0].suffix == ".html"
    assert (tmp_path / "out.html").exists()
    assert not (tmp_path / "out.json").exists()


def test_write_outputs_all_format(tmp_path: Path) -> None:
    """write_outputs with fmt='all' should write both .json and .html files."""
    groups = [_make_group("1", 1, ["f.py:1:0"])]
    written = write_outputs(groups, tmp_path, "out", "all", paths_scanned=["src"])
    assert len(written) == 2
    assert (tmp_path / "out.json").exists()
    assert (tmp_path / "out.html").exists()


def test_write_outputs_creates_missing_directory(tmp_path: Path) -> None:
    """write_outputs should create the output directory when it does not exist."""
    groups = [_make_group("'x'", 1, ["f.py:1:0"])]
    out_dir = tmp_path / "nested" / "deep"
    write_outputs(groups, out_dir, "report", "json", paths_scanned=["src"])
    assert (out_dir / "report.json").exists()


def test_write_outputs_returns_paths(tmp_path: Path) -> None:
    """write_outputs should return Path objects for every file written."""
    groups = [_make_group("'x'", 1, ["f.py:1:0"])]
    written = write_outputs(groups, tmp_path, "result", "all", paths_scanned=["src"])
    assert all(isinstance(p, Path) for p in written)


def test_write_outputs_marks_a_baseline_comparison(tmp_path: Path) -> None:
    """Both formats must say a baseline was used and show its counts."""
    group = _make_group('"abc"', 2, ["a.py:1:0"])
    group["baseline-count"] = 31
    group["current-count"] = 33

    write_outputs([group], tmp_path, "out", "all", ["src"], baseline_file="<old>.json")
    data = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    page = (tmp_path / "out.html").read_text(encoding="utf-8")

    assert data["baseline"] == {"file": "<old>.json"}
    assert data["findings"][0]["baseline-count"] == 31
    assert data["findings"][0]["current-count"] == 33
    assert "Compared with baseline: <code>&lt;old&gt;.json</code>" in page
    assert "<th>Baseline</th><th>Current</th>" in page
    assert '<td class="count">31</td><td class="count">33</td>' in page
    assert "literals above the baseline" in page


def test_write_outputs_marks_a_baseline_with_no_findings(tmp_path: Path) -> None:
    """An empty result must not look like a codebase without literals."""
    write_outputs([], tmp_path, "out", "all", ["src"], baseline_file="base.json")

    page = (tmp_path / "out.html").read_text(encoding="utf-8")
    data = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))

    assert "Compared with baseline: <code>base.json</code>" in page
    assert data["baseline"] == {"file": "base.json"}


def test_write_outputs_without_baseline_adds_nothing(tmp_path: Path) -> None:
    """Reports made without a baseline keep their existing content."""
    write_outputs([_make_group("'x'", 1, ["f.py:1:0"])], tmp_path, "out", "all", [])

    page = (tmp_path / "out.html").read_text(encoding="utf-8")
    data = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))

    assert "baseline" not in data
    assert "baseline" not in page.lower()


def test_write_outputs_defaults_metadata(tmp_path: Path) -> None:
    """write_outputs should default min-count to 0, mode to 'both', literals to []."""
    groups = [_make_group("'x'", 1, ["f.py:1:0"])]
    write_outputs(groups, tmp_path, "out", "json", paths_scanned=["src"])
    data = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    assert data["min-count"] == 0
    assert data["mode"] == "both"
    assert data["literals"] == []
