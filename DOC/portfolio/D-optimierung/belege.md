# Referenzparität prüfen

Mit dem [Testprofil](../../../requirements-test.txt) aus dem Stammverzeichnis ausführen.

```sh
python -m pytest -q -ra tests/test_fastpath_move_basis_n_cards.py \
  tests/test_fastpath_random_and_greedy_disorder.py tests/test_greedy_effort_numpy_policy.py \
  tests/test_tiebreak_move_uniform_probability.py
```

Die Zugbasis-Prüfungen vergleichen Reihenfolge und Nachfolgezustände für 3, 10 und 32 Karten. Der GreedyDisorder-Vergleich deckt 120 Seeds mit zehn Karten ab. Ein Tie-Break-Test zieht 20.000-mal aus zehn Zügen in Gruppen der Größen eins und neun und prüft Frequenzen pro Zug mit festgelegten Toleranzbändern. Die Tests messen Semantik. Der historische Closeout enthält separat Laufzeitmessungen für einen festgelegten Policy-Mix und definierte Worker-Zahlen. [Zugbasis](../../../tests/test_fastpath_move_basis_n_cards.py) · [Auswahlparität](../../../tests/test_fastpath_random_and_greedy_disorder.py#L131) · [Tie-Break](../../../tests/test_tiebreak_move_uniform_probability.py#L41) · [Historischer Closeout](../../SNAPSHOTS/SYSTEM/10_architecture/SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001.md)
