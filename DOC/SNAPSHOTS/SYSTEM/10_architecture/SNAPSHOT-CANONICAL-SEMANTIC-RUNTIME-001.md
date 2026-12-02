ID: SNAPSHOT-CANONICAL-SEMANTIC-RUNTIME-001
Version: v1.0
Status: aktiv
Pfad: SNAPSHOTS/SYSTEM/10_architecture/
Datum: 2026-05-12
Kategorie: Architektur

Bezug:
- Historischer Bezug `SNAPSHOT-MIGRATION-KANONISCHE-STATE-AUSWAHL-001`
- Historischer Bezug `SNAPSHOT-POLICY-INPUT-CONTRACT-001`
- Historischer Bezug `SNAPSHOT-ABSCHLUSS-FEATURE-MIGRATION-KANONISCHE-ARCHITEKTUR-001`

Zweck:
Dieser Snapshot definiert canonical state als einzige semantische Wahrheit des Systems.

Regel:
Ab dieser Version gelten:
- Runner
- Feature-Berechnung
- solved/perfect-Termination
- JSONL-Logging
- Replay
- FeatureDump
- Analyse
- Persistenz

semantisch ausschließlich auf canonical state.

state_real besitzt keine semantische Autorität mehr.

Definition:
canonical state:
- mathematischer Zustandsraum des Systems
- Grundlage aller Features und Distanzmetriken
- Grundlage aller Policy-Entscheidungen
- Grundlage aller solved/perfect-Bedingungen
- Grundlage aller Runtime- und Analyse-Semantik

real/display state:
- reine Darstellungsperspektive
- ausschließlich für menschenlesbare Darstellung
- rekonstruierbar aus:
  - canonical_state
  - mirror_flag

Konsequenzen:
- feature_values_before/after sind canonical.
- a_is_solved und a_is_perfect sind canonical.
- a_dist_to_perfect ist canonical.
- move in v2-Logs ist canonical.
- display_move ist ausschließlich Darstellungsprojektion.
- display_state besitzt keine Feature-Semantik.

Verboten:
- raw/display Featurewerte unter denselben Feature-IDs wie canonical Werte zu speichern.
- raw/display State für Termination zu verwenden.
- raw/display State als semantische Wahrheit zu behandeln.
- Vermischung von canonical und raw Semantik innerhalb derselben Featurepipeline.

Replay-Semantik:
Replay rekonstruiert canonical states als semantische Zustände.
Display/real wird ausschließlich projektiert.

Logging:
Ab log_format_version: 2 gilt:
- semantic_state = canonical
- feature_semantics = canonical

Legacy:
Ältere Logs:
- fehlende Version
- log_format_version: 1

gelten als:
- legacy_raw

und dürfen nicht still als canonical interpretiert werden.

Hinweis:
mirror_flag ist Teil der Darstellungsrekonstruktion, nicht Teil der semantischen Featuredefinition.

## Ausführbare Belege im Kandidaten

Der [Batch-Runner](../../../../core/batch_runner.py) und das
[Logschema](../../../../core/log_schema.py) zeigen den kanonischen Runtime-Pfad.
Die [Spiegelfallstudie](../../../portfolio/D-spiegelinvarianz/README.md) weist die Anzeigeprojektion und den
M1-Status mit Tests nach. Die Replay-Regeln beschreiben die historische
Runtime-Vereinbarung. Der M1-Einstieg umfasst Quellstart und Live-Partie.
