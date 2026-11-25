from . import domain_types as T
from . import state_model as C


def _indices_from_block_input(blk: object) -> list[int]:
    """Return zero-based contiguous indices parsed from int-digit or tuple block input."""
    if isinstance(blk, tuple):
        if not blk:
            raise ValueError("nicht möglich – leerer Block")
        one_based = [int(x) for x in blk]
    else:
        one_based = [int(ch) for ch in str(blk)]

    if len(set(one_based)) != len(one_based):
        raise ValueError("nicht möglich – Block enthält Duplikate")

    return sorted([x - 1 for x in one_based])


def apply_block_move(seq: T.Hand, blk: object, shift: int) -> tuple[T.Hand, dict[str, object]]:
    """Apply a validated block move to a hand and return the new hand plus move effect."""

    # 0-Moves nicht zulassen
    if shift == 0:
        raise ValueError("Distanz darf nicht 0 sein")

    idx = _indices_from_block_input(blk)
    n = len(seq)

    # Bereich prüfen
    if any(x < 0 or x >= n for x in idx):
        raise ValueError("nicht möglich – Index außerhalb der Hand")
    if any(idx[k + 1] != idx[k] + 1 for k in range(len(idx) - 1)):
        raise ValueError("nicht möglich – Block nicht zusammenhängend")

    src = idx[0]
    j = idx[-1]
    length = j - src + 1

    # gewünschte Zielposition (Startindex) im Ergebnis
    dst = src + shift

    # harte Grenzen (du willst aktuell 'nicht möglich' statt clamping)
    if not (0 <= dst <= n - length):
        raise ValueError("nicht möglich – Distanz zu groß")

    block = seq[src:src + length]
    rest = seq[:src] + seq[src + length:]

    new_seq = rest[:dst] + block + rest[dst:]

    move_effect = {
        "block": blk,
        "shift": shift,
        "src_idx": src,
        "dst_idx": dst,
        "length": length,
        "tokens": tuple(block),
        "before": seq,
        "after": new_seq,
    }

    return new_seq, move_effect
