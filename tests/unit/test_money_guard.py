"""The test suite must not be able to spend money by accident (D-050)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).parents[2]


@pytest.mark.parametrize("switch", [None, "", "no", "YES", "1"])
def test_paid_tests_skip_themselves(switch: str | None, tmp_path: Path) -> None:
    """Even when asked for by name, a paid test does not run without the exact switch.

    It runs a harmless stand-in with the same marker, under the real ``conftest.py``.
    """
    proof = tmp_path / "ran"
    stand_in = tmp_path / "test_paid.py"
    stand_in.write_text(
        "import pathlib, pytest\n"
        "@pytest.mark.real_provider\n"
        "@pytest.mark.macos\n"
        f"def test_it(): pathlib.Path({str(proof)!r}).touch()\n"
    )
    (tmp_path / "conftest.py").write_text((_ROOT / "tests/conftest.py").read_text())
    environment = {k: v for k, v in os.environ.items() if k != "VOI_SPEND_MONEY"}
    if switch is not None:
        environment["VOI_SPEND_MONEY"] = switch

    done = subprocess.run(  # noqa: S603 (fixed command)
        [
            sys.executable,
            "-m",
            "pytest",
            "-c",
            str(_ROOT / "pyproject.toml"),
            "-m",
            "macos",
            "-p",
            "no:cacheprovider",
            str(stand_in),
        ],
        cwd=_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert "1 skipped" in done.stdout
    assert not proof.exists()


def test_every_live_test_is_marked() -> None:
    """A file that asks for real keys must carry the marker that the guard checks."""
    for path in (_ROOT / "tests").rglob("test_*.py"):
        text = path.read_text()
        if "read_credential(" in text and path.name.endswith("_live.py"):
            assert "pytest.mark.real_provider" in text, path
