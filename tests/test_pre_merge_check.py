"""Tests for scripts/pre-merge-check.sh."""
import os
import stat
import sys


SCRIPT = "scripts/pre-merge-check.sh"


def test_script_exists() -> None:
    assert os.path.isfile(SCRIPT), f"{SCRIPT} not found"


def test_script_is_executable() -> None:
    if sys.platform == "win32":
        # Git Bash executes .sh files regardless of Unix permission bits.
        # Verify the file is non-empty instead.
        assert os.path.getsize(SCRIPT) > 0, f"{SCRIPT} is empty"
    else:
        mode = os.stat(SCRIPT).st_mode
        assert mode & stat.S_IXUSR, f"{SCRIPT} is not executable (missing S_IXUSR)"
