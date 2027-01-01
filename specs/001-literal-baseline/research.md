# Research: Literal Findings Baseline

There were no `NEEDS CLARIFICATION` items in the technical context. These are the decisions that
shape the design. Behaviour marked *verified* was checked on click 8.5.1 and Python 3.14.

## R1. Exit codes and the failure boundary

- **Decision**: 0 = no findings, 1 = findings, 2 = invalid parameters, 3 = failed run,
  130 = interrupted. The command body catches `KeyboardInterrupt` (130) and any unexpected
  `Exception` (3). It prints a short message, logs the exception type at error level and the
  traceback at debug level only. `click` errors pass through unchanged.
- **Rationale**: *Verified*: click turns `KeyboardInterrupt` into `Abort`, which exits 1, and an
  uncaught Python exception also exits 1. Both would look like "findings".
- **Alternatives**: `click` standalone mode off (changes every click error path); keeping
  interrupt at 1 (violates FR-011).

## R2. Where validation happens

- **Decision**: A new `validation.py` with one check per parameter, raising
  `click.BadParameter` or `click.UsageError`. It is called from the command body, before the
  session store is created. The mutual-exclusion check runs first. `--ext` and `--literals`
  default to `None`, so an explicit empty value can be told apart from an omitted one.
  `load_baseline`, `is_baseline_file` and `check_database` are passed in as parameters by
  `main` (Principle IV).
- **Rationale**: Several checks involve more than one parameter. Running them in the body keeps
  them in one place and inside the R1 boundary. `--format` and `--mode` keep `click.Choice`.
- **Alternatives**: Per-option click callbacks (order follows the command line, and
  cross-parameter checks would live elsewhere).

## R3. Platform rules for file names

- **Decision**: `--output` rejects blank, `.`, `..` and any platform path separator. Where
  `os.path.isreserved` exists (Windows), reserved names are rejected too, and so is `:`. The same
  name rule applies to the parts of `--output-dir`, `--db` and `--write-baseline` that would have
  to be created.
- **Rationale**: *Verified*: `ntpath.isreserved("a:b")` is `False`, so `:` needs its own check.
  Applying platform rules keeps names that are legal on Linux working there (FR-017).
- **Alternatives**: Windows rules on every platform (rejects valid Linux names).

## R4. Scratch database check

- **Decision**: `store.check_database(path)` opens an existing file, confirms it is SQLite and
  that any `occurrences` table has the expected columns, then closes it. A missing file is fine.
- **Rationale**: The schema is defined in `store.py`, so the check belongs there (Principle I).
- **Alternatives**: Checking the file header only (misses an incompatible table).

## R5. Folders that cannot be created

- **Decision**: For `--output-dir` and the parent of `--write-baseline`, reject when the folder,
  or its nearest existing ancestor, is not a directory. Permission errors appear at write time
  and are a failed run (exit 3).
- **Rationale**: Creating the folder to test it would write before validation finishes (FR-014),
  and permission probing is unreliable on Windows.

## R6. Identifying files in a baseline

- **Decision**: Resolve both the file and the folder holding the baseline, take the relative
  path, and store it with `/` separators. If there is no relative path, store the absolute one.
- **Rationale**: *Verified*: `os.path.relpath` raises `ValueError` across Windows drives.
  Resolving also gives the on-disk letter case, so `SRC` and `src` match.
- **Alternatives**: Relative to the current directory (breaks when run from elsewhere).

## R7. Identifying literals

- **Decision**: The literal's reported source text with `CRLF` replaced by `LF`. Counts are
  summed per (literal, file) before comparing.
- **Rationale**: Multi-line literals must match across checkouts with different line endings.
  Summing first stops two groups that differ only in line endings from each using up the same
  allowance.

## R8. Reading per-file counts

- **Decision**: Derive them from the existing `path:line:column` locations. The splitting helper
  lives in `store.py`, next to the query that builds that format.
- **Rationale**: Comparison then happens after the existing `--min` and `--literals` filters with
  no change to how findings are read (FR-006).
- **Alternatives**: A second SQL query per file (the filters would have to be repeated).

## R9. Writing the baseline safely

- **Decision**: Write reports first. Then create any missing parent folders, write the baseline
  to a temporary file in the same folder and `os.replace` it into place, removing the temporary
  file on failure.
- **Rationale**: An interrupted or failed run leaves the old baseline intact.

## R10. Supported file types

- **Decision**: `discover_files` filters by the requested extensions, or by the keys of
  `scanner.EXTENSION_TO_LANGUAGE` when none are given. Directly named unsupported files produce
  a warning in the log and on the terminal.
- **Rationale**: One table drives discovery, `--ext` validation and language selection
  (Principle I). The signature of `discover_files` does not change.

## R11. Protecting baseline files

- **Decision**: Reject `--baseline` and `--write-baseline` when they resolve to a report output
  or to the scratch database (FR-016).
- **Rationale**: A `--baseline` file that is also a report output would be overwritten by the
  report (Principle V).

## R12. Version change

- **Decision**: 3.0.0 in `pyproject.toml`, `litscan/__init__.py` and `README.md`, plus a
  `CHANGELOG.md` entry. `poetry.lock` is not touched.
- **Rationale**: The request to increment the major version is the approval the constitution
  requires. No dependency changes.

## R13. Files that cannot be scanned

- **Decision**: `scan_literals` raises `ScanError` when `parse` returns `None`.
  `_run_concurrent_scan` returns the files that failed to be read or parsed. The command writes
  reports, names those files on the terminal, writes no baseline and exits 3.
- **Rationale**: Today the failure goes only to `litscan.log`, so a grammar that fails to load
  would drop a whole language and still exit 0 (Principle V). A syntax error still produces a
  tree, so it is not a failure.
- **Alternatives**: A terminal warning with an unchanged exit code (a check could still pass).

## R14. Configuration that cannot be loaded

- **Decision**: `startup_boundary` in `litscan/__init__.py` wraps every import-time load
  (`logging.ini`, the `LITSCAN_CONFIG_DIR` folder, `lit_ignore`, `config.ini`). A failure prints
  one line naming the source and exits 3.
- **Rationale**: These loads run before the command body, so R1's boundary never saw them and
  they exited 1 with a traceback. One of them happens inside a dependency while the package is
  imported, so the boundary has to start there.
- **Alternatives**: Loading lazily inside the command (cannot cover the dependency's load).
