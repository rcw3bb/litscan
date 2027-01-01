"""Command-line interface for litscan.

Author: Ron Webb
Since: 1.0.0
"""

from __future__ import annotations

import concurrent.futures
import os
import sys
import tempfile
import uuid
from collections.abc import Callable, Generator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import click
from braincraft.ignorefile import IgnoreFile
from rich.console import Console
from rich.markup import escape
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)

from logenrich import setup_logger

from . import __version__
from . import __app_name__ as _APP_NAME
from . import CONF_DIR
from . import EXIT_FAILED
from . import PATH_IGNORE_PATH
from . import describe_failure
from . import startup_boundary
from .baseline import Baseline, compare, count_findings
from .baseline_file import is_baseline_file, load_baseline, save_baseline
from .config import Config
from .reporter import report_paths, write_outputs
from .scanner import (
    EXTENSION_TO_LANGUAGE,
    LiteralGroup,
    decode_literal,
    scan_file,
)
from .store import SessionStore, check_database
from .validation import (
    check_baseline,
    check_db,
    check_extensions,
    check_literals,
    check_min_count,
    check_mutually_exclusive,
    check_output_dir,
    check_output_name,
    check_paths,
    check_target_list,
    check_workers,
    check_write_baseline,
)

_VALID_FORMATS = ("json", "html", "all")
_VALID_MODES = ("string", "number", "both")

# Exit codes. Invalid parameters exit with 2, which click raises itself, and a
# failed run with EXIT_FAILED.
_EXIT_OK = 0
_EXIT_FINDINGS = 1
_EXIT_INTERRUPTED = 130


def _configure_stream_encoding(stream: object) -> None:
    """Force *stream* to UTF-8 with a replacing error handler when possible.

    Prevents UnicodeEncodeError on legacy Windows code pages or restrictive
    locales. Streams without ``reconfigure`` (e.g. click's test runner) are
    left untouched instead of raising.

    Author: Ron Webb
    Since: 2.1.0
    """
    reconfigure = getattr(stream, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(encoding="utf-8", errors="replace")


_configure_stream_encoding(sys.stdout)
_configure_stream_encoding(sys.stderr)
_console = Console(stderr=True)
with startup_boundary("logging.ini"):
    _logger = setup_logger(__name__, conf_dir=CONF_DIR)
with startup_boundary("config.ini"):
    _config = Config()
    _config.get_ignore_file()


def _parse_extensions(raw: str) -> list[str]:
    """Parse a comma-separated extension string into a normalised list.

    Each entry is lowercased and prefixed with a dot when absent.
    Example: ``"py,js, TS"`` → ``['.py', '.js', '.ts']``

    Author: Ron Webb
    Since: 1.0.0
    """
    result: list[str] = []
    for part in raw.split(","):
        ext = part.strip().lower()
        if ext and not ext.startswith("."):
            ext = "." + ext
        if ext:
            result.append(ext)
    return result


def _parse_paths(raw: str) -> list[Path]:
    """Parse a semicolon-separated path string into a list of Path objects.

    Example: ``"/src/a; /src/b"`` → ``[Path('/src/a'), Path('/src/b')]``

    Author: Ron Webb
    Since: 1.0.0
    """
    result: list[Path] = []
    for part in raw.split(";"):
        stripped = part.strip()
        if stripped:
            result.append(Path(stripped))
    return result


def _read_target_list(list_file: Path) -> list[Path]:
    """Read one target path per line from *list_file*.

    Blank lines and lines starting with ``#`` are skipped, and a byte order
    mark is tolerated.

    Author: Ron Webb
    Since: 2.2.0
    """
    result: list[Path] = []
    for line in list_file.read_text(encoding="utf-8-sig").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            result.append(Path(stripped))
    return result


def _parse_literals(raw: str) -> set[str]:
    """Parse a semicolon-separated literal-value string into a set of targets.

    Example: ``"foo;bar"`` → ``{'foo', 'bar'}``

    Author: Ron Webb
    Since: 2.1.0
    """
    return {part.strip() for part in raw.split(";") if part.strip()}


def _scan_and_store(task: tuple[Path, SessionStore, str, bool, str]) -> None:
    """Scan one file and write its occurrences to the session store.

    Accepts a 5-tuple so the function can be passed directly to
    :meth:`concurrent.futures.Executor.map` without a closure.

    Author: Ron Webb
    Since: 1.0.0
    """
    file_path, store, session_id, functions_only, mode = task
    store.insert_occurrences(
        session_id, scan_file(file_path, functions_only=functions_only, mode=mode)
    )


def _load_ignore_file(ignore_path: Path, base_dir: Path) -> IgnoreFile | None:
    """Load an :class:`IgnoreFile` from *ignore_path*, logging failures.

    Returns ``None`` on a missing or non-UTF-8 file instead of raising.

    Author: Ron Webb
    Since: 2.2.0
    """
    try:
        return IgnoreFile(ignore_path, base_dir=base_dir)
    except FileNotFoundError:
        _logger.warning("Ignore file not found at %s", ignore_path)
        return None
    except UnicodeDecodeError as exc:
        _logger.warning("Ignore file at %s is not valid UTF-8: %s", ignore_path, exc)
        return None


def _build_ignore(base_dir: Path) -> IgnoreFile | None:
    """Build a path-ignore matcher anchored at *base_dir*.

    The ignore filename is resolved from ``config.ini``'s
    ``[override] ignore-file`` setting under :data:`CONF_DIR`; when that file
    is missing, the bundled default ``.litscanignore`` is tried instead.
    Returns ``None`` when neither ignore file is usable, so callers can
    proceed without path filtering instead of failing the whole scan.

    Author: Ron Webb
    Since: 2.1.0
    """
    custom_path = Path(CONF_DIR) / _config.get_ignore_file()
    ignore = _load_ignore_file(custom_path, base_dir)
    _logger.debug("Loaded ignore file from %s: %s", custom_path, ignore)
    if ignore is not None:
        return ignore
    if custom_path == Path(PATH_IGNORE_PATH):
        return None
    return _load_ignore_file(Path(PATH_IGNORE_PATH), base_dir)


def _walk_unignored(
    root: Path, ignore: IgnoreFile | None
) -> Generator[Path, None, None]:
    """Recursively yield files under *root*, pruning directories matched by *ignore*.

    Author: Ron Webb
    Since: 2.1.0
    """
    for entry in root.iterdir():
        if ignore is not None and ignore.is_ignored(entry):
            continue
        if entry.is_dir():
            yield from _walk_unignored(entry, ignore)
        elif entry.is_file():
            yield entry


def discover_files(
    path: Path, extensions: list[str], ignore: IgnoreFile | None = None
) -> list[Path]:
    """Discover the supported files under *path* that match the given extensions.

    When *extensions* is empty every supported file type is included.
    Both files and directories are accepted; for a plain file the extension
    filter still applies. When *ignore* is given, matching files are skipped
    and matching directories are pruned from the walk entirely.

    Author: Ron Webb
    Since: 1.0.0
    """
    candidates: list[Path]
    if path.is_file():
        candidates = [] if ignore is not None and ignore.is_ignored(path) else [path]
    elif path.is_dir():
        candidates = sorted(_walk_unignored(path, ignore))
    else:
        return []

    wanted = frozenset(extensions or EXTENSION_TO_LANGUAGE)
    return [f for f in candidates if f.suffix.lower() in wanted]


def _run_concurrent_scan(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    files: list[Path],
    store: SessionStore,
    session_id: str,
    workers: int,
    functions_only: bool = False,
    mode: str = "both",
) -> list[Path]:
    """Scan *files* concurrently and store results under *session_id*.

    Displays a live progress bar via the module-level rich console and returns
    the files that could not be read or parsed.

    Author: Ron Webb
    Since: 1.0.0
    """
    failed: list[Path] = []
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=_console,
        transient=True,
    ) as progress:
        task = progress.add_task("[cyan]Scanning\u2026", total=len(files))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {
                executor.submit(
                    _scan_and_store, (f, store, session_id, functions_only, mode)
                ): f
                for f in files
            }
            for future in concurrent.futures.as_completed(futures):
                try:
                    future.result()
                except Exception as exc:  # pylint: disable=broad-exception-caught
                    _logger.warning("Failed to scan %s: %s", futures[future], exc)
                    failed.append(futures[future])
                progress.advance(task)
    return sorted(failed)


def _warn_if_unsupported(target: Path, ignore: IgnoreFile | None) -> None:
    """Say so when a file named directly has a type litscan cannot scan.

    Author: Ron Webb
    Since: 3.0.0
    """
    if not target.is_file() or target.suffix.lower() in EXTENSION_TO_LANGUAGE:
        return
    if ignore is None or not ignore.is_ignored(target):
        _logger.warning("Unsupported file type, skipping %s", target)
        _console.print(
            f"Unsupported file type, skipping {target}",
            style="yellow",
            markup=False,
            soft_wrap=True,
        )


def _collect_files(paths: list[Path], extensions: list[str]) -> list[Path]:
    """Return the files to scan under every target path, each one once.

    A file reached through different spellings of a path keeps the first one.

    Author: Ron Webb
    Since: 3.0.0
    """
    seen: set[Path] = set()
    files: list[Path] = []

    with _console.status("[bold cyan]Discovering files\u2026", spinner="dots"):
        for target_path in paths:
            ignore = _build_ignore(target_path)
            _warn_if_unsupported(target_path, ignore)
            for found_file in discover_files(target_path, extensions, ignore):
                resolved = found_file.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    files.append(found_file)
    return files


def _filter_groups(
    groups: list[LiteralGroup], min_count: int, literals_targets: set[str]
) -> list[LiteralGroup]:
    """Apply the ``--min`` and ``--literals`` filters to *groups*.

    Author: Ron Webb
    Since: 3.0.0
    """
    groups = [g for g in groups if g["count"] >= min_count]
    if literals_targets:
        groups = [
            g
            for g in groups
            if "\n" not in g["literal"]
            and decode_literal(g["literal"]) in literals_targets
        ]
    return groups


def _print_summary(
    groups: list[LiteralGroup], written: list[Path], baseline: str | None
) -> None:
    """Log and print how many literals were found and where the reports went.

    *baseline* is the ``--baseline`` value when the run was compared with one.

    Author: Ron Webb
    Since: 3.0.0
    """
    total = sum(g["count"] for g in groups)
    targets = ", ".join(str(p) for p in written)
    above = "" if baseline is None else f" above baseline {baseline}"
    _logger.info(
        "Found %s literals (%s unique)%s -> %s", total, len(groups), above, targets
    )
    _console.print(
        f"[bold green]\u2713[/bold green] "
        f"[bold]{total}[/bold] literals "
        f"([bold]{len(groups)}[/bold] unique){escape(above)} "
        f"\u2192 {escape(targets)}",
        soft_wrap=True,
    )


def _report_failures(failed: list[Path]) -> None:
    """Name the files that could not be scanned.

    Author: Ron Webb
    Since: 3.0.0
    """
    _console.print(
        f"[red]{len(failed)} file(s) could not be scanned; the results are "
        "incomplete:[/red]"
    )
    for file_path in failed:
        _console.print(f"  {file_path}", markup=False, soft_wrap=True)


@dataclass(frozen=True)
class _Options:  # pylint: disable=too-many-instance-attributes
    """The command-line values of one run.

    Author: Ron Webb
    Since: 3.0.0
    """

    path: str
    ext: str | None
    output: str
    output_dir: Path
    fmt: str
    workers: int
    db_path: Path
    functions_only: bool
    min_count: int
    mode: str
    literals: str | None
    target_list: bool
    baseline: str | None
    write_baseline: str | None


@dataclass(frozen=True)
class _Inputs:
    """The validated inputs of one run.

    Author: Ron Webb
    Since: 3.0.0
    """

    extensions: list[str]
    paths: list[Path]
    literals: set[str]
    baseline: Baseline | None
    write_target: Path | None


@click.command()
@click.version_option(
    version=__version__, prog_name=_APP_NAME, message="%(prog)s v%(version)s"
)
@click.argument("path")
@click.option(
    "--ext",
    help=(
        "Comma-separated file extensions to include "
        "(e.g. py,java,js,ts). Omit to scan all supported files."
    ),
)
@click.option(
    "--output",
    default="litscan-output",
    help=(
        "Base name (without extension) for the output file(s) "
        "(default: litscan-output)."
    ),
)
@click.option(
    "--output-dir",
    "output_dir",
    default="reports",
    type=click.Path(path_type=Path),
    help=(
        "Directory where the output file will be written "
        "(default: reports). "
        "The filename from --output is placed inside this directory."
    ),
)
@click.option(
    "--format",
    "fmt",
    default="json",
    type=click.Choice(_VALID_FORMATS),
    help="Output format: json, html, or all (default: json).",
)
@click.option(
    "--workers",
    type=int,
    default=min(32, (os.cpu_count() or 1) + 4),
    help=(
        "Number of parallel worker threads used to scan files "
        "(default: min(32, cpu_count + 4))."
    ),
)
@click.option(
    "--db",
    "db_path",
    default=str(Path(tempfile.gettempdir()) / "litscan.db"),
    type=click.Path(path_type=Path),
    help=(
        "Path to the SQLite scratch database used to store occurrences "
        "during a scan run (default: <system-temp>/litscan.db). "
        "Session records are removed after the report is written."
    ),
)
@click.option(
    "--functions-only",
    "functions_only",
    is_flag=True,
    default=False,
    help=(
        "Scan only literals that appear inside function or method implementations. "
        "Supported languages: Python, JavaScript, TypeScript, Java, Go, Gosu, "
        "C, C++, C#, Rust, Kotlin, Swift, Scala, Groovy."
    ),
)
@click.option(
    "--min",
    "min_count",
    type=int,
    default=0,
    help=(
        "Minimum occurrence count a literal must have to be included in the "
        "report (default: 0, no filtering)."
    ),
)
@click.option(
    "--mode",
    default="both",
    type=click.Choice(_VALID_MODES),
    help="Literal category to scan: string, number, or both (default: both).",
)
@click.option(
    "--literals",
    help=(
        "Semicolon-separated target literal values to restrict the report to "
        "(matched against the decoded, single-line literal value; e.g. "
        "'foo;bar'). Omit to include all literals."
    ),
)
@click.option(
    "--target-list",
    "target_list",
    is_flag=True,
    default=False,
    help=(
        "Treat PATH as a single existing file listing target paths (files "
        "and/or directories), one per line, instead of a semicolon-separated "
        "path list. Blank lines and lines starting with '#' are skipped."
    ),
)
@click.option(
    "--baseline",
    metavar="FILE",
    help=(
        "Baseline file created by --write-baseline. Only findings above it are "
        "reported and fail the run."
    ),
)
@click.option(
    "--write-baseline",
    "write_baseline",
    metavar="FILE",
    help=(
        "Record the findings per literal per file in this JSON baseline file. "
        "Cannot be combined with --baseline."
    ),
)
def main(**params: Any) -> None:
    """Scan source files for string and numeric literals.

    Author: Ron Webb
    Since: 1.0.0
    """
    _header = f"{_APP_NAME} v{__version__}"
    _logger.info(_header)
    _console.print(f"[bold]{_header}[/bold]")
    options = _Options(**params)

    def _command() -> int:
        """Validate the options and run the scan.

        Author: Ron Webb
        Since: 3.0.0
        """
        inputs = _validate(options, load_baseline, is_baseline_file, check_database)
        return _run(options, inputs, SessionStore, save_baseline, write_outputs)

    raise SystemExit(_guard(_command))


def _guard(command: Callable[[], int]) -> int:
    """Run *command*, turning interrupts and unexpected errors into exit codes.

    Without this both would exit with 1, which means "findings".

    Author: Ron Webb
    Since: 3.0.0
    """
    try:
        return command()
    except click.ClickException:
        raise
    except KeyboardInterrupt:
        _console.print("[yellow]Scan interrupted by user.[/yellow]")
        return _EXIT_INTERRUPTED
    except Exception as exc:  # pylint: disable=broad-exception-caught
        _logger.error("Run failed: %s", type(exc).__name__)
        _logger.debug("Run failed", exc_info=True)
        _console.print(
            f"Run failed: {describe_failure(exc)}", style="red", markup=False
        )
        return EXIT_FAILED


def _validate(
    options: _Options,
    load: Callable[[Path], Baseline],
    is_baseline: Callable[[Path], bool],
    check_database_file: Callable[[Path], None],
) -> _Inputs:
    """Check the options before anything is scanned or written.

    Author: Ron Webb
    Since: 3.0.0
    """
    check_mutually_exclusive(options.baseline, options.write_baseline)
    check_workers(options.workers)
    check_min_count(options.min_count)
    extensions = _parse_extensions(options.ext or "")
    check_extensions(options.ext, extensions)
    literals = _parse_literals(options.literals or "")
    check_literals(options.literals, literals)
    check_output_name(options.output)
    paths = _parse_paths(options.path)
    if options.target_list:
        paths = check_target_list(paths, _read_target_list)
    else:
        check_paths(paths)
    check_output_dir(options.output_dir)
    check_db(options.db_path, check_database_file)
    reserved = [
        *report_paths(options.output_dir, Path(options.output).stem, options.fmt),
        options.db_path,
    ]
    baseline = None
    if options.baseline is not None:
        baseline = check_baseline(options.baseline, reserved, load)
    write_target = None
    if options.write_baseline is not None:
        write_target = check_write_baseline(
            options.write_baseline, reserved, is_baseline
        )
    return _Inputs(extensions, paths, literals, baseline, write_target)


def _scan(
    files: list[Path],
    options: _Options,
    open_store: Callable[[Path], SessionStore],
) -> tuple[list[LiteralGroup], list[Path]]:
    """Scan *files* and return the grouped literals and the files that failed.

    Author: Ron Webb
    Since: 3.0.0
    """
    session_id = str(uuid.uuid4())
    store = open_store(options.db_path)
    try:
        failed = _run_concurrent_scan(
            files,
            store,
            session_id,
            options.workers,
            options.functions_only,
            options.mode,
        )
        return store.read_groups(session_id), failed
    finally:
        store.delete_session(session_id)
        store.close()


def _record_baseline(
    save: Callable[[Path, dict[str, dict[str, int]]], None],
    target: Path,
    groups: list[LiteralGroup],
) -> None:
    """Record *groups* as the baseline in *target*.

    Author: Ron Webb
    Since: 3.0.0
    """
    save(target, count_findings(groups, target.parent.resolve()))
    _console.print(f"Baseline written: {target}", markup=False, soft_wrap=True)


def _run(
    options: _Options,
    inputs: _Inputs,
    open_store: Callable[[Path], SessionStore],
    save: Callable[[Path, dict[str, dict[str, int]]], None],
    write: Callable[..., list[Path]],
) -> int:
    """Scan the requested paths, write the reports and return the exit code.

    Author: Ron Webb
    Since: 3.0.0
    """
    files = _collect_files(inputs.paths, inputs.extensions)

    if not files:
        _logger.info("No files found in %s", options.path)
        _console.print("[yellow]No files found.[/yellow]")
        if options.baseline is not None:
            _console.print(
                f"Compared with baseline {options.baseline}: nothing to report.",
                markup=False,
                soft_wrap=True,
            )
        if inputs.write_target is not None:
            _record_baseline(save, inputs.write_target, [])
        return _EXIT_OK

    _console.print(f"[bold]Scanning[/bold] {len(files)} file(s)\u2026")
    groups, failed = _scan(files, options, open_store)
    groups = _filter_groups(groups, options.min_count, inputs.literals)
    if inputs.baseline is not None:
        groups = compare(groups, inputs.baseline)

    written = write(
        groups,
        options.output_dir,
        Path(options.output).stem,
        options.fmt,
        paths_scanned=[str(p) for p in inputs.paths],
        min_count=options.min_count,
        mode=options.mode,
        literals=sorted(inputs.literals),
        baseline_file=options.baseline,
    )
    _print_summary(groups, written, options.baseline)

    if failed:
        _report_failures(failed)
        if inputs.write_target is not None:
            _console.print("Baseline not written.", markup=False)
        return EXIT_FAILED
    if inputs.write_target is not None:
        _record_baseline(save, inputs.write_target, groups)
    return _EXIT_FINDINGS if groups else _EXIT_OK


if __name__ == "__main__":
    main()  # pylint: disable=no-value-for-parameter
