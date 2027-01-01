# Implementation Plan: Literal Findings Baseline

**Branch**: `001-literal-baseline` | **Date**: 2027-01-01 | **Spec**: [spec.md](./spec.md)

## Summary

Add `--write-baseline` and `--baseline`, make the exit code report findings, validate every
parameter before scanning, mark baseline reports, and read only supported files. Release as
3.0.0. Comparison is a pure step between the existing filtering and report writing. Decisions
are in [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.14+

**Primary Dependencies**: click 8.5, rich, tree-sitter, braincraft, logenrich (no new ones)

**Storage**: existing SQLite scratch database; new JSON baseline file

**Testing**: pytest with pytest-cov; black and pylint

**Target Platform**: Windows, Linux, macOS

**Project Type**: CLI tool, single package

**Performance Goals**: no slower than today; each file path is resolved at most once for
comparison

**Constraints**: existing report fields unchanged; a baseline is portable across checkouts and
platforms

**Scale/Scope**: codebases with thousands of files; one baseline per run

## Constitution Check

*GATE: Passed before Phase 0 and re-checked after Phase 1.*

| Principle | Status | How the design meets it |
|-----------|--------|-------------------------|
| I. DRY | Pass | One extension table, one report-path function, location format and DB schema owned by `store.py`. |
| II. SOLID | Pass | Comparison, baseline file I/O and validation are separate modules; `main` is split into private steps. |
| III. Composition | Pass | No inheritance added; new types are a dataclass and `TypedDict` definitions. |
| IV. Dependency Injection | Pass | `main` creates the session store and passes it, the report writer and the baseline writer, to the run steps; it passes the baseline loader, baseline recogniser and database check to validation; comparison receives a loaded `Baseline`. |
| V. Defensive Programming | Pass | Validation before work, a file that cannot be scanned fails the run, atomic baseline write, no overwrite of foreign files, no traceback on screen. |
| VI. Logs | Pass | Literal values and baseline contents are never logged; failed run logs the exception type, traceback at debug only. No trace level is needed. |

**Gates**: tests at 90% or more coverage, pylint 10/10, Black, `CHANGELOG.md` entry. The version
change is approved by the request to increment the major version.

## Project Structure

### Documentation (this feature)

```text
specs/001-literal-baseline/
├── intent.md
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/           # cli.md, files.md
├── checklists/          # requirements.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
litscan/
├── __init__.py          # version 3.0.0
├── baseline.py          # NEW: Baseline value, keys, counting, comparison (no writes)
├── baseline_file.py     # NEW: load, recognise and atomically save baseline JSON
├── validation.py        # NEW: one check per parameter
├── cli.py               # new options, validation call, exit codes, failed files, file selection
├── reporter.py          # report_paths(); baseline notice, columns and JSON keys
├── scanner.py           # ScanError; optional baseline keys on LiteralGroup and ScanReport
└── store.py             # check_database(); location splitting helper

tests/
├── test_baseline.py         # NEW
├── test_baseline_file.py    # NEW
├── test_validation.py       # NEW
├── test_cli.py              # new scenarios; exit code expectations updated
├── test_reporter.py
└── test_store.py

pyproject.toml, README.md, CHANGELOG.md, AGENTS.md
```

**Structure Decision**: the existing single package, with tests mirroring modules.

## Implementation Notes

- **Order in a run**: validate (loading any `--baseline`), discover, scan, filter, compare,
  write reports, write the baseline (skipped if any file failed), summarise, exit.
- **No supported files**: keep the early return, but still honour `--write-baseline`.
- **Compatibility**: `discover_files`, `write_outputs` and the private reporter functions gain
  only optional arguments, so existing calls keep working.
- **Existing tests that must change**: runs with findings now exit 1, interrupt exits 130, and
  the test that scans the non-existent `some_dir` needs a real empty folder.

## Complexity Tracking

No constitution violations.
