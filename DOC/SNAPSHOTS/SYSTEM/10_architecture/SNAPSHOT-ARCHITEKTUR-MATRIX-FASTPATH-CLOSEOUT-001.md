ID: SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001
Version: v1.0
Status: aktiv
Pfad: SNAPSHOTS/SYSTEM/10_architecture/
Datum: 2026-04-30
Kategorie: Architektur
Bezug:
- Historischer Bezug `SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-001`
- Historischer Bezug `SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-002`
- Historischer Bezug `SNAPSHOT-CODEX-BESCHLEUNIGUNGSMODUS-002`

Zweck:
Dieser Snapshot schließt die Matrix-/FastPath-Migration nach Abschluss der Gates, Tests, Benchmarks und Snapshot-/Index-Pflege ab.

Abschlussstatus:
Die FastPath-Architektur ist stabil abgeschlossen.
Der gemeinsame FastPath-Unterbau ist produktiv nutzbar.
Der SlowPath bleibt als Legacy-Referenz und Diagnosebasis erhalten.

Verbindlicher Architekturstand:
- Gemeinsamer FastPath-Unterbau:
  - Move-Basis
  - Metadata
  - Reindexing
  - Next-State-Matrix
- Policy-spezifische Auswahl bleibt getrennt.
- Keine Policy-Semantik im gemeinsamen Kern.
- Keine Approximation innerhalb des FastPath-Kerns.
- Keine Default-Policy-Änderung.
- Keine SlowPath-Entfernung.

n_cards-Regel:
- Die FastPath-Basis wird pro Tokenanzahl gewählt oder lazy erzeugt.
- Verbindliche Quelle im Phase-1-Analysepfad ist spec.config["cards"].
- Keine stille 32er-Annahme.
- Ungültige oder unklare Kartenanzahl führt zu explizitem Fehler.
- Getestete Kartenanzahlen: 3, 10, 32.

Zentrale Semantik-Invariante:
final_selection_set ist die verbindliche Auswahl-Invariante.

Regeln:
- Zufall wirkt nur innerhalb des final_selection_set.
- Alt/FastPath müssen bei Zufall nicht denselben Einzelmove wählen.
- Alt/FastPath müssen dieselbe finale Auswahlgruppe bilden, solange eine Alt/FastPath-Migration geprüft wird.
- Neue FastPath-Policies definieren ihr final_selection_set direkt auf Basis des FastPath-Kerns.

Policy-Regeln:
- RandomPolicy:
  - final_selection_set = alle echten legalen Moves der FastPath-Move-Basis.
  - Auswahl uniform über echte Moves.
- greedy_disorder:
  - Ist-Semantik bleibt verbindlich.
  - final_selection_set = alle Moves mit lexikografisch minimalem (dist_to_perfect, disorder_score).
- greedy_effort:
  - final_selection_set = alle Moves nach minimalem dist_to_perfect und minimalem effort.

Move-Identität:
- Semantische Move-ID ist state-lokal:
  (src_idx, dst_idx, length)
- raw_row_indices sind nur technische Matrix-Zeilenreferenzen.
- Kandidatenidentität wird innerhalb des FastPath-Kerns über Triplets geführt.

Migrations-Gates:
- candidate_set == legal_moves() war ein Migrations-Gate.
- next_state == apply_block_move war ein Migrations-Gate.
- Diese Gates belegen die Äquivalenz zwischen SlowPath-Mechanik und FastPath-Kern.
- Sie sind nicht als Pflichtprüfung für jede neue FastPath-Policy zu verstehen.

Legacy-Orakel:
- legal_moves() bleibt Referenz-Orakel für:
  - Regression am FastPath-Kern
  - Diagnose
  - Migration bestehender SlowPath-Policies
  - tiefgreifende Umbauten an Move-Basis oder Mechanik
- apply_block_move bleibt Referenz-Orakel für:
  - Regression am FastPath-Next-State-Kern
  - Diagnose
  - Migration bestehender SlowPath-Policies
  - tiefgreifende Umbauten an Reindexing oder Mechanik

Validierter Teststand:
- pytest-Gates dauerhaft abgesichert.
- Move-Basis initial gegen legal_moves geprüft.
- Metadata/Reindexing policy-neutral geprüft.
- Next-State-Matrix initial gegen apply_block_move geprüft.
- final_selection_set-Gates geprüft.
- RandomPolicy-FastPath geprüft.
- greedy_disorder-FastPath geprüft.
- greedy_effort_numpy weiterhin grün.
- Vollständige Testsuite:
  pytest -q -n auto
  Ergebnis: grün.
- Snapshot-Index-Validierung:
  python tools/validate_snapshot_index.py
  Ergebnis: grün.

Closeout-Benchmark:
Quelle der folgenden historischen Messwerte ist der Closeout-Lauf. Der Kandidat enthält die zusammengefasste Messung und die semantischen Regressionstests.

Benchmark-Setup:
- Policies:
  - random
  - greedy_disorder_numpy
  - greedy_effort_numpy
- Worker:
  - 1
  - 4
- Kartenanzahlen:
  - 3
  - 10
  - 32

Seed-/Step-Setup:
- cards=3:
  - 40 Seeds
  - max_steps=12
- cards=10:
  - 40 Seeds
  - max_steps=12
- cards=32:
  - 8 Seeds
  - max_steps=6

Gemessene Laufzeiten:
- cards=3:
  - worker=1: 1.750s
  - worker=4: 1.618s
  - Effekt worker=4: ca. 8.2% schneller
- cards=10:
  - worker=1: 6.474s
  - worker=4: 6.498s
  - Effekt worker=4: ca. 0.4% langsamer
- cards=32:
  - worker=1: 43.309s
  - worker=4: 43.506s
  - Effekt worker=4: ca. 0.5% langsamer

Gesamtlaufzeit über alle sechs Messpunkte:
- ca. 103.15s

Benchmark-Einordnung:
- Der Benchmark ist ein Closeout-Benchmark.
- Er validiert strukturelle Nutzbarkeit und Regressionstauglichkeit.
- Er ist keine finale Performance-Optimierungsstudie.
- Worker-Vorteil ist in diesem Setup nur bei kleinen Kartenanzahlen sichtbar.
- Ab cards=10 zeigt dieses Setup keinen Vorteil durch 4 Worker.
- cards=32 ist deutlich teurer; 4 Worker waren hier nicht schneller als 1.
- Die cards=32-Konfiguration ist bewusst reduziert und dient der strukturellen Validierung.

Bewertung:
Die FastPath-Migration ist erfolgreich abgeschlossen.
Die Architektur ist ausreichend abgesichert, um weitere Policy- und Scoring-Arbeit darauf aufzubauen.
Weitere Performance-Arbeit soll separat erfolgen und darf nicht mit Architekturabschluss vermischt werden.

Offene Folgearbeit:
- Zentrale Auswahlfunktion für uniformen Zufall prüfen oder einführen:
  - uniform_choose(final_selection_set, rng)
  - keine policy-eigene RNG-/Tie-Break-Logik ohne begründete Ausnahme
- Policy-spezifische FastPath-Tests auf die richtige Ebene beschränken:
  - Score-Bildung
  - Filterlogik
  - final_selection_set
  - Übergabe an zentrale Auswahlfunktion
- Bestehende Migrations-Gates als Kern-Regression erhalten, aber nicht jeder neuen Policy auferlegen:
  - legal_moves() nur bei Kernänderung, Diagnose oder Migration verwenden
  - apply_block_move nur bei Kernänderung, Diagnose oder Migration verwenden
- Erweiterte Performance-Benchmarks mit größerem Seed-Set ergänzen.
- Untersuchen, warum 4 Worker ab cards=10 keinen Vorteil bringen.
- Weitere FastPath-Policies auf Basis des gemeinsamen Unterbaus migrieren.
- Spätere Entscheidung, ob und wann SlowPath entfernt oder vollständig archiviert wird.

Arbeitsregel:
Neue FastPath-Policies müssen klar zwischen Kern, Auswahlkomponente und Policy-Semantik trennen.

1. Neue Policy darf nicht neu beweisen:
   - candidate_set == legal_moves()
   - next_state == apply_block_move()
   Diese Prüfungen gehören zu Migration, Diagnose oder Kern-Regression.

2. Neue Policy muss verwenden:
   - zentrale FastPath-Move-Basis
   - zentrale FastPath-Metadata
   - zentrale FastPath-Next-State-Matrix, falls Next States benötigt werden
   - zentrale Auswahlfunktion für uniformen Zufall, sobald vorhanden

3. Neue Policy muss prüfen:
   - eigene Score-/Filterlogik
   - eigenes final_selection_set
   - keine Approximation der eigenen Referenzsemantik
   - Übergabe genau dieses final_selection_set an die Auswahlfunktion

4. Gemeinsamer FastPath-Kern verantwortet:
   - legale Kandidatenwelt
   - state-lokale Move-ID
   - Duplikatfreiheit
   - deterministische Move-Basis
   - raw_row_indices als technische Referenz
   - Reindexing
   - Next-State-Matrix
   - n_cards-Auswahl aus Konfiguration

5. Zentrale Auswahl-/RNG-Komponente verantwortet:
   - uniformer Zufall über übergebene echte Moves
   - keine Bucket-/Index-Verzerrung
   - reproduzierbares Verhalten innerhalb desselben Pfads

6. Approximation bedeutet:
   - Abweichung von FastPath-Kernmechanik
   - Abweichung von policy-spezifischer Referenzsemantik
   - Abweichung des final_selection_set
   - Verzerrung der Auswahlverteilung

Abschlussregel:
Dieser Snapshot ersetzt nicht die Architektur-Snapshots 001 und 002.
Er dokumentiert den abgeschlossenen Arbeitsblock, die Benchmark-Einordnung und die finalen Arbeitsregeln für weitere FastPath-Policies.

## Portfolio-Nachweis

Die [FastPath-Fallstudie](../../../portfolio/D-optimierung/README.md) führt die Tests für Zugbasis,
Nachfolgezustände, Endauswahl, Gleichverteilung und gespiegelte Koordinaten auf.
