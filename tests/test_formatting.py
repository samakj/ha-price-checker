"""Check that every file has been formatted with dprint."""

from pathlib import Path
import shutil
import subprocess
import sys

PROJECT_FOLDER = Path(__file__).resolve().parent.parent


def _find_dprint() -> str | None:
    """Return the dprint next to the running Python, or the one on PATH."""
    beside_python = Path(sys.executable).parent / "dprint"
    if beside_python.exists():
        return str(beside_python)
    return shutil.which("dprint")


def test_files_are_formatted() -> None:
    """Fail when dprint would change any file."""
    dprint = _find_dprint()
    assert dprint is not None, "dprint is not installed. Run: pip install -r requirements_development.txt"

    result = subprocess.run(
        [dprint, "check"],
        cwd=PROJECT_FOLDER,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, (
        "Some files are not formatted. Run dprint fmt, then try again.\n" + result.stdout + result.stderr
    )
