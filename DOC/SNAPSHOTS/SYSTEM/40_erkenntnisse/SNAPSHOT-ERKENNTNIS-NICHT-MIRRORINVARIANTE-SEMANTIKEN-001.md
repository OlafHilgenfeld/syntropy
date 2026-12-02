ID: SNAPSHOT-ERKENNTNIS-NICHT-MIRRORINVARIANTE-SEMANTIKEN-001
Version: v1.0
Status: aktiv
Pfad: SNAPSHOTS/SYSTEM/40_erkenntnisse/
Datum: 2026-05-12
Kategorie: Erkenntnis

Bezug:
- [Kanonische Runtime](../10_architecture/SNAPSHOT-CANONICAL-SEMANTIC-RUNTIME-001.md)
- Historischer Bezug `SNAPSHOT-LEGACY-RAW-LOGGING-MIGRATION-001`
- Historischer Bezug `SNAPSHOT-ABSCHLUSS-FEATURE-MIGRATION-KANONISCHE-ARCHITEKTUR-001`

Kernaussage:
Nicht-mirrorinvariante Semantiken und gemischte canonical/raw-Wahrheiten sind architektonisch inkompatibel.

Präzisierung:
Nicht die Existenz einer nicht-mirrorinvarianten Metrik allein erzwingt canonical state als einzige Wahrheit.
Der Konflikt entsteht erst dann, wenn dieselbe Feature-ID oder dieselbe Runtime-Bedeutung gleichzeitig auf zwei unterschiedlichen Orientierungen ausgewertet wird.

Problem:
Wenn gilt:

f(mirror(state)) != f(state)

dann können canonical state und raw/real state für dieselbe semantische Aussage unterschiedliche Werte liefern.

Beispiel:
Für eine Ranginversionsdistanz gilt bei n Tokens:

inv(reverse(seq)) = n * (n - 1) / 2 - inv(seq)

Damit kann ein canonical perfekter Zustand im raw/display state maximal invertiert erscheinen.

Konsequenz:
Eine Architektur, in der:
- Policies canonical bewerten
- Runner raw terminiert
- Logging raw Featurewerte speichert
- Analyse dieselbe Feature-ID raw interpretiert

erzeugt keine bloße Darstellungsdifferenz, sondern zwei konkurrierende semantische Wahrheiten.

Betroffene Semantikklassen:
- Ranginversionsmetriken
- gerichtete Ordnungsrelationen
- links/rechts-sensitive Zielzustände
- orientierungssensitive Scores
- antisymmetrische Features
- alle Features mit f(mirror(state)) != f(state)

Erkenntnis:
Sobald solche Semantiken im System relevant sind, muss eindeutig festgelegt werden, welche Orientierung semantisch autoritativ ist.

Für SYNTROPY gilt nach der Canonical Semantic Migration:
- canonical state ist semantische Wahrheit
- raw/real/display state ist Projektion
- mirror_flag dient der Darstellungsrekonstruktion
- raw/display Werte dürfen nicht unter derselben Feature-ID als semantische Wahrheit auftreten

Abgrenzung:
Mirror-invariante Features können in beiden Orientierungen denselben Wert liefern.
Das macht eine hybride Architektur aber nur scheinbar ungefährlich, solange keine nicht-mirrorinvarianten Semantiken beteiligt sind.

Praktische Regel:
Featurewerte, Termination, Logging, Replay und Analyse müssen die gleiche semantische Orientierung verwenden.
Für SYNTROPY ist das canonical.

## Belege

[Feature-Register](../../../FEATURE_REGISTER.md) · [Spiegeltests und M1-Projektion](../../../portfolio/D-spiegelinvarianz/README.md)
