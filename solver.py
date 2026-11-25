from core import domain_types as T

def clusters_are_contiguous(seq: T.Hand) -> bool:
    """
    True, wenn jede Farbe (color_id) in seq höchstens in *einem* zusammenhängenden Block vorkommt.
    Beispiel ok: 0 0 2 2 1  (jede Farbe: max 1 Block)
    Beispiel nicht ok: 0 2 0  (Farbe 0 in 2 getrennten Blöcken)
    """
    seen: set[int] = set()
    i: int = 0
    n: int = len(seq)

    while i < n:
        cid: int = seq[i][0]
        j: int = i
        while j < n and seq[j][0] == cid:
            j += 1
        if cid in seen:
            return False
        seen.add(cid)
        i = j

    return True


def is_monotonic(vals: list[int]) -> bool:
    """
    True, wenn vals monoton nicht-fallend ODER monoton nicht-steigend ist.
    - erlaubt Gleichheit (<= / >=), was bei echten Karten-Duplikaten nützlich ist.
    """
    m: int = len(vals)
    if m <= 1:
        return True

    inc: bool = True
    dec: bool = True
    for k in range(m - 1):
        if vals[k] > vals[k + 1]:
            inc = False
        if vals[k] < vals[k + 1]:
            dec = False
        if not inc and not dec:
            return False

    return True


def is_solved(seq: T.Hand) -> bool:
    """
    Minimalziel:
    1) Farben geclustert (jede color_id höchstens ein zusammenhängender Block)
    2) innerhalb jedes Farbblocks: Werte monoton (auf- oder absteigend)
    """

    if not clusters_are_contiguous(seq):
        return False

    i: int = 0
    n: int = len(seq)
    while i < n:
        cid: int = seq[i][0]
        j: int = i
        while j < n and seq[j][0] == cid:
            j += 1

        vals: list[int] = [v for (_c, v) in seq[i:j]]
        if not is_monotonic(vals):
            return False

        i = j

    return True
