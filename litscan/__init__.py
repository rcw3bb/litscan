"""litscan package.

Author: Ron Webb
Since: 1.0.0
"""

import sys
from collections.abc import Generator
from contextlib import contextmanager

from env_dir_bootstrap import EnvDirBootstrap

__version__ = "3.0.0"
__app_name__ = "litscan"

# Exit code of a failed run; 1 means findings, so failures must never use it.
EXIT_FAILED = 3


def describe_failure(error: Exception) -> str:
    """Summarise *error* without internal details or file contents.

    Author: Ron Webb
    Since: 3.0.0
    """
    name = type(error).__name__
    if isinstance(error, OSError) and error.strerror:
        return f"{name}: {error.strerror} ({error.filename})"
    return name


@contextmanager
def startup_boundary(source: str) -> Generator[None]:
    """Exit with the failed-run code when loading *source* fails.

    Configuration is loaded while modules are imported, before the command can
    handle errors, and an uncaught exception would exit with 1.

    Author: Ron Webb
    Since: 3.0.0
    """
    try:
        yield
    except Exception as error:  # pylint: disable=broad-exception-caught
        print(
            f"Run failed: cannot load {source} ({describe_failure(error)}).",
            file=sys.stderr,
        )
        raise SystemExit(EXIT_FAILED) from None


with startup_boundary("logging.ini or the LITSCAN_CONFIG_DIR folder"):
    _bootstrapper = EnvDirBootstrap(
        env_var="LITSCAN_CONFIG_DIR",
        resources=["logging.ini", "lit_ignore", ".litscanignore", "config.ini"],
        package="litscan",
    )

    _bootstrapper.setup()

    CONF_DIR = str(_bootstrapper.get_dir())
    LIT_IGNORE_PATH = _bootstrapper.resolve("lit_ignore")
    PATH_IGNORE_PATH = _bootstrapper.resolve(".litscanignore")
