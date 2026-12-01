# D · Spiegelinvarianz

Per Definition wird nicht zwischen perfekter Sortierung `P` und ihrem Spiegelbild `R` unterschieden. Folglich findet auch keine Unterscheidung zwischen jeder beliebigen Permutation von `P` und ihrem Spiegelbild statt. Zur garantierten Gleichbehandlung zweier solcher gespiegelter Zustände, werden beide Spiegelbilder intern in eine einzige ununterscheidbare Repräsentierung überführt.

- **Interne kanonische Repräsentierung als semantische Wahrheit**:
	- Die Kanonisierung vergleicht die Endkarten und kehrt den Zustand um, wenn die letzte Karte lexikografisch kleiner ist als die erste. Die kanonische Orientierung ist maßgeblich für Policies, Feature-Auswertung, Endzustandsprüfung und JSONL-Logs. [Kanonisierung](../../../core/policy_canonicalization.py) · [Runtime-Snapshot](../../SNAPSHOTS/SYSTEM/10_architecture/SNAPSHOT-CANONICAL-SEMANTIC-RUNTIME-001.md)

Die Darstellung des Zustandes nach außen hin soll jedoch weiterhin sämtliche Spiegelungen gleichsam ermöglichen. Diese Differenzierung wird durch ein `mirror_flag` erreicht.
- **RealState für die Darstellung**:
	- Die sichtbare Reihenfolge lässt sich aus kanonischer Folge und `mirror_flag` rekonstruieren. Das Flag spiegelt bei Bedarf die angezeigte Reihe sowie die Quell- und Zielindizes eines UI-Zugs. Wenn die anschließende Kanonisierung die Reihe erneut umdreht, wechselt das Flag per XOR. [Zugspiegelung](../../../core/mirror.py)


## Auswirkungen auf Features

**Frage:**
- Welche Auswirkungen hat die Spiegelung von Anordnung und Zügen auf Features?

**Vertrag:**
- Spiegelung kehrt die Reihenfolge der Karten um.
- Gespiegelte Reihenfolgen haben denselben kanonischen Zustand.
- Gespiegelte Hände mit korrespondierenden Zügen erhalten denselben Lösungsstatus. [Kanonischer Runtime-Vertrag](../../SNAPSHOTS/SYSTEM/10_architecture/SNAPSHOT-CANONICAL-SEMANTIC-RUNTIME-001.md)

**Ergebnis:**
- Der Vertrag umfasst je nach Feature Invarianz, Vorzeichenwechsel oder eine Umkehrung von Reihenfolgen mit oder ohne Vorzeichenwechsel. Beispielsweise wechselt `m_net_displacement` das Vorzeichen. [Orientierungsabhängige Semantik](../../SNAPSHOTS/SYSTEM/40_erkenntnisse/SNAPSHOT-ERKENNTNIS-NICHT-MIRRORINVARIANTE-SEMANTIKEN-001.md)
