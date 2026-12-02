# Spiegelvertrag reproduzieren

Der Zug verschiebt die mittlere Karte nach links. Sein Spiegelbild verschiebt dieselbe Karte nach rechts. Beide Wege ergeben gespiegelte sichtbare Folgen mit demselben kanonischen Repräsentanten.

```sh
python - <<'PY'
from core.legal_moves import apply_move_to_seq
from core.mirror import canonical_seq, mirror_move, mirror_seq

hand = ((0, 0), (0, 1), (0, 2))
move = {"block": (2,), "shift": -1, "src_idx": 1, "dst_idx": 0, "length": 1, "n": 3}
forward = apply_move_to_seq(hand, move)
mirrored = mirror_move(move, n_tokens=3)
backward = apply_move_to_seq(mirror_seq(hand), mirrored)
assert (mirrored["src_idx"], mirrored["dst_idx"], mirrored["shift"]) == (1, 2, 1)
assert forward == ((0, 1), (0, 0), (0, 2))
assert backward == mirror_seq(forward)
assert canonical_seq(forward) == canonical_seq(backward)
PY
```

Mit dem [Testprofil](../../../requirements-test.txt) aus dem Stammverzeichnis ausführen.

```sh
QT_QPA_PLATFORM=offscreen python -m pytest -q -ra \
  tests/test_canonical_policy_architecture.py tests/test_random_policy_mirror_equivariance.py \
  tests/test_feature_symmetry.py tests/test_feature_mirror_properties.py \
  tests/test_m1_controller.py tests/test_m1_desktop.py
```

Die Tests prüfen unter anderem die exakte Anzeige bei allen vier Flagübergängen, die Äquivarianz der Zufallspolicy und die registrierten Feature-Transformationen. Die Symmetrieprüfung verwendet die Klassen des öffentlichen Feature-Registers. Die zwölf P-Features werden im Kleinversuch zur Zustandsraumanalyse gesondert geprüft. [Spiegelvertragstests](../../../tests/test_feature_symmetry.py) · [M1-Nachweise](../../demo/m1/nachweise.md#ak-01-bis-ak-17)
