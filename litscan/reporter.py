"""Report generation for litscan: JSON and HTML output writers.

Author: Ron Webb
Since: 1.0.0
"""

from __future__ import annotations

import html as _html
import json
from datetime import datetime
from pathlib import Path

from . import __version__
from .scanner import LiteralGroup, ScanReport

DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_CSS = """
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Segoe UI', Arial, sans-serif;
    background: #f5f7fa;
    color: #2c3e50;
    padding: 2em;
  }
  header {
    background: #1a3a5c;
    color: #ffffff;
    border-radius: 8px;
    padding: 1.2em 1.8em;
    margin-bottom: 1.5em;
  }
  header h1 { font-size: 1.6em; font-weight: 700; letter-spacing: 0.02em; }
  header p  { font-size: 0.9em; margin-top: 0.3em; opacity: 0.85; }
  .summary {
    font-size: 0.9em;
    color: #555;
    margin-bottom: 1em;
  }
  .table-wrap { overflow-x: auto; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,.12); }
  table {
    border-collapse: collapse;
    width: 100%;
    background: #ffffff;
    font-size: 0.88em;
  }
  thead tr { background: #1a3a5c; color: #ffffff; }
  th {
    padding: 0.75em 1em;
    text-align: left;
    font-weight: 600;
    letter-spacing: 0.03em;
    white-space: nowrap;
  }
  th.sortable { cursor: pointer; user-select: none; }
  th.sortable:hover { background: #254e80; }
  th.sortable .sort-icon { margin-left: 0.4em; font-size: 0.8em; }
  th.sortable.asc .sort-icon::after { content: '\\25b2'; }
  th.sortable.desc .sort-icon::after { content: '\\25bc'; }
  th.sortable:not(.asc):not(.desc) .sort-icon::after { content: '\\21c5'; opacity: 0.6; }
  .filter-row th { background: #1a3a5c; padding: 0.3em 1em 0.5em; }
  .filter-row input {
    width: 100%;
    padding: 0.3em 0.5em;
    border: 1px solid #3d6b9e;
    border-radius: 4px;
    background: #1e4575;
    color: #fff;
    font-size: 0.85em;
    outline: none;
  }
  .filter-row input::placeholder { color: #aac4e8; }
  .filter-row input:focus { border-color: #7eb3e8; background: #255085; }
  td {
    padding: 0.6em 1em;
    border-bottom: 1px solid #e8ecf0;
    vertical-align: top;
  }
  tbody tr.alt-row { background: #f0f4f8; }
  tbody tr:hover { background: #dde9f7; }
  td.row-num { text-align: right; color: #7f8c8d; font-variant-numeric: tabular-nums; width: 3em; }
  td.count    { text-align: center; font-weight: 600; color: #1a3a5c; width: 5em; }
  td.literal  code {
    background: #eef2f7;
    border-radius: 3px;
    padding: 0.1em 0.4em;
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 0.95em;
    word-break: break-all;
  }
  td.literal code .truncated {
    color: #999;
    font-style: italic;
    cursor: help;
    user-select: none;
  }
  td.locations { font-family: 'Consolas', 'Courier New', monospace; font-size: 0.82em; color: #555; word-break: break-all; }
  footer { margin-top: 1.5em; font-size: 0.8em; color: #aaa; text-align: center; }
"""


def _write_json(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    groups: list[LiteralGroup],
    path: Path,
    run_date: str,
    paths_scanned: list[str],
    min_count: int,
    mode: str,
    literals: list[str],
    baseline_file: str | None = None,
) -> None:
    """Write literal groups as a JSON file.

    Author: Ron Webb
    Since: 1.0.0
    """
    baseline = {} if baseline_file is None else {"baseline": {"file": baseline_file}}
    report: ScanReport = {
        "application": "litscan",
        "version": __version__,
        "run-date": run_date,
        "paths-scanned": paths_scanned,
        "min-count": min_count,
        "mode": mode,
        "literals": literals,
        **baseline,
        "findings": groups,
    }
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def _literal_display(literal: str) -> str:
    """Return HTML for the first line of *literal* with a truncation marker when multiline.

    The truncation marker's tooltip shows the full literal text so users can inspect
    multiline values by hovering over the ellipsis.

    Author: Ron Webb
    Since: 1.0.0
    """
    first_line, _, rest = literal.partition("\n")
    display = _html.escape(first_line, quote=False)
    if rest:
        full_text = _html.escape(literal, quote=True)
        display += f'<span class="truncated" title="{full_text}">\u2026</span>'
    return display


def _build_thead_html(with_baseline: bool = False) -> str:
    """Return the HTML ``<thead>`` element with sortable column headers and an inline filter row.

    *with_baseline* adds the baseline and current count columns.

    Author: Ron Webb
    Since: 1.0.0
    """
    count_headers = "<th>Baseline</th><th>Current</th>" if with_baseline else ""
    count_filters = "<th></th><th></th>" if with_baseline else ""
    return (
        "    <thead>\n"
        "      <tr>"
        "<th>#</th>"
        '<th class="sortable" onclick="litscanSortBy(0)">Literal<span class="sort-icon"></span></th>'
        '<th class="sortable" onclick="litscanSortBy(1)">Count<span class="sort-icon"></span></th>'
        f"{count_headers}"
        "<th>Locations</th>"
        "</tr>\n"
        '      <tr class="filter-row">'
        "<th></th>"
        '<th><input type="text" id="filter-literal" placeholder="Filter literal\u2026"'
        ' oninput="litscanFilter()"></th>'
        '<th><input type="text" id="filter-count" placeholder="e.g. &gt;5"'
        ' oninput="litscanFilter()"></th>'
        f"{count_filters}"
        "<th></th>"
        "</tr>\n"
        "    </thead>\n"
    )


def _build_baseline_notice(baseline_file: str) -> str:
    """Return the header notice for a report compared with *baseline_file*.

    Author: Ron Webb
    Since: 3.0.0
    """
    return (
        '    <p style="background:#ffd666;color:#1a3a5c;border-radius:4px;'
        'padding:0.5em 0.8em;margin:0.6em 0;opacity:1;font-weight:700">'
        f"Compared with baseline: <code>{_html.escape(baseline_file)}</code>. "
        "Only findings above the baseline are shown.</p>\n"
    )


def _build_html_scaffold(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    run_date: str,
    total: int,
    unique: int,
    rows_html: str,
    script: str,
    paths_scanned: list[str],
    min_count: int,
    mode: str,
    literals: list[str],
    baseline_file: str | None = None,
) -> str:
    """Wrap table body and script into a complete HTML document.

    Calls :func:`_build_thead_html` to produce the sortable column headers.

    Author: Ron Webb
    Since: 1.0.0
    """
    thead = _build_thead_html(baseline_file is not None)
    notice = "" if baseline_file is None else _build_baseline_notice(baseline_file)
    above = "" if baseline_file is None else " above the baseline"
    paths_html = "<br>".join(_html.escape(p, quote=False) for p in paths_scanned)
    literals_html = (
        ", ".join(_html.escape(v, quote=False) for v in literals) or "(none)"
    )
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="UTF-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"  <title>LitScan {__version__} Report</title>\n"
        "  <style>\n"
        f"{_CSS}"
        "  </style>\n"
        "</head>\n"
        "<body>\n"
        "  <header>\n"
        f"    <h1>LitScan {__version__} Report</h1>\n"
        f"{notice}"
        f"    <p>Date Run: {run_date}</p>\n"
        f"    <p>Paths scanned: {paths_html}</p>\n"
        f"    <p>Minimum count: {min_count}</p>\n"
        f"    <p>Mode: {_html.escape(mode, quote=False)}</p>\n"
        f"    <p>Target literals: {literals_html}</p>\n"
        "  </header>\n"
        f'  <p class="summary">Found {total} literals{above} &mdash; {unique} unique</p>\n'
        '  <div class="table-wrap">\n'
        "  <table>\n"
        f"{thead}"
        "    <tbody>\n"
        f"{rows_html}\n"
        "    </tbody>\n"
        "  </table>\n"
        "  </div>\n"
        f"  <footer>Generated by LitScan {__version__}</footer>\n"
        f"{script}"
        "</body>\n"
        "</html>\n"
    )


def _build_html(  # pylint: disable=too-many-arguments,too-many-positional-arguments,too-many-locals
    groups: list[LiteralGroup],
    run_date: str,
    paths_scanned: list[str],
    min_count: int,
    mode: str,
    literals: list[str],
    baseline_file: str | None = None,
) -> str:
    """Build an HTML report string for the given literal groups.

    Author: Ron Webb
    Since: 1.0.0
    """
    total = sum(g["count"] for g in groups)
    unique = len(groups)

    rows: list[str] = []
    for idx, group in enumerate(groups, start=1):
        literal_display = _literal_display(group["literal"])
        literal_attr = _html.escape(group["literal"], quote=True)
        count = group["count"]
        locations = "<br>".join(_html.escape(f, quote=False) for f in group["files"])
        alt = " alt-row" if idx % 2 == 0 else ""
        totals = ""
        if baseline_file is not None:
            totals = (
                f'<td class="count">{group["baseline-count"]}</td>'
                f'<td class="count">{group["current-count"]}</td>'
            )
        rows.append(
            f'      <tr class="data-row{alt}"'
            f' data-idx="{idx}"'
            f' data-literal="{literal_attr}"'
            f' data-count="{count}">'
            f'<td class="row-num">{idx}</td>'
            f'<td class="literal"><code>{literal_display}</code></td>'
            f'<td class="count">{count}</td>'
            f"{totals}"
            f'<td class="locations">{locations}</td>'
            f"</tr>"
        )
    rows_html = "\n".join(rows)
    script = (
        "<script>\n"
        "(function () {\n"
        "  var sortCol = -1, sortDir = 1;\n"
        "\n"
        "  function sortBy(col) {\n"
        "    if (sortCol === col) { sortDir = -sortDir; }\n"
        "    else { sortCol = col; sortDir = 1; }\n"
        "    applySort();\n"
        "  }\n"
        "\n"
        "  function applySort() {\n"
        "    var tbody = document.querySelector('tbody');\n"
        "    var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr'));\n"
        "    rows.sort(function (a, b) {\n"
        "      var va, vb;\n"
        "      if (sortCol === 0) {\n"
        "        va = a.dataset.literal.toLowerCase();\n"
        "        vb = b.dataset.literal.toLowerCase();\n"
        "      } else if (sortCol === 1) {\n"
        "        va = parseInt(a.dataset.count, 10);\n"
        "        vb = parseInt(b.dataset.count, 10);\n"
        "      } else { return 0; }\n"
        "      if (va < vb) return -sortDir;\n"
        "      if (va > vb) return sortDir;\n"
        "      return 0;\n"
        "    });\n"
        "    rows.forEach(function (r) { tbody.appendChild(r); });\n"
        "    updateNumbers();\n"
        "    restripe();\n"
        "    updateSortIcons();\n"
        "  }\n"
        "\n"
        "  function updateSortIcons() {\n"
        "    var ths = document.querySelectorAll('thead tr:first-child th.sortable');\n"
        "    ths.forEach(function (th, i) {\n"
        "      th.classList.remove('asc', 'desc');\n"
        "      if (i === sortCol) { th.classList.add(sortDir === 1 ? 'asc' : 'desc'); }\n"
        "    });\n"
        "  }\n"
        "\n"
        "  function matchCount(count, filter) {\n"
        "    var m = filter.match(/^(>=|<=|>|<|=)?(\\d+)$/);\n"
        "    if (!m) return true;\n"
        "    var op = m[1] || '=', val = parseInt(m[2], 10);\n"
        "    if (op === '>') return count > val;\n"
        "    if (op === '<') return count < val;\n"
        "    if (op === '>=') return count >= val;\n"
        "    if (op === '<=') return count <= val;\n"
        "    return count === val;\n"
        "  }\n"
        "\n"
        "  function applyFilter() {\n"
        "    var litFilter = document.getElementById('filter-literal').value.toLowerCase();\n"
        "    var cntFilter = document.getElementById('filter-count').value.trim();\n"
        "    var tbody = document.querySelector('tbody');\n"
        "    tbody.querySelectorAll('tr').forEach(function (row) {\n"
        "      var litMatch = !litFilter || row.dataset.literal.toLowerCase().indexOf(litFilter) !== -1;\n"
        "      var cntMatch = !cntFilter || matchCount(parseInt(row.dataset.count, 10), cntFilter);\n"
        "      row.style.display = (litMatch && cntMatch) ? '' : 'none';\n"
        "    });\n"
        "    updateNumbers();\n"
        "    restripe();\n"
        "  }\n"
        "\n"
        "  function updateNumbers() {\n"
        "    var num = 1;\n"
        "    document.querySelectorAll('tbody tr').forEach(function (row) {\n"
        "      if (row.style.display !== 'none') {\n"
        "        row.querySelector('.row-num').textContent = num++;\n"
        "      }\n"
        "    });\n"
        "  }\n"
        "\n"
        "  function restripe() {\n"
        "    var num = 0;\n"
        "    document.querySelectorAll('tbody tr').forEach(function (row) {\n"
        "      if (row.style.display !== 'none') {\n"
        "        num++;\n"
        "        row.classList.toggle('alt-row', num % 2 === 0);\n"
        "      }\n"
        "    });\n"
        "  }\n"
        "\n"
        "  window.litscanSortBy = sortBy;\n"
        "  window.litscanFilter = applyFilter;\n"
        "})();\n"
        "</script>\n"
    )
    return _build_html_scaffold(
        run_date,
        total,
        unique,
        rows_html,
        script,
        paths_scanned,
        min_count,
        mode,
        literals,
        baseline_file,
    )


def _write_html(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    groups: list[LiteralGroup],
    path: Path,
    run_date: str,
    paths_scanned: list[str],
    min_count: int,
    mode: str,
    literals: list[str],
    baseline_file: str | None = None,
) -> None:
    """Write literal groups as an HTML report file.

    Author: Ron Webb
    Since: 1.0.0
    """
    path.write_text(
        _build_html(
            groups,
            run_date,
            paths_scanned,
            min_count,
            mode,
            literals,
            baseline_file,
        ),
        encoding="utf-8",
    )


_WRITERS = {"json": _write_json, "html": _write_html}


def report_paths(output_dir: Path, stem: str, fmt: str) -> list[Path]:
    """Return the report files a run with these options writes.

    Author: Ron Webb
    Since: 3.0.0
    """
    formats = list(_WRITERS) if fmt == "all" else [fmt]
    return [output_dir / f"{stem}.{name}" for name in formats]


def write_outputs(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    groups: list[LiteralGroup],
    output_dir: Path,
    stem: str,
    fmt: str,
    paths_scanned: list[str],
    min_count: int = 0,
    mode: str = "both",
    literals: list[str] | None = None,
    baseline_file: str | None = None,
) -> list[Path]:
    """Write output files according to the requested format.

    *baseline_file* names the baseline the groups were compared with, if any.
    Returns the list of paths written.

    Author: Ron Webb
    Since: 1.0.0
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    run_date = datetime.now().strftime(DATE_FORMAT)
    literals = literals or []
    written = report_paths(output_dir, stem, fmt)
    for target in written:
        _WRITERS[target.suffix[1:]](
            groups,
            target,
            run_date,
            paths_scanned,
            min_count,
            mode,
            literals,
            baseline_file,
        )
    return written
