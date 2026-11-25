import os
import subprocess
import sys

import pytest


def _has_xdist() -> bool:
    """Return whether pytest-xdist is available in the active interpreter."""
    try:
        __import__("xdist")
    except Exception:
        return False
    return True


def _run_pytest(args: list[str], extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    """Run a subprocess pytest command and return the captured completed process."""
    env = dict(os.environ)
    env.pop("PYTEST_XDIST_WORKER", None)
    env.pop("PYTEST_XDIST_WORKER_COUNT", None)
    if extra_env:
        env.update(extra_env)
    command = [sys.executable, "-m", "pytest", *args]
    return subprocess.run(command, cwd=".", env=env, capture_output=True, text=True, check=False)


def _output_text(result: subprocess.CompletedProcess[str]) -> str:
    """Return combined subprocess stdout and stderr for robust assertion matching."""
    return f"{result.stdout}\n{result.stderr}"


@pytest.mark.skipif(not _has_xdist(), reason="pytest-xdist not installed")
def test_update_golden_rejects_parallel_xdist_run() -> None:
    """Validate UPDATE_GOLDEN hard-fails when xdist parallel workers are requested."""
    result = _run_pytest(
        ["-q", "-n", "2", "tests/test_determinism.py::test_resolve_is_deterministic"],
        extra_env={"UPDATE_GOLDEN": "1"},
    )
    assert result.returncode != 0
    output = _output_text(result)
    assert "UPDATE_GOLDEN=1 darf nicht mit pytest-xdist ausgefuehrt werden" in output


def test_update_golden_allows_sequential_run_and_logs_notice() -> None:
    """Validate UPDATE_GOLDEN works sequentially and emits the write-mode visibility notice."""
    result = _run_pytest(
        ["-q", "tests/test_determinism.py::test_resolve_is_deterministic"],
        extra_env={"UPDATE_GOLDEN": "1"},
    )
    assert result.returncode == 0
    output = _output_text(result)
    assert "UPDATE_GOLDEN=1 aktiv: Golden-Files werden geschrieben" in output


@pytest.mark.skipif(not _has_xdist(), reason="pytest-xdist not installed")
def test_parallel_xdist_still_allowed_without_update_golden() -> None:
    """Validate normal xdist parallel runs still work when UPDATE_GOLDEN is not enabled."""
    result = _run_pytest(["-q", "-n", "2", "tests/test_determinism.py::test_resolve_is_deterministic"])
    assert result.returncode == 0
    output = _output_text(result)
    assert "UPDATE_GOLDEN=1 darf nicht mit pytest-xdist ausgefuehrt werden" not in output
