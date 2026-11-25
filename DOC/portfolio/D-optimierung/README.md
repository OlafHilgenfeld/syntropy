# D · Semantikerhaltende Optimierung

**Frage.** Wie lassen sich legale Kandidatenzüge gemeinsam auswerten und gegen die Referenz prüfen?

**Vorgehen.** Der Referenzpfad bewertet Nachfolger einzeln. Der NumPy-Pfad stellt jeden legalen Zug als Matrixzeile mit seinem Nachfolger in der festgelegten Reihenfolge bereit. Bei GreedyDisorder entscheidet dieselbe lexikografische Endauswahl. Im Gleichstand liegen die Wahrscheinlichkeiten auf Ebene der einzelnen Züge. [Move-Basis](../../../policies/fast_numpy/move_basis.py) · [FastPath-Architektur](../../SNAPSHOTS/SYSTEM/10_architecture/SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-002.md)

**Ergebnis und Grenze.** Tests vergleichen Zugbasis, Kandidaten und Auswahl mit dem Referenzpfad. Die Belege gelten für die geprüften Policies und Eingaben. [Reproduzierbare Referenzvergleiche](belege.md)
