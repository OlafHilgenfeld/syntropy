from . import domain_types as T
from . import state_model as C


def mirror_seq(seq: tuple[tuple[int, int], ...]) -> tuple[tuple[int, int], ...]:
    """Return the mirrored sequence by reversing token order."""
    return tuple(reversed(seq))


def canonical_seq(seq: tuple[tuple[int, int], ...]) -> tuple[tuple[int, int], ...]:
    """Return the mirror-invariant canonical representative of one sequence."""
    mirrored = mirror_seq(seq)
    return seq if seq <= mirrored else mirrored


def canonical_move_sort_key(
    next_seq: tuple[tuple[int, int], ...]
) -> tuple[tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]]:
    """Return a stable mirror-consistent sorting key for one move successor sequence."""
    return canonical_seq(next_seq), next_seq


def _block_from_src_len(src_idx: int, length: int) -> tuple[int, ...]:
    """Return one-based contiguous block indices for a source start and length."""
    return tuple(range(int(src_idx) + 1, int(src_idx) + int(length) + 1))


def _mirror_src_dst(src_idx: int, dst_idx: int, length: int, n: int) -> tuple[int, int]:
    """Return mirrored source and destination indices for one move effect triple."""
    mirrored_src = int(n - length) - int(src_idx)
    mirrored_dst = int(n - length) - int(dst_idx)
    return int(mirrored_src), int(mirrored_dst)


def mirror_move(
    move: C.Move | dict[str, object], n_tokens: int | None = None, n: int | None = None
) -> C.Move | dict[str, object]:
    """Return the mirrored equivalent of a move for a sequence length."""
    if n_tokens is None and n is None:
        raise ValueError("mirror_move requires n_tokens or n.")
    tokens_count = int(n_tokens if n_tokens is not None else n)
    src_idx = int(move["src_idx"]) if isinstance(move, dict) else int(move.src_idx)
    dst_idx = int(move["dst_idx"]) if isinstance(move, dict) else int(move.dst_idx)
    length = int(move["length"]) if isinstance(move, dict) else int(move.length)
    mirrored_src, mirrored_dst = _mirror_src_dst(src_idx=src_idx, dst_idx=dst_idx, length=length, n=tokens_count)
    mirrored_shift = int(mirrored_dst - mirrored_src)
    mirrored_block = _block_from_src_len(src_idx=mirrored_src, length=length)

    if isinstance(move, dict):
        mirrored_move = dict(move)
        mirrored_move["block"] = mirrored_block
        mirrored_move["shift"] = int(mirrored_shift)
        mirrored_move["src_idx"] = int(mirrored_src)
        mirrored_move["dst_idx"] = int(mirrored_dst)
        mirrored_move["length"] = int(length)
        mirrored_move["n"] = int(tokens_count)
        return mirrored_move

    return C.Move(
        block=mirrored_block,
        shift=int(mirrored_shift),
        n=int(move.n),
        src_idx=int(mirrored_src),
        dst_idx=int(mirrored_dst),
        length=int(length),
        tokens=tuple(reversed(move.tokens)),
        before=mirror_seq(move.before),
        after=mirror_seq(move.after),
    )
