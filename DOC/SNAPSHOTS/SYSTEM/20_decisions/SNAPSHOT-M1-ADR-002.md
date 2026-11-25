ID: SNAPSHOT-M1-ADR-002
Version: v1.0
Status: aktiv
Datum: 2026-11-23

# ADR A02 · Kanonischer Zustand mit Mirror-Flag

**ADR-Status** ACCEPTED

## Kontext

Die Engine verwendet den kanonischen Zustand für fachliche Auswertung und Terminierung. M1 muss zugleich nach jedem Zug die exakte Spielerreihenfolge anzeigen. Die Bestandsprüfung weist eine sichtbare Spiegelung nach einem gültigen NiceGUI-Zug nach, weil der bestehende Adapter das Orientierungsflag verwirft. [Runtime-Vertrag](../10_architecture/SNAPSHOT-CANONICAL-SEMANTIC-RUNTIME-001.md) · [Spiegelinvarianz](../../../portfolio/C-spiegelinvarianz/README.md)

## Entscheidung

Ein kanonischer `GameState` und ein Controller-geführtes boolesches Mirror-Flag bilden die verbindliche Zustandsrepräsentation für die Orientierung. Aus ihnen wird die sichtbare Folge abgeleitet. Sichtbare Züge werden bei gesetztem Flag mit der vorhandenen Engine-Funktion in kanonische Koordinaten übersetzt. Nach Kanonisierung des mechanischen Nachfolgers gilt `f_neu = f ^ q`. Zustand und Flag werden gemeinsam übernommen.

## Begründung

Die Zugspiegelung kommutiert mit der Blockmechanik. Das Startflag rekonstruiert die gezogene Folge. Im weiteren Spiel erhält XOR genau die relative Orientierung über aufeinanderfolgende Kanonisierungen. Die Prüfung umfasst beide Startorientierungen, sämtliche 330 legalen Züge eines Zehn-Karten-Blatts je Orientierung und zwei gespiegelte Zugfolgen mit mehrfachen Flagwechseln. Die Lösungserkennung arbeitet dabei auf der kanonischen Folge. [Mechanik](../../../../core/mechanics.py#L20) · [Zugspiegelung](../../../../core/mirror.py#L35) · [Kanonisierung](../../../../core/policy_canonicalization.py#L16) · [M1-Spiegeltests](../../../../tests/test_m1_controller.py#L97)

## Verworfene Alternativen

- **Kanonische Folge direkt zeichnen.** Der Verlust der Ausgangsorientierung kann nach einem gültigen Zug die ganze sichtbare Reihe umkehren.
- **Sichtbaren Zustand als fachliche Autorität behandeln.** Eine rohe, absteigende perfekte Folge liefert im Bestand ohne Kanonisierung kein `PERFECT`.
- **Kanonische und sichtbare Folge unabhängig mutieren.** Zwei beschreibbare Reihenfolgen erzeugen ein zusätzliches Konsistenzproblem in Commit- und Abbruchpfaden. Das boolesche Flag reicht zur Projektion.

## Konsequenzen

Der Controller hält das Live-Flag über die gesamte Partie. Er nutzt `mirror_move()` für Eingabekoordinaten und `mirror_seq()` für die Ausgabe. Die GUI erhält ein unveränderliches Tupel in sichtbarer Reihenfolge. Die History-Metadaten beziehen sich auf einzelne Move-Eingänge. Tests vergleichen nach jedem Zug die gesamte Anzeige und decken alle vier Flagübergänge ab. [Integrationsvertrag](../10_architecture/SYNTROPY_M1_INTEGRATIONSVERTRAG.md#4-zustandsübergänge)
