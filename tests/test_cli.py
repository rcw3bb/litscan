"""Tests for cli module.

Author: Ron Webb
Since: 1.0.0
"""

from __future__ import annotations

from pathlib import Path
import json
import logging
import os
import shutil
import subprocess
import sys

import pytest
from braincraft.ignorefile import IgnoreFile
from click.testing import CliRunner, Result

from litscan import cli, startup_boundary

_FIXTURES = Path(__file__).parent / "fixtures"
_CLI_PROJECT = _FIXTURES / "cli_project"
_LITSCAN_EXE = shutil.which("litscan")


def test_parse_paths_single_path() -> None:
    """It should parse a single path string into a one-element list."""
    result = cli._parse_paths("/src/project")
    assert result == [Path("/src/project")]


def test_parse_paths_multiple_paths() -> None:
    """It should parse a semicolon-separated string into multiple Path objects."""
    result = cli._parse_paths("src; lib ; tests")
    assert result == [Path("src"), Path("lib"), Path("tests")]


def test_parse_paths_ignores_empty_segments() -> None:
    """It should skip empty segments produced by trailing or double semicolons."""
    result = cli._parse_paths("src;;lib;")
    assert result == [Path("src"), Path("lib")]


def test_read_target_list_parses_one_path_per_line(tmp_path: Path) -> None:
    """It should parse one target path per line into a list of Path objects."""
    list_file = tmp_path / "targets.txt"
    list_file.write_text("src\nlib\ntests\n", encoding="utf-8")

    result = cli._read_target_list(list_file)

    assert result == [Path("src"), Path("lib"), Path("tests")]


def test_read_target_list_skips_blank_and_comment_lines(tmp_path: Path) -> None:
    """It should skip blank lines and lines starting with '#'."""
    list_file = tmp_path / "targets.txt"
    list_file.write_text("src\n\n# a comment\n  \nlib\n", encoding="utf-8")

    result = cli._read_target_list(list_file)

    assert result == [Path("src"), Path("lib")]


def test_discover_files_for_file_and_dir(tmp_path: Path) -> None:
    """It should discover files from both file and directory inputs."""
    sample_file = tmp_path / "sample.js"
    sample_file.write_text("var x = 1;\n", encoding="utf-8")
    nested = tmp_path / "pkg"
    nested.mkdir()
    nested_file = nested / "mod.ts"
    nested_file.write_text("const y = 2;\n", encoding="utf-8")

    file_result = cli.discover_files(sample_file, [])
    dir_result = cli.discover_files(tmp_path, [])

    assert file_result == [sample_file]
    assert nested_file in dir_result


def test_discover_files_extension_filter(tmp_path: Path) -> None:
    """It should return only files matching the given extensions."""
    js_file = tmp_path / "app.js"
    js_file.write_text("var a = 1;", encoding="utf-8")
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("hello", encoding="utf-8")

    result = cli.discover_files(tmp_path, [".js"])

    assert js_file in result
    assert txt_file not in result


def test_discover_files_no_match_returns_empty(tmp_path: Path) -> None:
    """It should return an empty list when no files match the extensions."""
    (tmp_path / "app.js").write_text("x = 1;", encoding="utf-8")
    result = cli.discover_files(tmp_path, [".py"])
    assert result == []


def test_discover_files_nonexistent_path_returns_empty(tmp_path: Path) -> None:
    """It should return an empty list for a path that does not exist."""
    result = cli.discover_files(tmp_path / "missing", [])
    assert result == []


def test_main_returns_zero_when_no_files(tmp_path: Path, monkeypatch) -> None:
    """It should return zero when there are no files to scan."""
    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    monkeypatch.setattr(cli, "discover_files", lambda _path, _ext, _ignore=None: [])
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path)])

    assert result.exit_code == 0


def test_main_writes_json_for_discovered_file(tmp_path: Path, monkeypatch) -> None:
    """It should write a JSON file with discovered literal occurrences."""
    sample_file = tmp_path / "example.js"
    sample_file.write_text("name = 'Ron';\n", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path), "--output-dir", str(out_dir)])
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 1
    assert any(g["literal"] == "'Ron'" for g in data["findings"])
    assert any("example.js" in f for g in data["findings"] for f in g["files"])


def test_main_ext_flag_filters_files(tmp_path: Path, monkeypatch) -> None:
    """It should only scan files matching --ext when the flag is provided."""
    js_file = tmp_path / "app.js"
    js_file.write_text("x = 'hello';", encoding="utf-8")
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("y = 'world';", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--ext", "js", "--output-dir", str(out_dir)]
    )
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))
    all_files = [f for g in data["findings"] for f in g["files"]]

    assert result.exit_code == 1
    assert any("app.js" in f for f in all_files)
    assert not any("notes.txt" in f for f in all_files)


def test_main_json_contains_count_and_files(tmp_path: Path, monkeypatch) -> None:
    """It should write a JSON file with count and file locations per literal."""
    sample_file = tmp_path / "code.js"
    # 'hello' appears twice, 42 appears once
    sample_file.write_text("x = 'hello'; y = 'hello'; z = 42;", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path), "--output-dir", str(out_dir)])
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))
    hello_group = next(g for g in data["findings"] if g["literal"] == "'hello'")

    assert result.exit_code == 1
    assert hello_group["count"] == 2
    assert len(hello_group["files"]) == 2


def test_main_default_output_dir_is_reports(tmp_path: Path, monkeypatch) -> None:
    """It should write the output into the 'reports' directory by default."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 'default';", encoding="utf-8")
    reports_dir = tmp_path / "reports"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path)])

    assert result.exit_code == 1
    assert (reports_dir / "litscan-output.json").exists()


def test_main_output_dir_places_file_in_directory(tmp_path: Path, monkeypatch) -> None:
    """It should write the output file inside the given --output-dir."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 'hi';", encoding="utf-8")
    out_dir = tmp_path / "results"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path), "--output-dir", str(out_dir)])
    expected_file = out_dir / "litscan-output.json"

    assert result.exit_code == 1
    assert expected_file.exists()
    data = json.loads(expected_file.read_text(encoding="utf-8"))
    assert any(g["literal"] == "'hi'" for g in data["findings"])


def test_main_output_dir_creates_missing_directory(tmp_path: Path, monkeypatch) -> None:
    """It should create the output directory when it does not yet exist."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 42;", encoding="utf-8")
    out_dir = tmp_path / "nested" / "deep"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path), "--output-dir", str(out_dir)])

    assert result.exit_code == 1
    assert (out_dir / "litscan-output.json").exists()


def test_main_output_dir_with_custom_filename(tmp_path: Path, monkeypatch) -> None:
    """It should use the stem of --output as the base filename inside --output-dir."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 'test';", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--output", "custom", "--output-dir", str(out_dir)]
    )

    assert result.exit_code == 1
    assert (out_dir / "custom.json").exists()


def test_main_format_html_writes_html_file(tmp_path: Path, monkeypatch) -> None:
    """It should write an HTML file when --format html is supplied."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 'hi';", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--format", "html", "--output-dir", str(out_dir)]
    )
    html_file = out_dir / "litscan-output.html"

    assert result.exit_code == 1
    assert html_file.exists()
    assert not (out_dir / "litscan-output.json").exists()
    content = html_file.read_text(encoding="utf-8")
    assert "LitScan" in content and "Report" in content
    assert "'hi'" in content


def test_main_format_html_escapes_special_characters(
    tmp_path: Path, monkeypatch
) -> None:
    """It should HTML-escape literal values in the HTML report."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text('x = "<b>bold</b>";\n', encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--format", "html", "--output-dir", str(out_dir)]
    )
    content = (out_dir / "litscan-output.html").read_text(encoding="utf-8")

    assert result.exit_code == 1
    assert "&lt;b&gt;bold&lt;/b&gt;" in content


def test_main_format_all_writes_both_files(tmp_path: Path, monkeypatch) -> None:
    """It should write both JSON and HTML files when --format all is supplied."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 'both';", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--format", "all", "--output-dir", str(out_dir)]
    )

    assert result.exit_code == 1
    assert (out_dir / "litscan-output.json").exists()
    assert (out_dir / "litscan-output.html").exists()
    json_data = json.loads(
        (out_dir / "litscan-output.json").read_text(encoding="utf-8")
    )
    assert any(g["literal"] == "'both'" for g in json_data["findings"])
    html_content = (out_dir / "litscan-output.html").read_text(encoding="utf-8")
    assert "'both'" in html_content


def test_main_logs_app_header_on_startup(tmp_path: Path, monkeypatch, caplog) -> None:
    """It should log the application name and version as a header on startup."""
    (tmp_path / "code.js").write_text("x = 1;", encoding="utf-8")
    out_dir = tmp_path / "out"
    test_logger = logging.getLogger("test.cli.header")

    monkeypatch.setattr(cli, "setup_logger", lambda _name: test_logger)
    runner = CliRunner()

    with caplog.at_level(logging.INFO, logger="test.cli.header"):
        runner.invoke(cli.main, [str(tmp_path), "--output-dir", str(out_dir)])

    assert any("litscan v" in r.message for r in caplog.records)


def test_main_format_json_explicit_writes_only_json(
    tmp_path: Path, monkeypatch
) -> None:
    """It should write only a JSON file when --format json is supplied explicitly."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 99;", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--format", "json", "--output-dir", str(out_dir)]
    )

    assert result.exit_code == 1
    assert (out_dir / "litscan-output.json").exists()
    assert not (out_dir / "litscan-output.html").exists()


def test_main_multiple_comma_separated_paths(tmp_path: Path, monkeypatch) -> None:
    """It should scan and merge findings from all comma-separated target paths."""
    dir_a = tmp_path / "a"
    dir_a.mkdir()
    (dir_a / "file_a.js").write_text("x = 'alpha';", encoding="utf-8")
    dir_b = tmp_path / "b"
    dir_b.mkdir()
    (dir_b / "file_b.js").write_text("x = 'beta';", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(cli.main, [f"{dir_a};{dir_b}", "--output-dir", str(out_dir)])
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))
    all_literals = [g["literal"] for g in data["findings"]]

    assert result.exit_code == 1
    assert "'alpha'" in all_literals
    assert "'beta'" in all_literals


def test_main_multiple_paths_deduplicates_overlapping_files(
    tmp_path: Path, monkeypatch
) -> None:
    """It should not double-count literals when the same file appears in two paths."""
    sub = tmp_path / "src"
    sub.mkdir()
    (sub / "code.js").write_text("x = 'once';", encoding="utf-8")
    out_dir = tmp_path / "out"

    # Pass the sub-directory and its parent – code.js would appear twice without dedup
    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [f"{sub};{tmp_path}", "--output-dir", str(out_dir)]
    )
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))
    once_group = next(g for g in data["findings"] if g["literal"] == "'once'")

    assert result.exit_code == 1
    assert once_group["count"] == 1


def test_main_workers_flag_is_accepted(tmp_path: Path, monkeypatch) -> None:
    """It should accept --workers and still produce correct output."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 'parallel';", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--workers", "2", "--output-dir", str(out_dir)]
    )
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 1
    assert any(g["literal"] == "'parallel'" for g in data["findings"])


def test_main_functions_only_flag_excludes_module_level(
    tmp_path: Path, monkeypatch
) -> None:
    """With --functions-only, module-level literals must not appear in the report."""
    sample_file = tmp_path / "code.py"
    sample_file.write_text(
        'MODULE = "top"\ndef foo():\n    x = "inside"\n', encoding="utf-8"
    )
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [str(tmp_path), "--functions-only", "--output-dir", str(out_dir)],
    )
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))
    all_literals = [g["literal"] for g in data["findings"]]

    assert result.exit_code == 1
    assert '"inside"' in all_literals
    assert '"top"' not in all_literals


def test_main_version_flag_prints_version(monkeypatch) -> None:
    """--version should print the program name and version then exit with code 0."""
    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(cli.main, ["--version"])

    assert result.exit_code == 0
    assert "litscan" in result.output
    assert cli.__version__ in result.output


def test_main_keyboard_interrupt_exits_with_code_130(
    tmp_path: Path, monkeypatch
) -> None:
    """A KeyboardInterrupt during scanning must print an interrupted message and exit 130."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 1;", encoding="utf-8")
    out_dir = tmp_path / "out"

    def _raise_interrupt(*_args: object, **_kwargs: object) -> None:
        raise KeyboardInterrupt()

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    monkeypatch.setattr(cli, "_run_concurrent_scan", _raise_interrupt)
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path), "--output-dir", str(out_dir)])

    assert result.exit_code == 130
    assert "interrupted" in result.output.lower()


# ---------------------------------------------------------------------------
# Exit codes
# ---------------------------------------------------------------------------


def _scan(tmp_path: Path, *options: str) -> Result:
    """Scan ``tmp_path/src`` with reports written to ``tmp_path/out``."""
    return CliRunner().invoke(
        cli.main,
        [str(tmp_path / "src"), "--output-dir", str(tmp_path / "out"), *options],
    )


def _source(tmp_path: Path, name: str, content: str) -> Path:
    """Create ``tmp_path/src/name`` holding *content*."""
    source = tmp_path / "src" / name
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(content, encoding="utf-8")
    return source


def _report(tmp_path: Path) -> dict:
    """Return the JSON report written by :func:`_scan`."""
    report = tmp_path / "out" / "litscan-output.json"
    return json.loads(report.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "content, options, expected",
    [
        ("x = 'found';", (), 1),
        ("x = 0;", (), 0),
        ("x = 'once';", ("--min", "2"), 0),
    ],
)
def test_main_exit_code_reports_findings(
    tmp_path: Path, content: str, options: tuple[str, ...], expected: int
) -> None:
    """The exit code must say whether the report holds any findings."""
    _source(tmp_path, "code.js", content)

    assert _scan(tmp_path, *options).exit_code == expected


def test_main_unexpected_error_exits_3_without_traceback(
    tmp_path: Path, monkeypatch
) -> None:
    """A failed run must not look like findings or leak a traceback."""
    _source(tmp_path, "code.js", "x = 'found';")

    def _explode(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "_run_concurrent_scan", _explode)

    result = _scan(tmp_path)

    assert result.exit_code == 3
    assert "RuntimeError" in result.output
    assert "Traceback" not in result.output


def test_main_unreadable_file_exits_3_and_names_it(tmp_path: Path, monkeypatch) -> None:
    """A file that cannot be read fails the run but keeps the other results."""
    _source(tmp_path, "good.js", "x = 'kept';")
    _source(tmp_path, "[id].js", "x = 'lost';")
    real_scan_file = cli.scan_file

    def _scan_file(file_path: Path, **kwargs: object) -> list:
        if file_path.name == "[id].js":
            raise PermissionError(13, "Access is denied", str(file_path))
        return real_scan_file(file_path, **kwargs)

    monkeypatch.setattr(cli, "scan_file", _scan_file)

    result = _scan(tmp_path)

    assert result.exit_code == 3
    assert "[id].js" in result.output
    assert [g["literal"] for g in _report(tmp_path)["findings"]] == ["'kept'"]


def test_main_grammar_failure_exits_3(tmp_path: Path, monkeypatch) -> None:
    """A language that fails to load must not pass as a clean run."""
    _source(tmp_path, "code.js", "x = 'lost';")
    monkeypatch.setattr("litscan.scanner.parse", lambda _source, _language: None)

    result = _scan(tmp_path)

    assert result.exit_code == 3
    assert "code.js" in result.output
    assert _report(tmp_path)["findings"] == []


def test_main_interrupt_during_discovery_exits_130(tmp_path: Path, monkeypatch) -> None:
    """Ctrl+C before scanning starts must not exit with the findings code."""
    _source(tmp_path, "code.js", "x = 'found';")

    def _raise_interrupt(*_args: object, **_kwargs: object) -> None:
        raise KeyboardInterrupt()

    monkeypatch.setattr(cli, "discover_files", _raise_interrupt)

    assert _scan(tmp_path).exit_code == 130


# ---------------------------------------------------------------------------
# Baseline
# ---------------------------------------------------------------------------


def _record(tmp_path: Path, *options: str) -> Result:
    """Scan and write ``tmp_path/base.json``."""
    return _scan(tmp_path, "--write-baseline", str(tmp_path / "base.json"), *options)


def _check(tmp_path: Path, *options: str) -> Result:
    """Scan against ``tmp_path/base.json``."""
    return _scan(tmp_path, "--baseline", str(tmp_path / "base.json"), *options)


def _recorded(tmp_path: Path) -> dict:
    """Return the findings stored in ``tmp_path/base.json``."""
    text = (tmp_path / "base.json").read_text(encoding="utf-8")
    return json.loads(text)["findings"]


def test_main_write_baseline_records_and_reports(tmp_path: Path) -> None:
    """Recording still writes the full report and fails on findings."""
    _source(tmp_path, "a.js", "x = 'abc'; y = 'abc';")

    result = _record(tmp_path)

    assert result.exit_code == 1
    assert _recorded(tmp_path) == {"'abc'": {"src/a.js": 2}}
    assert [g["count"] for g in _report(tmp_path)["findings"]] == [2]


def test_main_baseline_reports_only_what_was_added(tmp_path: Path) -> None:
    """Unchanged code passes; one added occurrence fails."""
    source = _source(tmp_path, "a.js", "x = 'abc';")
    _record(tmp_path)

    unchanged = _check(tmp_path)
    assert unchanged.exit_code == 0
    assert _report(tmp_path)["findings"] == []

    source.write_text("x = 'abc';\ny = 'abc';", encoding="utf-8")
    added = _check(tmp_path)
    (finding,) = _report(tmp_path)["findings"]

    assert added.exit_code == 1
    assert (finding["count"], finding["baseline-count"]) == (1, 1)
    assert len(finding["files"]) == 2


def test_main_baseline_works_from_a_copied_tree(tmp_path: Path) -> None:
    """A baseline must work in another checkout location."""
    original = tmp_path / "original"
    _source(original, "pkg/a.js", "x = 'abc';")
    _record(original)
    copy = tmp_path / "copy"
    shutil.copytree(original, copy)

    assert _check(copy).exit_code == 0


@pytest.mark.parametrize("content", ["x = 0;", None])
def test_main_write_baseline_with_nothing_found(
    tmp_path: Path, content: str | None
) -> None:
    """No findings, or no supported files, still records an empty baseline."""
    (tmp_path / "src").mkdir()
    if content:
        _source(tmp_path, "a.js", content)

    result = _record(tmp_path)

    assert result.exit_code == 0
    assert _recorded(tmp_path) == {}


def test_main_write_baseline_replaces_the_previous_one(tmp_path: Path) -> None:
    """Re-recording never merges."""
    source = _source(tmp_path, "a.js", "x = 'old';")
    _record(tmp_path)
    source.write_text("x = 'new';", encoding="utf-8")

    _record(tmp_path)

    assert _recorded(tmp_path) == {"'new'": {"src/a.js": 1}}


@pytest.mark.parametrize(
    "failure, expected", [(KeyboardInterrupt(), 130), (PermissionError(), 3)]
)
def test_main_unfinished_run_keeps_the_old_baseline(
    tmp_path: Path, monkeypatch, failure: BaseException, expected: int
) -> None:
    """Neither an interrupt nor an unscanned file may change the baseline."""
    source = _source(tmp_path, "a.js", "x = 'old';")
    _record(tmp_path)
    source.write_text("x = 'new';", encoding="utf-8")

    def _raise(*_args: object, **_kwargs: object) -> None:
        raise failure

    monkeypatch.setattr(cli, "scan_file", _raise)
    if isinstance(failure, KeyboardInterrupt):
        monkeypatch.setattr(cli, "_run_concurrent_scan", _raise)

    assert _record(tmp_path).exit_code == expected
    assert _recorded(tmp_path) == {"'old'": {"src/a.js": 1}}


def test_main_rejects_both_baseline_options(tmp_path: Path) -> None:
    """The two options together are rejected before anything is written."""
    _source(tmp_path, "a.js", "x = 'abc';")

    result = _record(tmp_path, "--baseline", str(tmp_path / "base.json"))

    assert result.exit_code == 2
    assert "--write-baseline" in result.output
    assert not (tmp_path / "base.json").exists()
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("content", [None, "not json", '{"findings": []}'])
def test_main_rejects_an_invalid_baseline(tmp_path: Path, content: str | None) -> None:
    """A missing or foreign --baseline file stops the run before scanning."""
    _source(tmp_path, "a.js", "x = 'abc';")
    if content:
        (tmp_path / "base.json").write_text(content, encoding="utf-8")

    result = _check(tmp_path)

    assert result.exit_code == 2
    assert "--baseline" in result.output
    assert "Traceback" not in result.output
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "target", ["src/a.js", "out/litscan-output.json", "scratch.db", "src", ""]
)
def test_main_rejects_an_unsafe_baseline_target(tmp_path: Path, target: str) -> None:
    """--write-baseline must never overwrite anything but a baseline."""
    source = _source(tmp_path, "a.js", "x = 'abc';")
    value = str(tmp_path / target) if target else " "

    result = _scan(
        tmp_path, "--db", str(tmp_path / "scratch.db"), "--write-baseline", value
    )

    assert result.exit_code == 2
    assert "--write-baseline" in result.output
    assert source.read_text(encoding="utf-8") == "x = 'abc';"
    assert not (tmp_path / "out").exists()


def test_main_target_list_never_echoes_file_content(tmp_path: Path) -> None:
    """A wrong file passed as a target list must not leak its lines."""
    wrong_file = tmp_path / "settings.env"
    wrong_file.write_text("API_KEY=sk-not-a-real-secret\n", encoding="utf-8")

    result = CliRunner().invoke(cli.main, [str(wrong_file), "--target-list"])

    assert result.exit_code == 2
    assert "sk-not-a-real-secret" not in result.output
    assert "target 1" in result.output
    assert "settings.env" in result.output


def test_main_target_list_with_a_byte_order_mark(tmp_path: Path) -> None:
    """A list saved by a Windows editor must read the same as any other."""
    _source(tmp_path, "a.js", "x = 'abc';")
    listing = tmp_path / "targets.txt"
    listing.write_text(f"# targets\n{tmp_path / 'src'}\n", encoding="utf-8-sig")

    result = CliRunner().invoke(
        cli.main,
        [str(listing), "--target-list", "--output-dir", str(tmp_path / "out")],
    )

    assert result.exit_code == 1
    assert [g["literal"] for g in _report(tmp_path)["findings"]] == ["'abc'"]


def test_main_mentions_the_baseline_when_no_files_are_found(tmp_path: Path) -> None:
    """A --baseline run says so even when there is nothing to scan."""
    (tmp_path / "src").mkdir()
    _record(tmp_path)

    result = _check(tmp_path)

    assert result.exit_code == 0
    assert "No files found" in result.output
    assert "Compared with baseline" in result.output


# ---------------------------------------------------------------------------
# Broken configuration, which is loaded before the command runs
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name, content",
    [
        ("lit_ignore", "(unclosed-secret"),
        ("config.ini", "secret without a section header"),
        ("config.ini", "[override]\nignore-file = %secret"),
        ("logging.ini", "secret without a section header"),
    ],
)
def test_broken_configuration_is_a_failed_run(
    tmp_path: Path, name: str, content: str
) -> None:
    """It must exit 3, name the file and show neither traceback nor content."""
    _source(tmp_path, "a.js", "x = 'abc';")
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / name).write_text(content, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, "-m", "litscan.cli", "src"],
        capture_output=True,
        text=True,
        check=False,
        cwd=tmp_path,
        env=dict(os.environ, LITSCAN_CONFIG_DIR=str(config_dir)),
    )

    assert result.returncode == 3
    assert name in result.stderr
    assert "Traceback" not in result.stderr
    assert "secret" not in result.stderr


@pytest.mark.parametrize(
    "name, configured",
    [("logging.ini", False), ("not-a-folder", True)],
)
def test_unloadable_package_configuration_is_a_failed_run(
    tmp_path: Path, name: str, configured: bool
) -> None:
    """A stray logging.ini, or LITSCAN_CONFIG_DIR naming a file, exits 3."""
    _source(tmp_path, "a.js", "x = 'abc';")
    (tmp_path / name).write_text("no section header", encoding="utf-8")
    env = dict(os.environ)
    env.pop("LITSCAN_CONFIG_DIR", None)
    if configured:
        env["LITSCAN_CONFIG_DIR"] = str(tmp_path / name)

    result = subprocess.run(
        [sys.executable, "-m", "litscan.cli", "src"],
        capture_output=True,
        text=True,
        check=False,
        cwd=tmp_path,
        env=env,
    )

    assert result.returncode == 3
    assert "cannot load" in result.stderr
    assert "Traceback" not in result.stderr


def test_startup_boundary_exits_3(capsys) -> None:
    """The boundary reports the source and exits with the failed-run code."""
    with pytest.raises(SystemExit) as caught:
        with startup_boundary("config.ini"):
            raise ValueError("secret")

    assert caught.value.code == 3
    error = capsys.readouterr().err
    assert "config.ini" in error
    assert "secret" not in error


def test_main_rejects_a_baseline_that_is_a_report_output(tmp_path: Path) -> None:
    """A report must not overwrite the baseline it is compared with."""
    _source(tmp_path, "a.js", "x = 'abc';")
    target = tmp_path / "out" / "litscan-output.json"
    _scan(tmp_path, "--write-baseline", str(tmp_path / "base.json"))
    target.write_text(
        (tmp_path / "base.json").read_text(encoding="utf-8"), encoding="utf-8"
    )

    result = _scan(tmp_path, "--baseline", str(target))

    assert result.exit_code == 2
    assert "report output" in result.output


def test_main_states_that_a_baseline_was_used(tmp_path: Path) -> None:
    """The reports and the summary say so; other runs do not."""
    _source(tmp_path, "a.js", "x = 'abc';")
    plain = _record(tmp_path, "--format", "all")
    plain_page = (tmp_path / "out" / "litscan-output.html").read_text(encoding="utf-8")

    compared = _check(tmp_path, "--format", "all")
    page = (tmp_path / "out" / "litscan-output.html").read_text(encoding="utf-8")

    assert "above baseline" not in plain.output
    assert "Compared with baseline" not in plain_page
    assert "above baseline" in compared.output
    assert "Compared with baseline" in page
    assert _report(tmp_path)["baseline"] == {"file": str(tmp_path / "base.json")}


def test_discover_files_selects_only_supported_types(tmp_path: Path) -> None:
    """Without --ext, unsupported files are never selected."""
    supported = _source(tmp_path, "a.py", "x = 'abc'")
    _source(tmp_path, "notes.txt", "'ignored'")
    _source(tmp_path, "Makefile", "'ignored'")

    assert cli.discover_files(tmp_path / "src", []) == [supported]


def test_main_never_reads_unsupported_files(tmp_path: Path, monkeypatch) -> None:
    """The scanner is only handed supported files."""
    _source(tmp_path, "a.js", "x = 'abc';")
    _source(tmp_path, "notes.txt", "'ignored'")
    scanned: list[str] = []
    real_scan_file = cli.scan_file

    def _scan_file(file_path: Path, **kwargs: object) -> list:
        scanned.append(file_path.name)
        return real_scan_file(file_path, **kwargs)

    monkeypatch.setattr(cli, "scan_file", _scan_file)

    result = _scan(tmp_path)

    assert scanned == ["a.js"]
    assert "1 file(s)" in result.output


def test_main_warns_about_a_named_unsupported_file(tmp_path: Path) -> None:
    """Naming an unsupported file is reported, not treated as an error."""
    notes = _source(tmp_path, "notes.txt", "'ignored'")

    result = CliRunner().invoke(cli.main, [str(notes)])

    assert result.exit_code == 0
    assert "Unsupported file type" in result.output
    assert "No files found" in result.output


def test_main_scans_a_file_once_however_it_is_spelled(
    tmp_path: Path, monkeypatch
) -> None:
    """A relative and an absolute path to one file must not double its counts."""
    _source(tmp_path, "a.js", "x = 'abc';")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(
        cli.main, [f"src;{tmp_path / 'src'}", "--output-dir", str(tmp_path / "out")]
    )

    assert result.exit_code == 1
    assert [g["count"] for g in _report(tmp_path)["findings"]] == [1]


# ---------------------------------------------------------------------------
# Parameter validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "arguments, parameter",
    [
        (["{tmp}/missing"], "PATH"),
        (["{tmp}/src;{tmp}/missing"], "PATH"),
        ([";"], "PATH"),
        (["{tmp}/src", "--ext", "txt"], "--ext"),
        (["{tmp}/src", "--ext", ""], "--ext"),
        (["{tmp}/src", "--output", "a/b"], "--output"),
        (["{tmp}/src", "--output-dir", "{tmp}/src/a.js"], "--output-dir"),
        (["{tmp}/src", "--workers", "0"], "--workers"),
        (["{tmp}/src", "--db", "{tmp}/src"], "--db"),
        (["{tmp}/src", "--db", "{tmp}/src/a.js"], "--db"),
        (["{tmp}/src", "--min", "-1"], "--min"),
        (["{tmp}/src", "--literals", " ; "], "--literals"),
        (["{tmp}/list.txt", "--target-list"], "--target-list"),
    ],
)
def test_main_rejects_invalid_parameters_before_scanning(
    tmp_path: Path, monkeypatch, arguments: list[str], parameter: str
) -> None:
    """Invalid input must exit 2, name the parameter and touch nothing."""
    _source(tmp_path, "a.js", "x = 'abc';")
    (tmp_path / "list.txt").write_text(str(tmp_path / "missing"), encoding="utf-8")

    def _must_not_run(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("scanning started")

    monkeypatch.setattr(cli, "discover_files", _must_not_run)
    values = [argument.replace("{tmp}", str(tmp_path)) for argument in arguments]

    result = CliRunner().invoke(
        cli.main, ["--output-dir", str(tmp_path / "out"), *values]
    )

    assert result.exit_code == 2
    assert parameter in result.output
    assert "Traceback" not in result.output
    assert not (tmp_path / "out").exists()


def test_main_accepts_output_with_an_extension(tmp_path: Path) -> None:
    """A value that worked before keeps its meaning."""
    _source(tmp_path, "a.js", "x = 'abc';")

    result = _scan(tmp_path, "--output", "named.json")

    assert result.exit_code == 1
    assert (tmp_path / "out" / "named.json").exists()


# ---------------------------------------------------------------------------
# Real subprocess invocations of the installed `litscan` console script,
# scanning the tests/fixtures/cli_project fixture tree.
# ---------------------------------------------------------------------------


@pytest.mark.skipif(_LITSCAN_EXE is None, reason="litscan console script not installed")
def test_cli_command_scans_fixture_project(tmp_path: Path) -> None:
    """Running the real `litscan` command must report literals found on disk."""
    out_dir = tmp_path / "out"

    result = subprocess.run(
        [_LITSCAN_EXE, str(_CLI_PROJECT), "--output-dir", str(out_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))
    all_literals = [g["literal"] for g in data["findings"]]

    assert result.returncode == 1
    assert '"cli_top_secret"' in all_literals
    assert '"cli_nested_hello"' in all_literals


@pytest.mark.skipif(_LITSCAN_EXE is None, reason="litscan console script not installed")
def test_cli_command_ext_flag_excludes_non_matching_files(tmp_path: Path) -> None:
    """--ext on the real command must exclude files outside the given extensions."""
    out_dir = tmp_path / "out"

    result = subprocess.run(
        [
            _LITSCAN_EXE,
            str(_CLI_PROJECT),
            "--ext",
            "py,js",
            "--output-dir",
            str(out_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))
    all_literals = [g["literal"] for g in data["findings"]]

    assert result.returncode == 1
    assert not any("cli_excluded_note" in lit for lit in all_literals)


@pytest.mark.skipif(_LITSCAN_EXE is None, reason="litscan console script not installed")
def test_cli_command_version_flag() -> None:
    """The real `litscan --version` invocation must print the app name and version."""
    result = subprocess.run(
        [_LITSCAN_EXE, "--version"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "litscan" in result.stdout
    assert cli.__version__ in result.stdout


@pytest.mark.skipif(_LITSCAN_EXE is None, reason="litscan console script not installed")
def test_cli_command_no_files_reports_none_found(tmp_path: Path) -> None:
    """The real command must exit 0 and report nothing found for an empty directory."""
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()

    result = subprocess.run(
        [_LITSCAN_EXE, str(empty_dir)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "no files found" in result.stderr.lower()


@pytest.mark.skipif(_LITSCAN_EXE is None, reason="litscan console script not installed")
def test_cli_command_format_html_writes_report(tmp_path: Path) -> None:
    """The real command with --format html must write an HTML report to disk."""
    out_dir = tmp_path / "out"

    result = subprocess.run(
        [
            _LITSCAN_EXE,
            str(_CLI_PROJECT),
            "--format",
            "html",
            "--output-dir",
            str(out_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    html_file = out_dir / "litscan-output.html"

    assert result.returncode == 1
    assert html_file.exists()
    assert "cli_top_secret" in html_file.read_text(encoding="utf-8")


@pytest.mark.skipif(_LITSCAN_EXE is None, reason="litscan console script not installed")
def test_cli_command_survives_restrictive_stdio_encoding(tmp_path: Path) -> None:
    """The real command must not crash when stdio is forced to ASCII-only."""
    out_dir = tmp_path / "out"
    env = dict(os.environ, PYTHONIOENCODING="ascii")

    result = subprocess.run(
        [_LITSCAN_EXE, str(_CLI_PROJECT), "--output-dir", str(out_dir)],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )

    assert result.returncode == 1
    assert (out_dir / "litscan-output.json").exists()


def test_parse_literals_multiple_values() -> None:
    """It should parse a semicolon-separated string into a set of target values."""
    result = cli._parse_literals("foo; bar ;baz")
    assert result == {"foo", "bar", "baz"}


def test_parse_literals_ignores_empty_segments() -> None:
    """It should skip empty segments produced by trailing or double semicolons."""
    result = cli._parse_literals("foo;;bar;")
    assert result == {"foo", "bar"}


def test_discover_files_prunes_ignored_directory(tmp_path: Path) -> None:
    """discover_files must not descend into a directory matched by the ignore file."""
    kept = tmp_path / "kept.js"
    kept.write_text("x = 1;", encoding="utf-8")
    ignored_dir = tmp_path / "dist"
    ignored_dir.mkdir()
    (ignored_dir / "hidden.js").write_text("y = 2;", encoding="utf-8")

    ignore_file = tmp_path / ".litscanignore"
    ignore_file.write_text("dist/\n", encoding="utf-8")
    ignore = IgnoreFile(ignore_file, base_dir=tmp_path)

    result = cli.discover_files(tmp_path, [], ignore)

    assert kept in result
    assert not any(p.parent == ignored_dir for p in result)


def test_discover_files_ignores_matching_file(tmp_path: Path) -> None:
    """discover_files must skip a single file matched by the ignore file."""
    kept = tmp_path / "kept.js"
    kept.write_text("x = 1;", encoding="utf-8")
    excluded = tmp_path / "excluded.log"
    excluded.write_text("z = 3;", encoding="utf-8")

    ignore_file = tmp_path / ".litscanignore"
    ignore_file.write_text("*.log\n", encoding="utf-8")
    ignore = IgnoreFile(ignore_file, base_dir=tmp_path)

    result = cli.discover_files(tmp_path, [], ignore)

    assert kept in result
    assert excluded not in result


def test_build_ignore_returns_none_when_file_missing(
    tmp_path: Path, monkeypatch
) -> None:
    """_build_ignore must return None and log a warning when the file is absent."""
    monkeypatch.setattr(cli, "CONF_DIR", str(tmp_path))
    monkeypatch.setattr(cli._config, "get_ignore_file", lambda: ".litscanignore")
    monkeypatch.setattr(cli, "PATH_IGNORE_PATH", tmp_path / ".litscanignore")

    result = cli._build_ignore(tmp_path)

    assert result is None


def test_build_ignore_returns_none_on_invalid_utf8(tmp_path: Path, monkeypatch) -> None:
    """_build_ignore must return None instead of raising on non-UTF-8 file content."""
    ignore_file = tmp_path / ".litscanignore"
    ignore_file.write_bytes(b"\xff\xfe*.log\n")
    monkeypatch.setattr(cli, "CONF_DIR", str(tmp_path))
    monkeypatch.setattr(cli._config, "get_ignore_file", lambda: ".litscanignore")
    monkeypatch.setattr(cli, "PATH_IGNORE_PATH", ignore_file)

    result = cli._build_ignore(tmp_path)

    assert result is None


def test_build_ignore_uses_parent_dir_when_base_dir_is_file(
    tmp_path: Path, monkeypatch
) -> None:
    """_build_ignore must anchor to the parent directory when given a file path."""
    ignore_file = tmp_path / ".litscanignore"
    ignore_file.write_text("*.log\n", encoding="utf-8")
    monkeypatch.setattr(cli, "CONF_DIR", str(tmp_path))
    monkeypatch.setattr(cli._config, "get_ignore_file", lambda: ".litscanignore")
    monkeypatch.setattr(cli, "PATH_IGNORE_PATH", ignore_file)
    target_file = tmp_path / "code.py"
    target_file.write_text("x = 1", encoding="utf-8")

    result = cli._build_ignore(target_file)

    assert result is not None
    assert not result.is_ignored(tmp_path / "code.py")
    assert result.is_ignored(tmp_path / "app.log")


def test_build_ignore_uses_configured_custom_filename(
    tmp_path: Path, monkeypatch
) -> None:
    """_build_ignore must use the config.ini-configured filename when present."""
    custom_file = tmp_path / "custom.ignore"
    custom_file.write_text("*.log\n", encoding="utf-8")
    monkeypatch.setattr(cli, "CONF_DIR", str(tmp_path))
    monkeypatch.setattr(cli._config, "get_ignore_file", lambda: "custom.ignore")
    monkeypatch.setattr(cli, "PATH_IGNORE_PATH", tmp_path / ".litscanignore")

    result = cli._build_ignore(tmp_path)

    assert result is not None
    assert result.is_ignored(tmp_path / "app.log")


def test_build_ignore_falls_back_to_default_when_custom_missing(
    tmp_path: Path, monkeypatch
) -> None:
    """_build_ignore must fall back to the built-in ignore file when the configured one is absent."""
    default_file = tmp_path / ".litscanignore"
    default_file.write_text("*.log\n", encoding="utf-8")
    monkeypatch.setattr(cli, "CONF_DIR", str(tmp_path))
    monkeypatch.setattr(cli._config, "get_ignore_file", lambda: "custom.ignore")
    monkeypatch.setattr(cli, "PATH_IGNORE_PATH", default_file)

    result = cli._build_ignore(tmp_path)

    assert result is not None
    assert result.is_ignored(tmp_path / "app.log")


def test_build_ignore_returns_none_when_custom_and_default_missing(
    tmp_path: Path, monkeypatch
) -> None:
    """_build_ignore must return None when neither the custom nor default file exists."""
    monkeypatch.setattr(cli, "CONF_DIR", str(tmp_path))
    monkeypatch.setattr(cli._config, "get_ignore_file", lambda: "custom.ignore")
    monkeypatch.setattr(cli, "PATH_IGNORE_PATH", tmp_path / ".litscanignore")

    result = cli._build_ignore(tmp_path)

    assert result is None


def test_main_min_option_filters_low_count_literals(
    tmp_path: Path, monkeypatch
) -> None:
    """--min should exclude literal groups whose count is below the threshold."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text(
        "a = 'many'; b = 'many'; c = 'many'; d = 'once';", encoding="utf-8"
    )
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--min", "2", "--output-dir", str(out_dir)]
    )
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))
    all_literals = [g["literal"] for g in data["findings"]]

    assert result.exit_code == 1
    assert "'many'" in all_literals
    assert "'once'" not in all_literals
    assert data["min-count"] == 2


def test_main_mode_string_excludes_numbers(tmp_path: Path, monkeypatch) -> None:
    """--mode string should exclude numeric literals from the report."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 'hello'; y = 42;", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--mode", "string", "--output-dir", str(out_dir)]
    )
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))
    all_literals = [g["literal"] for g in data["findings"]]

    assert result.exit_code == 1
    assert "'hello'" in all_literals
    assert "42" not in all_literals
    assert data["mode"] == "string"


def test_main_literals_option_restricts_report(tmp_path: Path, monkeypatch) -> None:
    """--literals should restrict the report to the given decoded target values."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 'foo'; y = 'bar'; z = 'baz';", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [str(tmp_path), "--literals", "foo;bar", "--output-dir", str(out_dir)],
    )
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))
    all_literals = [g["literal"] for g in data["findings"]]

    assert result.exit_code == 1
    assert "'foo'" in all_literals
    assert "'bar'" in all_literals
    assert "'baz'" not in all_literals
    assert sorted(data["literals"]) == ["bar", "foo"]


def test_main_literals_option_excludes_multiline_literal(
    tmp_path: Path, monkeypatch
) -> None:
    """--literals must never match a multi-line literal, even if it decodes to a target."""
    sample_file = tmp_path / "code.py"
    sample_file.write_text('x = """foo\nfoo"""\n', encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [str(tmp_path), "--literals", "foo\nfoo", "--output-dir", str(out_dir)],
    )
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 0
    assert not data["findings"]


def test_main_json_contains_paths_scanned(tmp_path: Path, monkeypatch) -> None:
    """The JSON report must list the resolved --path entries under paths-scanned."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 'scanned';", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path), "--output-dir", str(out_dir)])
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 1
    assert data["paths-scanned"] == [str(tmp_path)]


def test_main_target_list_scans_listed_targets(tmp_path: Path, monkeypatch) -> None:
    """--target-list should scan the targets listed in the given file."""
    sample_file = tmp_path / "code.js"
    sample_file.write_text("x = 'listed';", encoding="utf-8")
    list_file = tmp_path / "targets.txt"
    list_file.write_text(f"{sample_file}\n", encoding="utf-8")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [str(list_file), "--target-list", "--output-dir", str(out_dir)],
    )
    data = json.loads((out_dir / "litscan-output.json").read_text(encoding="utf-8"))
    all_literals = [g["literal"] for g in data["findings"]]

    assert result.exit_code == 1
    assert "'listed'" in all_literals


def test_main_target_list_rejects_multiple_paths(tmp_path: Path, monkeypatch) -> None:
    """--target-list should reject a PATH containing more than one semicolon-separated entry."""
    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(cli.main, [f"{tmp_path};{tmp_path}", "--target-list"])

    assert result.exit_code != 0
    assert "--target-list" in result.output


def test_main_target_list_rejects_directory_path(tmp_path: Path, monkeypatch) -> None:
    """--target-list should reject a PATH that is a directory instead of a file."""
    monkeypatch.setattr(cli, "setup_logger", lambda _name: logging.getLogger("tests"))
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path), "--target-list"])

    assert result.exit_code != 0
    assert "--target-list" in result.output
