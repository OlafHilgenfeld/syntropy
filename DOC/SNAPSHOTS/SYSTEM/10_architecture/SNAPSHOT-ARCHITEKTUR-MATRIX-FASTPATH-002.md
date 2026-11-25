ID: SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-002
Version: v1.0
Status: aktiv
Pfad: SNAPSHOTS/SYSTEM/10_architecture/
Datum: 2026-04-29
Kategorie: Architektur
Bezug:
- Historischer Bezug `SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-001`
- Historischer Bezug `SNAPSHOT-CODEX-TASK-AUTO-001`

Zweck:
Dieser Snapshot fixiert den aktuellen Architekturstand nach der erfolgreichen FastPath-Migration für Policies.

Kernentscheidung:
Der FastPath ist die bevorzugte zukünftige Policy-Grundlage.
Der SlowPath bleibt vorerst als Legacy-Referenz und Diagnosebasis erhalten.

Verbindlicher Architekturstand:
- Es gibt einen gemeinsamen FastPath-Unterbau für:
  - Move-Basis
  - Metadata
  - Reindexing
  - Next-State-Matrix
- Policy-spezifische Auswahl bleibt strikt getrennt.
- Keine Policy-Semantik darf in den gemeinsamen FastPath-Kern wandern.
- FastPath darf nur exakt beschleunigen, nicht approximieren.

n_cards-Regel:
- Die FastPath-Basis wird pro Tokenanzahl erzeugt oder gewählt.
- Verbindliche Quelle im Phase-1-Analysepfad ist spec.config["cards"].
- Es gibt keine stille 32er-Annahme mehr.
- Ungültige oder unklare Tokenanzahl führt zu explizitem Fehler.
- FastPath-Basisdaten dürfen lazy/cache-basiert pro n_cards bereitgestellt werden.

Move-Identität:
- Semantische Move-ID ist state-lokal:
  (src_idx, dst_idx, length)
- Diese ID darf nicht als globale Move-ID über verschiedene States interpretiert werden.
- raw_row_indices sind nur technische Zeilenreferenzen.
- Kandidatenidentität wird über Triplets gegen legal_moves() geprüft.

final_selection_set:
- final_selection_set ist die zentrale Semantik-Invariante für Policy-Auswahl.
- Zufall darf nur innerhalb des final_selection_set wirken.
- Alt/FastPath müssen nicht denselben zufälligen Einzelmove wählen.
- Alt/FastPath müssen aber dieselbe finale Auswahlgruppe bilden.

Policy-Regeln:
- RandomPolicy:
  - final_selection_set = alle echten legalen Moves.
  - Auswahl muss uniform über echte Moves sein.
  - Kein Alt/FastPath-Seed-Move-Match als Korrektheitskriterium.
- greedy_disorder:
  - Ist-Semantik bleibt verbindlich.
  - final_selection_set = alle Moves mit lexikografisch minimalem (dist_to_perfect, disorder_score).
- greedy_effort:
  - final_selection_set = alle Moves nach minimalem dist_to_perfect und minimalem effort.

Test-/Gate-Status:
- Move-Basis gegen legal_moves geprüft.
- Metadata/Reindexing policy-neutral geprüft.
- Next-State-Matrix gegen apply_block_move geprüft.
- RandomPolicy-FastPath geprüft.
- greedy_disorder-FastPath geprüft.
- greedy_effort_numpy weiterhin grün.
- n_cards-Generalisation für mindestens 3, 10 und 32 abgesichert.
- Vollständige Testsuite mit pytest -q -n auto grün.

SlowPath-Status:
- SlowPath-Policies bleiben als Legacy-Referenz erhalten.
- SlowPath wird nicht gelöscht.
- Defaults werden nicht ohne gesonderte Entscheidung geändert.
- Weitere Migrationen müssen Alt/FastPath-Vergleiche ermöglichen.

Offene Folgearbeit:
- Ad-hoc-Gate-Checks dauerhaft als pytest-Regression absichern, falls noch nicht vollständig geschehen.
- Benchmarks für mehrere n_cards, Policies und Worker-Modi ergänzen.
- Spätere SlowPath-Entfernung nur nach gesonderter Architekturentscheidung.

Arbeitsregel:
Jede neue FastPath-Policy muss mindestens prüfen:
- Kandidatenmenge identisch
- keine Duplikate
- deterministische Move-Basis
- final_selection_set korrekt
- Zufallsanteil uniform innerhalb final_selection_set
- Canonical/Mirror-Verhalten stabil
- keine Approximation

## Portfolio-Nachweis

Die [FastPath-Fallstudie](../../../portfolio/D-optimierung/README.md) führt die Tests für Zugbasis,
Nachfolgezustände, Endauswahl, Gleichverteilung und gespiegelte Koordinaten auf.
