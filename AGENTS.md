# AGENTS.md

## Purpose

litscan is a Python CLI tool (Python ^3.14, Poetry 2.2, PEP 621) that scans a codebase for string
and numeric literals, helping developers spot hard-coded values in source files. Entry point:
`litscan.cli:main` (run as `poetry run litscan`). Language support (via tree-sitter): Python,
JavaScript, TypeScript, Java, Go, Gosu, C, C++, C#, Rust, Kotlin, Swift, Scala, Groovy. Dev deps are black, pylint, pytest, and pytest-cov.
Test: `poetry run pytest --cov=litscan tests --cov-report html`. Format and lint:
`poetry run black litscan; poetry run pylint litscan`. Quality gates: ≥90% coverage,
pylint 10/10. Author: Ron Webb (ron@ronella.xyz), version 3.0.0.

## Tree

- litscan/ — main package (CLI, scanner, utilities)
- litscan/__init__.py — package init; sets `__version__`
- litscan/cli.py — CLI entry point (`main` function)
- litscan/parser.py — tree-sitter language loading (LRU-cached) and source parsing
- litscan/logging.ini — logging config bundled inside the package; seeded into `LITSCAN_CONFIG_DIR` on first run
- litscan/lit_ignore — regex ignore-list (literal values); seeded into `LITSCAN_CONFIG_DIR` on first run
- litscan/.litscanignore — gitignore-style ignore-list (files/dirs); seeded into `LITSCAN_CONFIG_DIR` on first run; read via `braincraft.ignorefile.IgnoreFile`
- litscan/config.py — `Config` class; reads `config.ini` overrides (e.g. `[override] ignore-file`)
- litscan/config.ini — bundled default config (`[override] ignore-file = .litscanignore`); seeded into `LITSCAN_CONFIG_DIR` on first run
- litscan/scanner.py — tree-sitter-based literal scanning logic
- litscan/store.py — SQLite session store (`SessionStore`); occurrences persisted per UUID, deleted after report
- litscan/reporter.py — report generation (JSON + HTML output); exposes `write_outputs`
- litscan/baseline.py — `Baseline` value; per-literal, per-file counting and comparison
- litscan/baseline_file.py — loads, recognises and atomically saves baseline JSON
- litscan/validation.py — command-line parameter checks
- tests/ — pytest suite mirroring litscan/ structure
- tests/fixtures/ — sample source files used in tests (c, cpp, cs, go, groovy, java, js, kt, py, rs, scala, swift)
- tests/fixtures/cli_project/ — small multi-file/dir tree used by real `litscan` subprocess integration tests in test_cli.py
- tests/test_store.py — tests for store module
- tests/test_reporter.py — tests for reporter module
- tests/test_config.py — tests for config module
- tests/test_baseline.py, tests/test_baseline_file.py, tests/test_validation.py — tests for the matching modules
- pyproject.toml — PEP 621 project metadata and Poetry build config
- .pylintrc — pylint config (must match canonical gist)
- reports/ — scanner output artifacts (HTML, JSON)
- CHANGELOG.md — version history
- specs/ — Spec Kit feature specs (001-literal-baseline: intent, spec, plan, research, data model, contracts, quickstart, tasks, checklist)

## Rules

- Before adding a module, place it inside litscan/; mirror its path under tests/ as test_*.py.
- Before changing logging setup, verify logging.ini matches its canonical gist; `setup_logger` is provided by the `logenrich` external library — do not re-implement it in the package.
- Never modify pyproject.toml version, .pylintrc, or poetry.lock without explicit approval.
- When the version is updated, keep it in sync across all three locations: `pyproject.toml` (`version` field), `README.md` (version badge or reference), and `litscan/__init__.py` (`__version__`).
- Use relative imports within litscan/; add type hints to all function arguments and return values.
- Use `collections.abc` instead of deprecated `typing` generics (e.g. `Callable`, `Sequence`).
- Naming: snake_case for variables/methods, PascalCase for classes, UPPER_CASE for constants; prefix private members with `_`.
- Every module, class, and method must have a docstring with `Author: Ron Webb` and `Since: 1.0.0`; for versions > 1.0.0 add Author/Since only to newly introduced classes or methods.
- Apply SOLID, DRY, and composition over inheritance; use dependency injection where applicable; decompose large methods into smaller private methods.
- When .env is used, load it with python-dotenv.
- When you create or discover new files, update the Tree above.
- 2026-09-12: braincraft 1.3.1's `IgnoreFile` now anchors correctly even when `base_dir` is a file (no longer needs a manual parent-dir workaround in `cli.py`).
- 2026-12-31: Run `poetry env use` with Python 3.14 first (Poetry may pick 3.15); don't run `poetry sync` locally without asking, as it removes unrelated venv packages.
- 2027-01-02: Exit 1 means findings only; failures exit 3 and interrupts 130, so don't let errors fall through to Python's default 1.
- 2027-01-02: Print paths with `markup=False` or `rich.markup.escape` (a name like `[id].js` is read as markup) and `soft_wrap=True`.
- 2027-01-02: Never echo a line from a user's file in an error (it may hold secrets); name the file and entry number.
- 2027-01-02: Wrap any import-time loading in `startup_boundary`, or its failure exits 1 like a finding.
- 2027-01-02: Walk syntax trees with an explicit stack; generated code nests past Python's recursion limit.

## Note-taking

- After each task, log any correction, preference, or pattern learned.
- Write to the matching docs file's "Session learnings" section; if none fits, add to Rules above. One dated line, plain language. e.g. "Pylint plugin X needed for dataclasses (learned 5/31)"
- 3+ related notes → create a new docs/ file. Move notes there. Update the Tree. Keep this file under 100 lines.