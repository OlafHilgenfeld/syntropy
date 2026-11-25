# C · Spiegelinvarianz

**Frage.** Welche Ergebnisse bleiben bei Umkehrung der Kartenfolge gleich, und wie transformieren sich Züge und Features?

**Vertrag.** Spiegelung kehrt die Reihenfolge um. Für einen Block der Länge `L` in einer Reihe der Länge `n` gilt für Quellindex und Einfügeindex der Restfolge jeweils `i → n - L - i`. Gespiegelte Eingaben haben denselben kanonischen Zustand. M1 führt das Mirror-Flag per XOR fort und rekonstruiert daraus die sichtbare Reihenfolge. Gespiegelte Partien mit korrespondierenden Zügen erhalten denselben Lösungsstatus. [Kanonischer Runtime-Vertrag](../../SNAPSHOTS/SYSTEM/10_architecture/SNAPSHOT-CANONICAL-SEMANTIC-RUNTIME-001.md)

**Ergebnis und Grenze.** Der Vertrag umfasst je nach Feature Invarianz, Vorzeichenwechsel oder eine Umkehrung von Reihenfolgen mit oder ohne Vorzeichenwechsel. Beispielsweise wechselt `m_net_displacement` das Vorzeichen. Für `internal_only` enthält die Registry keine öffentliche Spiegelzusage. Eine spätere Bewertung benötigt einen eigenen Vertrag. [Kleines ausführbares Zugbeispiel und Tests](belege.md) · [Orientierungsabhängige Semantik](../../SNAPSHOTS/SYSTEM/40_erkenntnisse/SNAPSHOT-ERKENNTNIS-NICHT-MIRRORINVARIANTE-SEMANTIKEN-001.md)
