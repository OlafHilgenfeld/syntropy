import itertools
import json
from pathlib import Path
import random
import shutil
import subprocess

import pytest

from core.policy_canonicalization import canonicalize
from core.repro import generate_state
from core.rules import RULES_STD
from core.state_model import Deck, GameState
import m1_controller as m1


PERFECT = ((0, 0), (0, 1), (0, 2), (0, 3), (0, 4), (2, 4), (3, 0), (3, 1), (3, 2), (3, 3))
SOLVED = PERFECT[:6] + PERFECT[6:][::-1]


@pytest.fixture
def browser_rules():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is required for the M1 browser parity tests")
    runner = Path(__file__).with_name("m1_web_runner.mjs")

    def run(**payload):
        result = subprocess.run(
            [node, str(runner)], input=json.dumps(payload),
            capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    return run


def _snapshot(view):
    if view is None:
        return None
    return [list(map(list, view.visible_cards)), view.move_count, view.status.value, view.revision]


def _position(hand):
    return GameState.from_hand(hand, rules=RULES_STD)


def _assert_game_parity(browser_rules, monkeypatch, games):
    draws = iter(())
    monkeypatch.setattr(m1, "generate_state", lambda seed, config: _position(next(draws)))
    actual = browser_rules(games=games)["games"]
    controller = m1.GameController(seed_source=lambda: 0)
    for case, results in zip(games, actual, strict=True):
        draws = iter(case["draws"])
        # A restart resets the game while reusing the Python feature registry.
        if case["commands"][0] is not None:
            controller = m1.GameController(seed_source=lambda: 0)
        first = previous = None
        for command, result in zip(case["commands"], results, strict=True):
            if command is None:
                previous = controller.current_view() if first is not None else None
                first = controller.new_game()
                expected = first
            else:
                before = controller.current_view()
                start, length, target, *options = command
                versions = {"start": first, "previous": previous}
                origin = versions[options[0]] if options else before
                expected = controller.submit_move(
                    start, length, target,
                    origin.game_id if origin else None, origin.revision if origin else None,
                )
                assert controller.current_view() == (expected or before)
            assert result == _snapshot(expected), (case["draws"], command)


def test_all_move_coordinates_in_both_orientations(browser_rules, monkeypatch):
    playing = generate_state(101, None).seq
    invalid_types = [
        (True, 1, 0), (0, True, 2), (0, 1, True),
        (0.5, 1, 2), (0, "1", 2), (0, 1, None),
    ]
    moves = list(itertools.product(range(-1, 12), repeat=3)) + invalid_types
    games = [
        {"draws": [hand], "commands": [None, move]}
        for hand in (playing, playing[::-1]) for move in moves
    ]
    _assert_game_parity(browser_rules, monkeypatch, games)


def test_mirror_transitions_end_states_and_stale_commands(browser_rules, monkeypatch):
    playing = generate_state(101, None).seq
    moves = [(2, 2, 4), (9, 1, 0), (3, 2, 5), (0, 1, 9), (0, 2, 8), (8, 2, 0)]
    mirrored_moves = [(10 - length - start, length, 10 - length - target) for start, length, target in moves]
    games = [
        {"draws": [PERFECT, SOLVED, playing], "commands": [(0, 1, 9), None, *moves]},
        {"draws": [playing[::-1]], "commands": [None, *mirrored_moves]},
        {
            "draws": [playing, playing],
            "commands": [None, (0, 1, 9), (0, 1, 9, "start"), None, (0, 1, 9, "previous"), (0, 1, 9)],
        },
    ]
    for goal in (SOLVED, PERFECT):
        start = goal[1:3] + goal[:1] + goal[3:]
        for hand, move in ((start, (2, 1, 0)), (start[::-1], (7, 1, 9))):
            games.append({"draws": [hand, hand], "commands": [None, move, (0, 1, 9), None]})
    _assert_game_parity(browser_rules, monkeypatch, games)


def test_classification_and_standard_deck(browser_rules):
    deck = Deck.standard(RULES_STD).cards
    rng = random.Random(20261127)
    hands = [tuple(rng.sample(deck, 10)) for _ in range(128)]
    for hand in hands[:]:
        runs = [tuple(sorted(card for card in hand if card[0] == color)) for color in range(4)]
        blocks = [run for run in runs if run]
        by_color = tuple(itertools.chain.from_iterable(blocks))
        mixed = blocks[0][::-1] + tuple(itertools.chain.from_iterable(blocks[1:]))
        unordered = tuple(itertools.chain.from_iterable(reversed(blocks)))
        hands.extend([by_color, mixed, unordered])
    hands.extend([PERFECT, SOLVED])
    hands.extend(hand[::-1] for hand in hands[:])

    actual = browser_rules(hands=hands, draws=True)
    reference = m1.GameController()
    expected = [reference._status(canonicalize(_position(hand))[0]).value for hand in hands]
    assert set(expected) == {"PLAYING", "SOLVED", "PERFECT"}
    assert actual["statuses"] == expected
    for hand in actual["hands"]:
        cards = tuple(map(tuple, hand))
        assert len(cards) == len(set(cards)) == 10
        assert set(cards) <= set(deck)


def test_visible_gap_coordinates(browser_rules):
    # Table from the M1 integration contract, including adjacent and inner no-ops.
    block_gaps = [(10, 2, 2, gap) for gap in range(-1, 12)]
    other_gaps = [(10, 0, 10, gap) for gap in range(11)] + [(10, 9, 1, 0), (10, 0, 1, 10)]
    expected = [None, 0, 1, None, None, None, 3, 4, 5, 6, 7, 8, None]
    assert browser_rules(gaps=block_gaps + other_gaps)["insertions"] == expected + [None] * 11 + [0, 9]
