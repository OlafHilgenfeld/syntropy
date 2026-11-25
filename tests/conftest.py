# tests/conftest.py
import os
import sys

import pytest

from core import rules
from core.state_model import Deck, GameState
from features import ALL_FEATURES, FeatureRegistry, FeatureContext, register_feature_list


def _is_update_golden_enabled() -> bool:
    """Return whether UPDATE_GOLDEN requests snapshot writes for this test run."""
    value = str(os.environ.get("UPDATE_GOLDEN", "")).strip().lower()
    return value in ("1", "true", "yes", "y")


def _resolve_requested_xdist_workers(config: pytest.Config) -> int | None:
    """Return requested xdist worker count, with auto/unknown values treated as parallel."""
    numprocesses = getattr(config.option, "numprocesses", None)
    if numprocesses is None:
        return None
    if isinstance(numprocesses, int):
        return int(numprocesses)

    text = str(numprocesses).strip().lower()
    if text in ("", "0", "no", "none", "false"):
        return 0
    if text == "auto":
        return 999
    if text.isdigit():
        return int(text)
    return 999


def _is_parallel_xdist_run(config: pytest.Config) -> bool:
    """Return whether this run is under effective xdist parallel execution."""
    if bool(getattr(config, "workerinput", None)):
        return True
    if config.pluginmanager.hasplugin("xdist") and bool(str(os.environ.get("PYTEST_XDIST_WORKER", "")).strip()):
        return True
    workers = _resolve_requested_xdist_workers(config)
    return bool(workers is not None and workers > 1)


def pytest_configure(config: pytest.Config) -> None:
    """Enforce safe sequential-only golden updates and emit visibility notice."""
    if not _is_update_golden_enabled():
        return

    message = (
        "UPDATE_GOLDEN=1 aktiv: Golden-Files werden geschrieben; "
        "bitte sequentiell ausfuehren (pytest -q)."
    )
    reporter = config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None:
        reporter.write_line(message, yellow=True)
    sys.stderr.write(message + "\n")

    if _is_parallel_xdist_run(config):
        raise pytest.UsageError(
            "UPDATE_GOLDEN=1 darf nicht mit pytest-xdist ausgefuehrt werden. "
            "Bitte fuehre den Lauf sequentiell aus: pytest -q"
        )


@pytest.fixture()
def ruleset() -> object:
    """Return the computed result for `ruleset`."""
    return rules.RULES_STD


@pytest.fixture()
def registry() -> object:
    """Return the computed result for `registry`."""
    reg = FeatureRegistry()
    register_feature_list(reg, ALL_FEATURES)
    return reg


@pytest.fixture()
def ctx(registry: object) -> object:
    """Return the computed result for `ctx`."""
    return FeatureContext(registry)


@pytest.fixture()
def state(ruleset: object) -> object:
    """Return the computed result for `state`."""
    deck = Deck.standard(ruleset)
    return GameState.new_hand(deck, rules=ruleset, cards=10, seed=123)


@pytest.fixture()
def state2(ruleset: object) -> object:
    """Return the computed result for `state2`."""
    deck = Deck.standard(ruleset)
    return GameState.new_hand(deck, rules=ruleset, cards=10, seed=124)


@pytest.fixture()
def smoke_feature_ids() -> object:
    """Return the computed result for `smoke_feature_ids`."""
    return (
        "a_seq_colors",
        "a_seq_values",
        "m_move_dirs",
        "m_blocksizes",
        "m_move_distances",
        "e_num_moves",
        "e_total_distance",
    )
