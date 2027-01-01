# litscan

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/rcw3bb/litscan/blob/main/LICENSE) [![Version](https://img.shields.io/badge/Version-3.0.0-green.svg)](https://github.com/rcw3bb/litscan/blob/main/CHANGELOG.md) [![Python](https://img.shields.io/badge/Python-3.14%2B-blue)](https://www.python.org/) [![PyPI](https://img.shields.io/badge/PyPI-litscan-orange)](https://pypi.org/project/litscan/)

> A small CLI tool that scans a codebase for string and numeric literals, helping you quickly spot hard-coded values in source files.

## Prerequisites

- Python 3.14+

## Installation

```powershell
pip install litscan
```

## Usage

After installation, litscan is available as a console script:

```powershell
litscan <path> [options]
```

### What is detected

The scanner uses tree-sitter to parse each file and extracts literal nodes per language:

| Language | Extensions | Literal types detected |
|----------|------------|------------------------|
| Python | `.py` `.pyi` | strings, integers, floats |
| JavaScript | `.js` `.mjs` `.cjs` | strings, numbers, template strings |
| TypeScript | `.ts` `.tsx` | strings, numbers, template strings |
| Java | `.java` | string literals, text blocks, integer literals, floating-point literals |
| Go | `.go` | interpreted strings, raw strings, integer literals, float literals |
| Gosu | `.gs` `.gsx` | string literals, integer literals, floating-point literals |
| C | `.c` `.h` | string literals, number literals, char literals |
| C++ | `.cpp` `.cc` `.cxx` `.hpp` `.hxx` | string literals, number literals, char literals |
| C# | `.cs` | string literals, integer literals, real literals |
| Rust | `.rs` | string literals, integer literals, float literals |
| Kotlin | `.kt` `.kts` | string literals, number literals, float literals |
| Swift | `.swift` | string literals, integer literals, real literals |
| Scala | `.scala` | strings, integer literals, floating-point literals |
| Groovy | `.groovy` `.gradle` | string literals, integer literals, floating-point literals |

Only files with an extension in the table above are read. A file you name directly with another extension is skipped with a warning.

Results are grouped by unique literal value and sorted by occurrence count (highest first).

### Arguments

| Argument | Description |
|----------|-------------|
| `path`   | Target directory or file to scan. Multiple paths can be specified, separated by a semicolon (e.g. `src;lib;tests`). Every path must exist. |

### Options

| Option | Default | Description |
|--------|---------|-------------|
| `--ext <exts>` | _(all supported)_ | Comma-separated extensions to include (e.g. `py,js,ts`). Each must be in the table above. |
| `--output <name>` | `litscan-output` | Base name (without extension) for output file(s). A file name only, without folders. |
| `--output-dir <dir>` | `reports` | Directory where output file(s) will be written |
| `--format <fmt>` | `json` | Output format: `json`, `html`, or `all` |
| `--workers <n>` | `min(32, cpu_count + 4)` | Number of parallel worker threads used during scanning (1 or more) |
| `--db <path>` | `<system-temp>/litscan.db` | Path to the SQLite scratch database that stores occurrences during a scan run. Session records are removed after the report is written. |
| `--functions-only` | _(off)_ | Scan only literals that appear inside function or method implementations. Supported languages: Python, JavaScript, TypeScript, Java, Go, Gosu, C, C++, C#, Rust, Kotlin, Swift, Scala, Groovy. |
| `--min <count>` | `0` | Minimum occurrence count a literal must have to be included in the report. `0` means no filtering. |
| `--mode <mode>` | `both` | Literal category to scan: `string`, `number`, or `both`. |
| `--literals <values>` | _(all)_ | Semicolon-separated target literal values to restrict the report to (e.g. `foo;bar`). Matched against the decoded, single-line literal value; multi-line literals are never matched. |
| `--target-list` | _(off)_ | Treat `path` as a single existing file listing target paths (files and/or directories), one per line, instead of a semicolon-separated path list. Blank lines and lines starting with `#` are skipped. |
| `--write-baseline <file>` | _(off)_ | Record the findings per literal per file in a JSON [baseline](#baseline). The normal report is still written. |
| `--baseline <file>` | _(off)_ | Report, and fail on, only what exceeds a baseline. Cannot be combined with `--write-baseline`. |
| `--version` | | Print the version and exit. |

Every value is checked before anything is scanned. An invalid one, such as a path that does not exist, stops the run with exit code 2.

### Exit codes

| Code | Meaning |
|------|---------|
| `0` | No findings, or none above the baseline |
| `1` | Findings, or findings above the baseline |
| `2` | Invalid parameters; nothing was scanned or written |
| `3` | The run failed, including when a file could not be read or parsed (the files are listed and no baseline is written) or a configuration file could not be loaded |
| `130` | Interrupted |

### Baseline

A baseline lets an existing codebase fail only on new literals. Record it once, then compare:

```powershell
litscan src --write-baseline litscan-baseline.json
litscan src --baseline litscan-baseline.json
```

The first command exits with `1` when there are findings, like any other run.

- Counts are compared per literal per file, so moving lines changes nothing. Renamed or moved files count as new.
- A finding shows the excess as its count, the baseline and current counts, and every current location in the files that exceeded.
- File paths are stored relative to the baseline's folder, so the file can be committed and used from any checkout. Moving the baseline breaks the match.
- Use the same filters (`--mode`, `--ext`, `--min` and so on) for both runs. With `--min`, a literal that was below the minimum when recorded is reported in full once it reaches it.
- A baseline stores literal text exactly as reports do, which may include hard-coded secrets.
- `--write-baseline` replaces a previous baseline and never overwrites any other file.
- Reports made with `--baseline` say so at the top.

### Examples

Scan all files in the current directory and produce a JSON report:

```powershell
litscan .
```

Scan only Python and JavaScript files in `src/`:

```powershell
litscan src --ext py,js
```

Generate both JSON and HTML reports in a custom directory:

```powershell
litscan . --format all --output-dir my-reports
```

Scan a Java source tree with a custom output name:

```powershell
litscan src/main/java --ext java --format all --output-dir reports
```

Scan only literals inside functions and methods:

```powershell
litscan src --functions-only
```

Only report string literals that occur at least 3 times:

```powershell
litscan src --mode string --min 3
```

Restrict the report to specific target literal values:

```powershell
litscan src --literals "TODO;FIXME"
```

Scan the targets listed in a file, one path per line:

```powershell
litscan targets.txt --target-list
```

## Configuration

| Environment variable | Description |
|----------------------|-------------|
| `LITSCAN_CONFIG_DIR` | Directory where `logging.ini`, `lit_ignore`, `.litscanignore`, and `config.ini` are seeded on first run and read from. When unset, the bundled copies inside the package are used directly. |

### Ignore patterns

The `lit_ignore` file (seeded into `LITSCAN_CONFIG_DIR` on first run) contains one regex pattern per line. Any literal whose value matches a pattern is excluded from scan results. Edit the file to suppress noise such as common stop-words or numeric constants you do not care about.

### Ignored files and directories

The `.litscanignore` file (also seeded into `LITSCAN_CONFIG_DIR` on first run) uses gitignore syntax to exclude entire files or directories from being scanned in the first place — matching directories are pruned during traversal, so their contents are never read. It ships with sensible defaults (`.git/`, `node_modules/`, `dist/`, `build/`, `__pycache__/`, `.venv/`); edit the file to add project-specific paths to skip.

### Overriding the ignore filename

`config.ini` (also seeded into `LITSCAN_CONFIG_DIR` on first run) contains an `[override]` section with an `ignore-file` key, which names the file used in place of `.litscanignore`, resolved relative to `LITSCAN_CONFIG_DIR`:

```ini
[override]
ignore-file = .litscanignore
```

Point `ignore-file` at a different filename to use an alternate ignore file (also placed inside `LITSCAN_CONFIG_DIR`). If the configured file is missing, litscan logs a warning and falls back to the bundled `.litscanignore`.

### Report metadata

Every JSON/HTML report records the run's inputs alongside the findings: the resolved `--path` entries (`paths-scanned`), the `--min` threshold (`min-count`), the `--mode` used, and any `--literals` targets applied. With `--baseline`, it also records the baseline file (`baseline`) and each finding's `baseline-count` and `current-count`.

## Development

### Prerequisites

- Poetry 2.2+

### Installation

```powershell
poetry install
```

### Architecture

```mermaid
flowchart TD
    CLI["cli.py\n(entry point)"] --> logenrich["setup_logger()\nlogenrich"]
    CLI --> validate["validation.py\n(parameter checks)"]
    validate --> baselinefile["baseline_file.py\n(baseline JSON)"]
    CLI --> discover["discover_files()"]
    discover --> pathignore[".litscanignore\n(braincraft.IgnoreFile)"]
    pathignore --> config["config.ini\n([override] ignore-file)"]
    discover --> concurrent["ThreadPoolExecutor\n(parallel scan)"]
    concurrent --> scan["scan_file()\nscanner.py"]
    scan --> parser["parser.py\n(tree-sitter)"]
    parser --> ts["Language-specific\ngrammar packages"]
    scan --> litignore["lit_ignore\n(exclude patterns)"]
    scan --> store["SessionStore\nstore.py (SQLite)"]
    store --> compare["compare()\nbaseline.py (--baseline)"]
    compare --> report["write_outputs()\nreporter.py"]
    report --> JSON["JSON report"]
    report --> HTML["HTML report"]
    report --> record["save_baseline()\n(--write-baseline)"]
```

| Module | Responsibility |
|--------|---------------|
| `cli.py` | Argument parsing, file discovery, orchestration, exit codes |
| `validation.py` | Checks every parameter before anything is scanned |
| `baseline.py` | Counts findings per literal per file and compares them with a baseline |
| `baseline_file.py` | Loads and atomically saves the baseline JSON |
| `config.py` | `Config` — reads `config.ini` overrides (e.g. `[override] ignore-file`) |
| `parser.py` | Tree-sitter language loading (LRU-cached) and source parsing |
| `scanner.py` | AST-based literal extraction; `LiteralOccurrence` / `LiteralGroup` types |
| `store.py` | `SessionStore` — thread-safe SQLite scratch store; one UUID per scan run |
| `reporter.py` | `write_outputs()` — renders JSON and/or HTML reports |
| `logenrich` | External library that provides `setup_logger()` — logging config seeded from `logging.ini` |

### Test with coverage

```powershell
poetry run pytest --cov=litscan tests --cov-report html
```

### Format and lint

```powershell
poetry run black litscan; poetry run pylint litscan
```

### Quality gates

- Coverage ≥ 90%
- Pylint score 10/10

### Example

Scan the test fixtures and produce both JSON and HTML reports:

```powershell
poetry run litscan tests\fixtures --format all
```

## Publishing to PyPI

### Prerequisites

- A [PyPI](https://pypi.org/) account with an API token.

### Configure the token

```bash
poetry config pypi-token.pypi <your-token>
```

### Build and publish

```bash
poetry publish --build
```

This builds the source distribution and wheel, then uploads them to PyPI in one step.

> **Note:** PyPI releases are immutable. Once a version is published, it cannot be overwritten.  
> To fix a mistake, yank the release via the PyPI web UI and publish a new version.

## [Changelog](https://github.com/rcw3bb/litscan/blob/main/CHANGELOG.md)

## License

[MIT](https://github.com/rcw3bb/litscan/blob/main/LICENSE)

## Author

Ron Webb &lt;ron@ronella.xyz&gt;
