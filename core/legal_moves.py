from . import mechanics as M
from . import state_model as C
from .mirror import canonical_move_sort_key


def _enumerate_legal_moves(
    state: C.GameState, max_block_len: int | None = None, max_src_domain: int = 9
) -> list[dict[str, int]]:
    """Enumerate all legal block moves in deterministic raw order for internal engine usage."""
    n = len(state.seq)
    if n <= 0:
        return []

    _ = max_src_domain
    max_src = int(n)
    if max_src <= 0:
        return []

    if max_block_len is None:
        max_block_len = int(max(1, int(state.cards) - 1))

    legal: list[dict[str, int]] = []
    block_limit = min(int(max_block_len), max_src)
    for block_len in range(1, block_limit + 1):
        for src_idx in range(0, max_src - block_len + 1):
            dst_min = 0
            dst_max = n - block_len
            block_indices = tuple(range(src_idx + 1, src_idx + block_len + 1))
            for dst_idx in range(dst_min, dst_max + 1):
                shift = dst_idx - src_idx
                if shift == 0:
                    continue
                legal.append(
                    {
                        "block": block_indices,
                        "shift": int(shift),
                        "src_idx": int(src_idx),
                        "dst_idx": int(dst_idx),
                        "length": int(block_len),
                        "n": int(n),
                    }
                )

    legal.sort(key=lambda m: (m["src_idx"], m["length"], m["dst_idx"], tuple(m["block"]), m["shift"]))
    return legal


def apply_move_to_seq(seq: tuple[tuple[int, int], ...], move: dict[str, int]) -> tuple[tuple[int, int], ...]:
    """Apply one legal move to seq with pure mechanics and return the next sequence."""
    next_seq, _ = M.apply_block_move(seq, move["block"], int(move["shift"]))
    return next_seq


def canonical_ordered_moves(state: C.GameState) -> list[dict[str, int]]:
    """Return legal moves sorted by mirror-consistent canonical next-state keys for policy usage."""
    raw_moves = _enumerate_legal_moves(state)
    if not raw_moves:
        return []

    items: list[
        tuple[
            tuple[
                tuple[tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]],
                tuple[int, int, int, int, tuple[tuple[int, int], ...]],
            ],
            dict[str, int],
        ]
    ] = []
    for move in raw_moves:
        next_seq, effect = M.apply_block_move(tuple(state.seq), move["block"], int(move["shift"]))
        items.append(((canonical_move_sort_key(next_seq), _canonical_effect_key(effect, len(state.seq))), dict(move)))
    items.sort(key=lambda item: item[0])
    return [item[1] for item in items]


def _canonical_effect_key(effect: dict[str, object], n: int) -> tuple[int, int, int, int, tuple[tuple[int, int], ...]]:
    """Return a mirror-invariant effect key for stable ordering among equal canonical next states."""
    src_idx = int(effect["src_idx"])
    dst_idx = int(effect["dst_idx"])
    length = int(effect["length"])
    mirrored_src = int(n - length) - src_idx
    mirrored_dst = int(n - length) - dst_idx
    canonical_src = int(min(src_idx, mirrored_src))
    canonical_dst = int(min(dst_idx, mirrored_dst))
    tokens = tuple(sorted((int(token[0]), int(token[1])) for token in effect["tokens"]))
    return (
        int(length),
        int(abs(dst_idx - src_idx)),
        int(canonical_src),
        int(canonical_dst),
        tokens,
    )
