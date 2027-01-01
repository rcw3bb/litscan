---

description: "Task list for the literal findings baseline feature"
---

# Tasks: Literal Findings Baseline

**Input**: Design documents from `specs/001-literal-baseline/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md),
[data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Included. The plan lists the test files, and the quality gates require at least 90%
coverage. Write each story's tests first and see them fail.

**Organization**: Tasks are grouped by user story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: The user story in spec.md that the task serves

## Conventions for every task

- New classes and functions get a docstring with `Author: Ron Webb` and `Since: 3.0.0`.
- Use relative imports in `litscan/`, type hints throughout, and `collections.abc`.
- Never log literal values or baseline contents.
- Do not change `.pylintrc` or `poetry.lock`, add dependencies, or run `poetry sync`.

---

## Phase 1: Setup

**Purpose**: Know the starting state.

- [X] T001 Run `poetry run pytest --cov=litscan tests --cov-report html` and `poetry run pylint litscan` to confirm a passing baseline before any change

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Make room in the code for the stories.

- [X] T002 Refactor `main` in litscan/cli.py into private steps (collect files, scan into groups, apply `--min`/`--literals` filters, print summary) with no behaviour change; the existing tests in tests/test_cli.py must pass unmodified
- [X] T003 [P] Create litscan/validation.py with a module docstring and one private helper that raises `click.BadParameter` for a named parameter and reason (format in contracts/cli.md, research R2)

**Checkpoint**: Behaviour is unchanged and user story work can begin.

---

## Phase 3: User Story 1 - Fail a run that has findings (Priority: P1) 🎯 MVP

**Goal**: The exit code says whether findings were reported.

**Independent Test**: Scan a folder with literals (exit 1) and one without (exit 0).

### Tests for User Story 1

- [X] T004 [US1] In tests/test_cli.py add cases: exit 1 with findings; exit 0 when the only literals are ignored ones (`x = 0`) or `--min` removes all; exit 3 with no traceback in the output when `_run_concurrent_scan` raises `RuntimeError`; exit 3 with the file named and reports still written for an unreadable file and for a grammar that fails to load; exit 130 on `KeyboardInterrupt` during file discovery
- [X] T005 [US1] In tests/test_cli.py update existing expectations: runs that report findings (including the `subprocess` tests) now exit 1, and rename the interrupt test to expect 130

### Implementation for User Story 1

- [X] T006 [US1] In litscan/cli.py add exit code constants 0, 1, 3 and 130 (research R1, contracts/cli.md), exit 1 when the final findings are not empty, and wrap the whole command body so `KeyboardInterrupt` exits 130 and any unexpected exception exits 3 with a short message, logging the exception type at error level and the traceback at debug level; let `click` exceptions pass through and keep the session cleanup. In litscan/scanner.py raise a new `ScanError` from `scan_literals` when `parse` returns `None`; make `_run_concurrent_scan` return the failed files, and after writing reports print them and exit 3 (research R13)

**Checkpoint**: A scan can fail an automated check.

---

## Phase 4: User Story 2 - Accept existing findings with a baseline (Priority: P1)

**Goal**: `--write-baseline` records findings; `--baseline` reports only what exceeds them.

**Independent Test**: Write a baseline, rescan unchanged (no findings, exit 0), add one
occurrence and rescan (one finding, exit 1).

### Tests for User Story 2

- [X] T007 [P] [US2] Create tests/test_baseline.py: literal keys normalise `CRLF`; file keys are relative with `/`, absolute when `relpath` raises; comparison covers unchanged code, moved lines, a raised count (excess, baseline and current totals), a new file, a literal moved between files, two groups differing only in line endings, and ordering
- [X] T008 [P] [US2] Create tests/test_baseline_file.py: save then load round trip with sorted keys; rejection of malformed JSON, a litscan report, a wrong `format-version`, and counts that are zero, boolean or not integers; recognising an existing baseline; saving into a folder that does not exist yet; a failed save leaves the old file and no temporary file
- [X] T009 [P] [US2] In tests/test_store.py add cases for splitting the file path out of a `path:line:column` location, including a Windows drive letter
- [X] T010 [P] [US2] In tests/test_cli.py add end-to-end cases from the US2 scenarios: write then compare; one added occurrence; empty baseline for no findings and for no supported files; interrupted run leaves the old baseline; a file that fails to scan leaves the old baseline; re-recording replaces every earlier entry; both options together; invalid `--baseline`; refusal to overwrite a non-baseline file; collision with a report output or `--db`; zero findings from a copy of the tree in another folder

### Implementation for User Story 2

- [X] T011 [P] [US2] In litscan/store.py add a helper that returns the file path of a location string, next to the query that builds that format (research R8)
- [X] T012 [P] [US2] In litscan/scanner.py redefine `LiteralGroup` with the functional `TypedDict` syntax, keeping data-model.md `Finding.count`, `Finding.literal` and `Finding.files` and adding the optional keys `Finding.baseline-count` and `Finding.current-count` (data-model.md)
- [X] T013 [US2] Create litscan/baseline.py: a frozen `Baseline` dataclass (data-model.md `Baseline.path` and `Baseline.counts`), literal and file keys (research R6, R7), counting per literal and file, and the comparison in data-model.md that sets `Finding.count`, `Finding.files`, `Finding.baseline-count` and `Finding.current-count`; resolve each file only once
- [X] T014 [US2] Create litscan/baseline_file.py: load into `Baseline`, recognise an existing baseline, and save atomically, creating missing parent folders, through a temporary file and `os.replace`, following contracts/files.md and research R9
- [X] T015 [P] [US2] In litscan/reporter.py add `report_paths(output_dir, stem, fmt)` and use it in `write_outputs`, so validation and writing share one definition
- [X] T016 [US2] In litscan/validation.py add the baseline checks, taking `load_baseline` and `is_baseline_file` as parameters, mutual exclusion first: reject both options together, blank values, an unloadable `--baseline` (message without file contents; return the loaded `Baseline`), a `--write-baseline` that is a folder, whose nearest existing parent is not a folder, or is an existing non-baseline file, and either option resolving to a report output or `--db` (research R5, R11)
- [X] T017 [US2] In litscan/cli.py add `--baseline` and `--write-baseline`, run the checks before the session store is created with `main` supplying `load_baseline` and `is_baseline_file`, compare after the existing filters, write the baseline after the reports with the save function passed into that step, write no baseline if any file failed to scan, and write an empty baseline when no supported files are found

**Checkpoint**: An existing codebase can adopt the check.

---

## Phase 5: User Story 3 - See that a baseline was used (Priority: P2)

**Goal**: Reports and the terminal summary make a baseline comparison obvious.

**Independent Test**: Compare reports of the same code made with and without `--baseline`.

### Tests for User Story 3

- [X] T018 [P] [US3] In tests/test_reporter.py add cases: JSON `baseline.file` and per-finding counts; no new keys without a baseline; HTML notice, "Baseline" and "Current" columns, notice with zero findings, and an escaped baseline file name
- [X] T019 [P] [US3] In tests/test_cli.py add cases: both report formats and the terminal summary state the baseline used, and runs without `--baseline` do not

### Implementation for User Story 3

- [X] T020 [US3] In litscan/scanner.py add the optional `baseline` key to `ScanReport` (contracts/files.md)
- [X] T021 [US3] In litscan/reporter.py add an optional `baseline_file` argument to `write_outputs` and the private writers, producing the JSON key and the HTML notice, summary wording, two columns and matching filter-row cells from contracts/files.md, with sorting and filtering unchanged
- [X] T022 [US3] In litscan/cli.py pass the `--baseline` value as given to `write_outputs` and add "above baseline <file>" to the terminal summary (contracts/cli.md)

**Checkpoint**: A filtered report cannot be mistaken for a full one.

---

## Phase 6: User Story 4 - Be told about invalid input before scanning (Priority: P2)

**Goal**: Every invalid value in FR-016 is rejected with exit 2 before any work.

**Independent Test**: Run each invalid value and check the message, exit code and that nothing
was written.

The `--baseline` scenario of this story is already delivered by T016.

### Tests for User Story 4

- [X] T023 [P] [US4] Create tests/test_validation.py with parametrised accept and reject cases for path, `--target-list`, `--ext`, `--output`, `--output-dir`, `--workers`, `--db`, `--min` and `--literals` as listed in FR-016 of spec.md
- [X] T024 [P] [US4] In tests/test_store.py add `check_database` cases: missing file, empty file, valid database, non-database file, incompatible `occurrences` table
- [X] T025 [P] [US4] In tests/test_cli.py add cases: exit 2, parameter named, no traceback, nothing written; `--output report.json` still accepted; change the test that scans the non-existent `some_dir` to use an empty temporary folder

### Implementation for User Story 4

- [X] T026 [P] [US4] In litscan/store.py add `check_database(path)` that closes its connection and never creates a file (research R4)
- [X] T027 [US4] In litscan/validation.py add the FR-016 checks for the existing parameters, using `scanner.EXTENSION_TO_LANGUAGE` for `--ext` and taking `check_database` as a parameter (research R3, R5, R10)
- [X] T028 [US4] In litscan/cli.py default `--ext` and `--literals` to `None`, move the `--target-list` check into validation, handle an unreadable target list, and run all checks before discovery and the session store with `main` supplying `check_database`, keeping mutual exclusion first

**Checkpoint**: Bad input can no longer pass as a clean run. With US1 and US2, this is the first usable increment; release 3.0.0 only after all stories and Polish.

---

## Phase 7: User Story 5 - Read only supported files (Priority: P3)

**Goal**: Unsupported files are never selected, counted or read.

**Independent Test**: Scan a mixed folder and check the file count.

### Tests for User Story 5

- [X] T029 [US5] In tests/test_cli.py add cases: `discover_files` with no extensions returns only supported files; `scan_file` is not called for others; a directly named unsupported file warns and exits 0; a folder with none reports "No files found" and exits 0; a file reached by a relative and an absolute path is scanned once

### Implementation for User Story 5

- [X] T030 [US5] In litscan/cli.py filter `discover_files` by the keys of `scanner.EXTENSION_TO_LANGUAGE` when no `--ext` is given, warn in the log and terminal for a directly named unsupported file, deduplicate collected files by resolved path keeping the first spelling, and update the `--ext` help text and docstring (research R10)

**Checkpoint**: All user stories work.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [X] T031 Set version 3.0.0 in pyproject.toml, litscan/__init__.py and the README.md badge (approved by the request; research R12)
- [X] T032 Update README.md: new options, exit codes, validation rules, file selection wording, and the architecture diagram and module table
- [X] T033 [P] Add a 3.0.0 entry to CHANGELOG.md listing the breaking changes: findings exit 1, interrupt exits 130, stricter validation, unsupported `--ext` values rejected, a file that cannot be read or parsed fails the run, and no per-file unsupported warnings during folder scans
- [X] T034 [P] Update AGENTS.md: Tree entries for the new modules and tests, and the version in Purpose, keeping the file under 100 lines
- [X] T035 Run `poetry run black litscan; poetry run pylint litscan` (10/10) and `poetry run pytest --cov=litscan tests --cov-report html` (at least 90%)
- [X] T036 Run every scenario in specs/001-literal-baseline/quickstart.md, including portability and cleanup

---

## Dependencies & Execution Order

### Phases

- Setup (T001) → Foundational (T002, T003) → user stories → Polish.

### User stories

```text
Foundational ─┬─> US1 ──> US2 ──┬─> US3
              │                 └─> US4
              └─> US5
```

- **US1**: no story dependency.
- **US2**: needs US1 for the findings exit code.
- **US3**: needs US2 (there is no baseline to show without it).
- **US4**: needs US2, which places the checks before the session store.
- **US5**: independent.

Several stories edit litscan/cli.py and tests/test_cli.py, so do those tasks one story at a time.

### Within a story

Tests, then data and helpers, then the module that uses them, then litscan/cli.py.

---

## Parallel Examples

| Story | Can run together |
|-------|------------------|
| Foundational | T003 with T002 |
| US2 | T007, T008, T009, T010; then T011, T012, T015 |
| US3 | T018, T019 |
| US4 | T023, T024, T025; then T026 |
| Polish | T033, T034 |

US1 and US5 have no parallel tasks: do each one's tasks in order.

---

## Implementation Strategy

### First usable increment

US1, US2 and US4. US1 alone is the smallest testable step, but it makes every codebase with
literals fail, with no way to accept existing findings. Without US4, a mistyped path exits 0, and
with `--write-baseline` replaces a good baseline with an empty one.

1. Setup and Foundational.
2. US1, then validate exit codes.
3. US2, then validate quickstart scenarios 2, 5 and 8, and the findings and exit codes in
   scenarios 1, 3 and 4.
4. US4, then validate quickstart scenarios 6 and 7.

### Then

5. US3 and US5, checking each at its checkpoint; then validate quickstart scenarios 1 and 3 in
   full.
6. Polish, and release 3.0.0.

## Notes

- Commit after each task or logical group.

---

## Phase 9: Convergence

- [X] T037 CRITICAL In litscan/validation.py `check_target_list`, never echo a line of the list file: name the list file and the entry number of a missing target instead, with a test in tests/test_cli.py using a file that holds a secret-like line, per FR-015 and Constitution V (contradicts)
- [X] T038 CRITICAL Make a broken `lit_ignore`, `config.ini` or `logging.ini` under `LITSCAN_CONFIG_DIR` a failed run: load them inside the failure boundary (litscan/cli.py, litscan/scanner.py, litscan/config.py), exit 3, name the file, print no traceback or file content, and cover it with `subprocess` tests in tests/test_cli.py per FR-011 and Constitution V (contradicts)
- [X] T039 CRITICAL In litscan/cli.py pass `write_outputs` from `main` into `_run` as a parameter, as the baseline writer is, per Constitution IV (contradicts)
- [X] T040 In litscan/cli.py `_read_target_list` read the list as `utf-8-sig`, with a test in tests/test_cli.py for a list saved with a byte order mark, per FR-017 (partial)
- [X] T041 In litscan/validation.py reject illegal file or folder names for `--write-baseline`, `--output-dir` and `--db` before scanning, reusing the rule behind `check_output_name`, with tests in tests/test_validation.py per FR-014 and US4 (partial)
- [X] T042 In litscan/cli.py say that the baseline was applied when a `--baseline` run finds no supported files, with a test in tests/test_cli.py per US3/AC4 and FR-012 (partial)
- [X] T043 Add a docstring with `Author: Ron Webb` and `Since: 3.0.0` to the nested `_command` function in litscan/cli.py per the tasks.md conventions (partial)

---

## Phase 10: Convergence

- [X] T044 In litscan/scanner.py make `_walk_literals` walk the syntax tree without recursion (an explicit stack that keeps document order and the `--functions-only` and docstring rules), so a valid, deeply nested file is scanned instead of failing the run, with tests in tests/test_scanner.py using a long string concatenation in more than one language per US1/AC1, US2/AC1 and FR-001 (partial)
