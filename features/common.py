# ─────────────────────────────
# E – Effizienz
# ─────────────────────────────
def _canonical_move_payload(move: object) -> object:
    """Return the canonical move payload from wrapped history entries when present."""
    payload = getattr(move, "move_canonical", None)
    return payload if payload is not None else move


def _get_move_history(state: object) -> object:
    """Return the computed result for `_get_move_history`."""
    mh = getattr(state, "move_history", None)
    if mh is None:
        raise AttributeError("E-Features erwarten state.move_history (Liste von Move-Objekten).")
    return mh

def _get_src_dst(move: object) -> object:
    """Return the computed result for `_get_src_dst`."""
    move = _canonical_move_payload(move)
    src = getattr(move, "src_idx", None)
    dst = getattr(move, "dst_idx", None)
    if src is None or dst is None:
        raise AttributeError("Move benötigt `src_idx` und `dst_idx` für Distanz-basierte E-Features.")
    return src, dst

def _get_move_len(move: object) -> object:
    # kanonisch: length
    """Return the computed result for `_get_move_len`."""
    move = _canonical_move_payload(move)
    ln = getattr(move, "length", None)
    if ln is not None:
        return int(ln)

    # fallback: tokens (Liste)
    toks = getattr(move, "tokens", None)
    if toks is not None:
        return int(len(toks))

    raise AttributeError("Move benötigt `length` oder `tokens` (Liste) für Längen-basierte E-Features.")



# =============================================================================

# ─────────────────────────────
# A – Anordnung / Endbild
# ─────────────────────────────
def _seq_from_state(state: object) -> object:
    """Return the computed result for `_seq_from_state`."""
    seq = getattr(state, "seq", None)
    if seq is None:
        raise AttributeError("A-Features: erwartet state.seq.")
    return list(seq)

def _rules_from_state(state: object) -> object:
    """Return the computed result for `_rules_from_state`."""
    rules = getattr(state, "rules", None)
    if rules is None:
        raise AttributeError("A-Features (Klassen): erwartet state.rules (Ruleset mit color_to_class).")
    return rules

def _class_of_token(token: object, rules: object) -> object:
    """Return the computed result for `_class_of_token`."""
    color_id = token[0]  # Token = (color_id, value_id)
    return rules.class_of_color(int(color_id))

def _token_color(token: object) -> object:
    # bevorzugt: Attribute
    """Return the computed result for `_token_color`."""
    for attr in ("color", "suit"):
        if hasattr(token, attr):
            return getattr(token, attr)
    # fallback: tuple/list (suit,color) an Position 0
    if isinstance(token, (tuple, list)) and len(token) >= 1:
        return token[0]
    # letzter Ausweg: repr (stabil genug fürs Blocken, nicht fürs UI)
    return repr(token)

def _token_value(token: object) -> object:
    # bevorzugt: Attribute
    """Return the computed result for `_token_value`."""
    for attr in ("value", "rank"):
        if hasattr(token, attr):
            return getattr(token, attr)
    # fallback: tuple/list (suit,value) an Position 1
    if isinstance(token, (tuple, list)) and len(token) >= 2:
        return token[1]
    raise AttributeError(
        "A-Features: Token braucht value/rank (Attribut) oder (suit,value)-Tuple."
    )

def _color_blocks(seq: object) -> object:
    """
    Rückgabe: Liste von Blöcken, jeder Block ist eine Liste von Tokens.
    Block = maximal zusammenhängende Tokens gleicher Farbe.
    """
    if not seq:
        return []

    blocks = []
    cur = [seq[0]]
    cur_c = _token_color(seq[0])

    for t in seq[1:]:
        c = _token_color(t)
        if c == cur_c:
            cur.append(t)
        else:
            blocks.append(cur)
            cur = [t]
            cur_c = c

    blocks.append(cur)
    return blocks

def _is_strictly_increasing(vals: object) -> object:
    """Return the computed result for `_is_strictly_increasing`."""
    return all(vals[i] < vals[i+1] for i in range(len(vals)-1))

def _is_strictly_decreasing(vals: object) -> object:
    """Return the computed result for `_is_strictly_decreasing`."""
    return all(vals[i] > vals[i+1] for i in range(len(vals)-1))

def _inversions(vals: object) -> object:
    # O(n^2) reicht bei H=6 locker.
    """Return the computed result for `_inversions`."""
    inv = 0
    for i in range(len(vals)):
        for j in range(i+1, len(vals)):
            if vals[i] > vals[j]:
                inv += 1
    return inv

def _variance(nums: object) -> object:
    # Populationsvarianz (nicht sample). Für UI/Score egal, aber deterministisch.
    """Return the computed result for `_variance`."""
    if not nums:
        return 0.0
    m = sum(nums) / len(nums)
    return sum((x - m) ** 2 for x in nums) / len(nums)

def _unique_preserve_order(xs: object) -> object:
    """Return the computed result for `_unique_preserve_order`."""
    seen = set()
    out = []
    for x in xs:
        if x not in seen:
            out.append(x)
            seen.add(x)
    return out

def _block_inconsistency(vals: object) -> object:
    """
    'Unstetigkeiten' als lokale Richtungsbrüche (adjacent violations),
    richtungsinvariant via min(up_violations, down_violations).

    - up_violation: vals[i] >= vals[i+1]
    - down_violation: vals[i] <= vals[i+1]
    """
    if len(vals) < 2:
        return 0
    up_v = 0
    down_v = 0
    for i in range(len(vals) - 1):
        if vals[i] >= vals[i + 1]:
            up_v += 1
        if vals[i] <= vals[i + 1]:
            down_v += 1
    return int(min(up_v, down_v))

def _block_directions_from_state(state: object) -> object:
    """Return the computed result for `_block_directions_from_state`."""
    seq = _seq_from_state(state)
    blocks = _color_blocks(seq)

    dirs = []
    for b in blocks:
        vals = [int(_token_value(t)) for t in b]
        if len(vals) < 2:
            dirs.append("flat")
        elif _is_strictly_increasing(vals):
            dirs.append("up")
        elif _is_strictly_decreasing(vals):
            dirs.append("down")
        else:
            dirs.append("mixed")
    return dirs


# =============================================================================

# ─────────────────────────────
# M – Movement / Gestik
# ─────────────────────────────
def _move_history(state: object) -> object:
    """Return the computed result for `_move_history`."""
    mh = getattr(state, "move_history", None)
    if mh is None:
        raise AttributeError("M-Features: erwartet state.move_history.")
    return list(mh)

def _move_src(move: object) -> object:
    """Return the computed result for `_move_src`."""
    move = _canonical_move_payload(move)
    return getattr(move, "src_idx", None)

def _move_dst(move: object) -> object:
    """Return the computed result for `_move_dst`."""
    move = _canonical_move_payload(move)
    return getattr(move, "dst_idx", None)

def _move_len(move: object) -> object:
    # bevorzugt length, fallback block_length
    """Return the computed result for `_move_len`."""
    move = _canonical_move_payload(move)
    ln = getattr(move, "length", None)
    if ln is None:
        ln = getattr(move, "block_length", None)
    return ln

def _move_before(move: object) -> object:
    """Return the computed result for `_move_before`."""
    move = _canonical_move_payload(move)
    return getattr(move, "before", None)

def _move_after(move: object) -> object:
    """Return the computed result for `_move_after`."""
    move = _canonical_move_payload(move)
    return getattr(move, "after", None)

def _move_tokens(move: object) -> object:
    """Return the computed result for `_move_tokens`."""
    move = _canonical_move_payload(move)
    toks = getattr(move, "tokens", None)
    if toks is not None:
        return list(toks)

    before = _move_before(move)
    src = _move_src(move)
    ln = _move_len(move)
    if before is not None and src is not None and ln is not None:
        return list(before[src:src+ln])

    raise AttributeError("Move braucht tokens ODER (before + src_idx + length).")

def _move_interval_before(move: object) -> object:
    """Return the computed result for `_move_interval_before`."""
    src = _move_src(move)
    ln = _move_len(move)
    if src is None or ln is None:
        raise AttributeError("Move braucht src_idx und length für Intervall-Features.")
    return (int(src), int(src) + int(ln) - 1)

def _move_center_before(move: object) -> object:
    """Return the computed result for `_move_center_before`."""
    a, b = _move_interval_before(move)
    return (a + b) / 2.0

def _move_distance(move: object) -> object:
    """Return the computed result for `_move_distance`."""
    src = _move_src(move); dst = _move_dst(move)
    if src is None or dst is None:
        raise AttributeError("Move braucht src_idx und dst_idx für Distanz/Richtung.")
    return int(abs(dst - src))

def _move_signed_disp(move: object) -> object:
    """Return the computed result for `_move_signed_disp`."""
    src = _move_src(move); dst = _move_dst(move)
    if src is None or dst is None:
        raise AttributeError("Move braucht src_idx und dst_idx für gerichtete Bewegung.")
    return int(dst - src)

def _move_dir(move: object) -> object:
    """Return the computed result for `_move_dir`."""
    d = _move_signed_disp(move)
    if d > 0: return 1
    if d < 0: return -1
    return 0

def _runs(values: object) -> object:
    """Run-Length-Encoding: liefert Längen gleicher aufeinanderfolgender Werte."""
    if not values:
        return []
    out = []
    cur = values[0]
    ln = 1
    for v in values[1:]:
        if v == cur:
            ln += 1
        else:
            out.append(ln)
            cur = v
            ln = 1
    out.append(ln)
    return out

def _dir_runs(dirs: object) -> object:
    """Run-Längen für Richtungen (0er werden entfernt)."""
    nz = [d for d in dirs if d != 0]
    return _runs(nz), nz

def _periodicity_score(dirs: object) -> object:
    """
    Simple, deterministische Periodizität:
    sucht kleinste Periode p (1..n//2) mit maximaler Match-Rate.
    Return: (best_period, best_match_rate) mit match_rate in [0,1].
    """
    nz = [d for d in dirs if d != 0]
    n = len(nz)
    if n < 4:
        return (0, 0.0)

    best_p = 0
    best_r = 0.0
    for p in range(1, n // 2 + 1):
        matches = 0
        total = n - p
        for i in range(total):
            if nz[i] == nz[i + p]:
                matches += 1
        r = matches / total if total else 0.0
        if r > best_r:
            best_r = r
            best_p = p
    return (best_p, float(best_r))

def _adjacency_pairs(seq: object) -> object:
    """Set von (i,i+1) für Nachbarschaften gleicher Farbe."""
    pairs = set()
    for i in range(len(seq) - 1):
        if _token_color(seq[i]) == _token_color(seq[i+1]):
            pairs.add((i, i+1))
    return pairs

def _color_block_bounds(seq: object, i: object) -> object:
    """Bounds (l,r) des Farbblocks (zusammenhängend) um Position i."""
    c = _token_color(seq[i])
    l = i
    while l-1 >= 0 and _token_color(seq[l-1]) == c:
        l -= 1
    r = i
    while r+1 < len(seq) and _token_color(seq[r+1]) == c:
        r += 1
    return l, r
