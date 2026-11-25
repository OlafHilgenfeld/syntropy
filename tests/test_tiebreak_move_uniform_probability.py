import random

from policies.policy import select_by_min_lexicographic_score


def _scored_moves_with_1_vs_9_symmetry_buckets() -> list[tuple[tuple[float, ...], dict[str, int]]]:
    """Return a forced tie list with one symmetry bucket of size 1 and one of size 9."""
    scored: list[tuple[tuple[float, ...], dict[str, int]]] = []
    scored.append(
        (
            (0.0, 0.0),
            {
                "move_id": 0,
                "src_idx": 2,
                "dst_idx": 3,
                "length": 1,
                "shift": 1,
                "block": (3,),
                "n": 20,
            },
        )
    )
    for move_id in range(1, 10):
        scored.append(
            (
                (0.0, 0.0),
                {
                    "move_id": move_id,
                    "src_idx": 5,
                    "dst_idx": 7,
                    "length": 1,
                    "shift": 2,
                    "block": (6,),
                    "n": 20,
                },
            )
        )
    return scored


def test_tiebreak_sampling_is_move_uniform_not_bucket_uniform() -> None:
    """Validate tie-break sampling is approximately uniform across move objects despite uneven bucket sizes."""
    scored_moves = _scored_moves_with_1_vs_9_symmetry_buckets()
    n_draws = 20000
    counts: dict[int, int] = {move_id: 0 for move_id in range(10)}
    for seed in range(n_draws):
        chosen = select_by_min_lexicographic_score(scored_moves, rng=random.Random(seed), state=None)
        assert chosen is not None
        move_id = int(chosen["move_id"])
        counts[move_id] = counts.get(move_id, 0) + 1

    expected = float(n_draws) / 10.0
    tolerance = expected * 0.10
    for move_id in range(10):
        assert abs(float(counts[move_id]) - expected) <= tolerance
