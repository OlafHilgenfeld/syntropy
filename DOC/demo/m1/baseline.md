# SYNTROPY – Meilenstein 1: konsolidierte Anforderungsbaseline

**Stand:** 23.11.2026  
**Status:** Fachlich freigegeben am 23.11.2026; redaktionell konsolidierte Fassung nach Vollständigkeitsprüfung  
**Fassung** · Redaktioneller Auszug der fachlich freigegebenen M1-Baseline. Details zum Nachweis stehen in der [M1-Nachweisen](nachweise.md).
**Abgrenzung:** M1 ist ein eigenständig spielbarer technischer Entwicklungsmeilenstein mit Desktop-GUI, **nicht** das Produkt-MVP.

## 1. Ziel und Umfang

Ein Spieler kann eine zufällig erzeugte, ungelöste Anordnung von zehn unterschiedlichen Karten mittels Verschiebung einzelner Karten oder zusammenhängender Blöcke in eine gültige Sortierung überführen. Die Anwendung zeigt den Zugzähler und erkennt `SOLVED` und `PERFECT` korrekt. Die visuelle Reihenfolge der Karten bleibt unabhängig von einer möglichen internen Kanonisierung stabil.

**In M1 enthalten:** Desktop-GUI und Mausbedienung, zufälliger Spielstart, Blockauswahl, Drag-and-drop, gültige und ungültige Moves, Zugzähler, automatischer Spielabschluss, Spiegelinvarianz der fachlichen Lösungserkennung sowie die festgelegte abstrakte Kartendarstellung.

**Nicht in M1:** numerischer Score und Feature-Bewertung, gespeicherte Partien und Replay, Undo, Zug-/Zeitlimit, Online-Funktionen, Multiplayer, Ranglisten, Touch-/Mobilbedienung, technische Scoring-Schnittstelle, endgültige Produktplattform.

## 2. Fachliches Karten- und Regelmodell

**Kartensatz:** 32 eindeutige Karten: jede Kombination aus den Farben Rot, Orange, Grün, Blau und den numerischen Werten 1 bis 8. Je Partie werden **zehn unterschiedliche Karten ohne Zurücklegen** zufällig gezogen und anschließend zufällig angeordnet. Die Farbverteilung ist nicht eingeschränkt; Farben können fehlen. Die Ausgangsanordnung darf weder `SOLVED` noch `PERFECT` erfüllen.

**Block:** Jede nichtleere zusammenhängende Teilfolge, einschließlich einer einzelnen Karte.

**Move:** Ein gewählter Block wird aus der Hand herausgenommen und an einer anderen Einfügestelle wieder eingesetzt. Die interne Reihenfolge des Blocks wird nicht verändert. Eine Operation, nach der die Kartenfolge identisch bleibt, ist **kein gültiger Move**. Es gibt kein Zuglimit.

**SOLVED:** Jede vorkommende Farbe bildet genau einen zusammenhängenden Block. Die Werte innerhalb jedes Farbblocks sind strikt auf- oder absteigend sortiert; unterschiedliche Farbblöcke dürfen unterschiedliche Sortierrichtungen haben. Die Reihenfolge der Farbblöcke ist beliebig.

**PERFECT:** Zusätzlich zu `SOLVED` sind alle Farbblöcke in einer gemeinsamen Richtung sortiert und die vorkommenden Farben stehen in der dazugehörigen Reihenfolge: aufsteigend Rot → Orange → Grün → Blau oder absteigend Blau → Grün → Orange → Rot. Fehlende Farben werden übersprungen. Ein Farbblock aus einer einzigen Karte gilt für beide Richtungen als passend. `PERFECT` ist ein Spezialfall von `SOLVED` und hat bei der Statusanzeige Vorrang.

**Spiegelinvarianz:** Wird die gesamte Kartenfolge gespiegelt und werden die Moves entsprechend gespiegelt, muss die fachliche Klassifikation `SOLVED`/`PERFECT` gleich bleiben. Die GUI darf eine vom Spieler erzeugte Kartenfolge nicht aufgrund interner Kanonisierung eigenmächtig spiegeln. Eine Score-Invarianz ist als zukünftige Produktanforderung bekannt, jedoch nicht Gegenstand von M1.

### 2.1 Abstrakte Kartendarstellung (verbindlich für M1)

Die Darstellung verwendet **keine klassischen Spielkartensymbole**. Jede Karte erscheint als farbiges Rechteck mit einer einzigen großen, mittig angeordneten grauweißen Ziffer für ihren numerischen Kartenwert `1` bis `8`. Die Farbe wird ausschließlich über die Hintergrundfarbe dargestellt.

| Farb-ID | Sichtbare Farbe | Hintergrund RGB | Ziffer RGB |
| ---: | --- | --- | --- |
| `0` | Rot | `(88, 0, 0)` | `(243, 243, 243)` |
| `1` | Orange | `(128, 108, 0)` | `(245, 245, 245)` |
| `2` | Grün | `(0, 108, 88)` | `(241, 241, 241)` |
| `3` | Blau | `(0, 0, 128)` | `(242, 242, 242)` |

**Zifferngröße:** Die **sichtbare Höhe der Ziffer** beträgt **60 % der Kartenhöhe**. Die Ziffer ist horizontal und vertikal mittig platziert. Das Maß bezeichnet die tatsächlich sichtbare Zeichenhöhe, nicht pauschal einen CSS-`font-size`-Wert.

**Noch nicht festgelegt:** konkrete Schriftfamilie, Kartenabmessungen, Seitenverhältnis und Abstände. Für die Prüfung gelten die numerischen Vorgaben dieses Abschnitts.

## 3. Funktionale Anforderungen

| ID     | Anforderung                                                                                                                                                                                                                          | Priorität M1 |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------ |
| M1-F01 | Neue Partie mit genau zehn unterschiedlichen zufällig gezogenen Karten aus dem 32-Karten-Satz starten; nur ungelöste Ausgangsanordnungen zulassen.                                                                                   | Must         |
| M1-F02 | Kartenfolge und sichtbaren Zugzähler (Startwert 0) anzeigen.                                                                                                                                                                         | Must         |
| M1-F03 | Eine einzelne Karte durch Click & Drag verschieben, wenn keine passende Blockauswahl besteht.                                                                                                                                        | Must         |
| M1-F04 | Einen zusammenhängenden Block durch horizontales Aufziehen eines Auswahlrechtecks **oberhalb** der Kartenreihe markieren; Start am linken oder rechten Rand der beabsichtigten Auswahl; vertikale Rechteckausdehnung ohne Bedeutung. | Must         |
| M1-F05 | Click & Drag auf einer ausgewählten Karte verschiebt die gesamte Auswahl; Click & Drag auf einer Karte außerhalb der Auswahl hebt die alte Auswahl auf und verschiebt sofort nur diese Karte.                                        | Must         |
| M1-F06 | Während eines Drag-Vorgangs ausschließlich die mögliche Einfügeposition mittels senkrechter Markierung zwischen Karten bzw. am Anfang oder Ende der Reihe zeigen. Keine laufende Umordnung.                                          | Must         |
| M1-F07 | Bei gültigem Ablegen Block an der markierten Stelle einsetzen, Reihenfolge im Block wahren, Zugzähler exakt um 1 erhöhen und Auswahl aufheben.                                                                                       | Must         |
| M1-F08 | Bei Ablegen außerhalb eines gültigen Bereichs, ungültiger Einfügestelle oder wirkungslosem Move Kartenfolge und Zugzähler unverändert lassen; nach abgebrochenem Drag bleibt eine zuvor bestehende Blockauswahl erhalten.            | Must         |
| M1-F09 | Klick auf freie Fläche außerhalb von Karten und Auswahlbereich hebt die Blockauswahl ohne Move auf.                                                                                                                                  | Must         |
| M1-F10 | Nach jedem gültigen Move `SOLVED`/`PERFECT` prüfen; bei Treffer Partie automatisch beenden, `PERFECT` sonst `SOLVED` anzeigen und weitere Moves sperren.                                                                             | Must         |
| M1-F11 | „Neues Spiel“ erzeugt jederzeit eine neue ungelöste Zufallsanordnung und setzt den Zugzähler auf 0.                                                                                                                                  | Must         |
| M1-F12 | Vom Spieler erreichte Kartenreihenfolge auf der Oberfläche darstellen, unabhängig von der internen Repräsentation.                                                                                                                   | Must         |
| M1-F13 | Karten als einfarbige Rechtecke mit mittig gesetztem großem numerischem Kartenwert (1–8) und ohne klassische Kartensymbole gemäß Abschnitt 2.1 darstellen. Die sichtbare Ziffernhöhe beträgt 60 % der Kartenhöhe.                    | Must         |
| M1-Q01 | Sortiermechanik und Lösungserkennung sollen unabhängig von einem späteren Bewertungssystem bleiben. In M1 wird noch keine Bewertungsschnittstelle verlangt.                                                                          | Should       |

## 4. Haupt-Use-Case UC-01 – Eine Kartenfolge sortieren

**Akteur:** Spieler am Desktop mit Maus.  
**Vorbedingungen:** Anwendung gestartet; neue ungelöste Partie mit zehn Karten und Zugzähler 0.

1. Der Spieler betrachtet die Kartenfolge.
2. Er bewegt eine Einzelkarte durch direkten Click & Drag oder markiert zunächst einen zusammenhängenden Block über das Auswahlrechteck oberhalb der Reihe.
3. Er beginnt einen Drag-Vorgang auf der Karte bzw. innerhalb des ausgewählten Blocks.
4. Die mögliche Einfügestelle wird während des Ziehens markiert; Karten selbst bleiben bis zum Ablegen unverändert.
5. Bei gültigem Ablegen wird genau ein Move ausgeführt und der Zugzähler erhöht.
6. Nach jedem Move prüft das System die Lösungsbedingungen.
7. Solange nicht gelöst, kann der Spieler weiterziehen. Bei `SOLVED` oder `PERFECT` endet die Partie und der Status erscheint.

**Alternativfälle:** Abbruch außerhalb des gültigen Ablagebereichs; No-op; ungültige Einfügestelle; Auswahl aufheben; Auswahlwechsel auf Einzelkarte; Neues Spiel während laufender oder abgeschlossener Partie.

## 5. Akzeptanzkriterien zur fachlichen Abnahme

Die zuvor vorläufig übernommenen **AK-01 bis AK-09** werden durch die fachlichen Entscheidungen wie folgt konkretisiert:

| ID    | Prüfkriterium                                                                                                                                                            |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| AK-01 | Jede neue Partie besitzt genau zehn **verschiedene** Karten aus 32 möglichen; Farben dürfen fehlen; die Ausgangsanordnung ist nicht `SOLVED`; der Zugzähler steht auf 0. |
| AK-02 | Ein gültiger Move nimmt genau einen zusammenhängenden Block heraus und fügt ihn unter unveränderter interner Reihenfolge an einer anderen Position ein.                  |
| AK-03 | No-op, ungültige Einfügestelle und Abbruch verändern Kartenfolge und Zugzähler nicht.                                                                                    |
| AK-04 | Jeder gültig ausgeführte Move erhöht den Zähler genau einmal um 1.                                                                                                       |
| AK-05 | Die angezeigte Kartenfolge entspricht nach jedem Move exakt der vom Spieler erzeugten Folge; es erfolgt keine unerwartete Spiegelung.                                    |
| AK-06 | Beim erstmaligen Erreichen von `SOLVED` endet die Partie automatisch; weitere Moves bleiben wirkungslos.                                                                 |
| AK-07 | Erfüllt die Folge auch `PERFECT`, wird vorrangig `PERFECT` statt `SOLVED` angezeigt.                                                                                     |
| AK-08 | Eine vollständige Spiegelung der Kartenfolge mit korrespondierend gespiegelten Moves erhält die Klassifikation des resultierenden Spielzustands.                         |
| AK-09 | „Neues Spiel“ setzt den Zähler zurück und startet mit einer neu erzeugten ungelösten Zufallsanordnung.                                                                   |

**Ergänzende GUI-Abnahmekriterien (aus den fachlichen Entscheidungen):**

| ID    | Prüfkriterium                                                                                                                                                                       |
| ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| AK-10 | Horizontales Ziehen oberhalb der Kartenreihe markiert genau einen zusammenhängenden Block; Richtung links/rechts ist unerheblich; vertikale Ausdehnung verändert die Auswahl nicht. |
| AK-11 | Drag auf ausgewählter Karte bewegt den gewählten Block; Drag auf nicht ausgewählter Karte beginnt sofort die Einzelkartenbewegung und verwirft die frühere Auswahl.                 |
| AK-12 | Während des Drags wird eine Einfügemarkierung dargestellt, auch vor der ersten/nach der letzten Karte; vor dem Ablegen erfolgt keine visuelle Umordnung.                            |
| AK-13 | Nach gültigem Move ist die Blockauswahl gelöscht; nach abgebrochenem Move bleibt eine bestehende Blockauswahl erhalten.                                                             |
| AK-14 | Ein Klick in die freie Fläche hebt eine Auswahl auf, ohne den Spielzustand zu ändern.                                                                                               |
| AK-15 | Fehlende Farben und richtungsneutrale Einzelfarbblöcke werden bei der `PERFECT`-Erkennung wie fachlich festgelegt behandelt.                                                        |
| AK-16 | Bei allen vier Farb-IDs entsprechen Kartenhintergrund und Ziffernfarbe den RGB-Werten aus Abschnitt 2.1; klassische Farbsymbole fehlen.                                             |
| AK-17 | Die Ziffer ist innerhalb der Kartenfläche zentriert und ihre sichtbare Höhe beträgt 60 % der Kartenhöhe (mit angemessener Toleranz für antialiasingbedingte Pixelränder).           |

## 6. Gezielte Grenzfälle

1. **Alle Karten ausgewählt:** Das Wiedereinfügen des vollständigen Blocks kann keine neue Kartenfolge erzeugen; kein gültiger Move.
2. **No-op an der ursprünglichen Position:** Kein Zähleranstieg; keine Veränderung.
3. **Drag-Abbruch:** Loslassen außerhalb eines gültigen Drop-Bereichs; Zustand unverändert; vorhandene Auswahl bleibt.
4. **Zug löst `PERFECT` aus:** Anzeige `PERFECT`, Partie beendet, jeder weitere Drag gesperrt.
5. **Fehlende Farben:** `PERFECT` kann auch ohne alle vier Farben eintreten, sofern die vorhandenen Farbblöcke die Regel erfüllen.
6. **Einzelkartenfarbblock:** Für die gemeinsame Richtung neutral.
7. **Spiegelpaar:** Gespiegelte Folgen mit gespiegelten Zügen erzielen denselben Lösungsstatus.
8. **Neustart während Drag:** Der Drag darf keine Änderung an der neu erzeugten Partie bewirken (technische Behandlung in Phase 4 genauer festzulegen).

## 7. Restpunkte für Phase 4 oder frühen GUI-Prototyp

Diese Punkte begründen **keine weitere große fachliche Interviewrunde**:

- **R1 – Mausgeometrie:** Exakte Schwellen und Randbedingungen für Auswahlrechteck, Karte-zu-Auswahl-Zuordnung, gültigen Drop-Bereich und Einfügemarkierung in einem Interaktionsprototyp festlegen und testen.
- **R2 – Zustandserhaltung:** Bei No-op / ungültigem Drop mit bestehender Auswahl ist das Beibehalten der Auswahl bei Abbruch klar; für jede denkbare ungültige Mausaktion sollte das konsistent operationalisiert werden.
- **R3 – Zufallsprüfung:** Der Begriff „zufällig“ verlangt aktuell **keinen** gesonderten statistischen Uniformitätsnachweis; deterministische Testfälle mit kontrollierbarem Zufalls-Seed sollten im technischen Testentwurf vorgesehen werden.
- **R4 – Technologiewahl:** GUI-Framework, Verpackung, Testautomatisierung und CI gehören in den technischen Entwurf.
- **R5 – Anzeige:** Die Kartengrundgestaltung einschließlich RGB, Ziffernposition und relativer Ziffernhöhe ist verbindlich spezifiziert. Noch offen: Kartenabmessungen/-seitenverhältnis, Abstände, konkrete Schriftart, Blockmarkierung und Ergebnisanzeige; früh anhand eines Prototyps validieren. Die technische Umsetzung muss die 60-%-Vorgabe an der sichtbaren Ziffernhöhe und nicht bloß an einer CSS-`font-size`-Angabe prüfen.

## 8. Freigabe- und Übergabevermerk

- Der fachliche Umfang und die Hauptinteraktionen sind für den Entwurf hinreichend abgegrenzt.
- **Fachliche Freigabe durch den Projektverantwortlichen am 23.11.2026.** Die Anforderungen und Akzeptanzkriterien bilden die verbindliche Ausgangsbasis für Phase 4; dies ist noch keine technische Implementierungsabnahme.
- Redaktionelle Korrekturen nach Freigabeprüfung: Kartenwertbereich in Abschnitt 2.1 auf `1` bis `8` korrigiert und Freigabestatus aktualisiert. Die Anzahl der Karten je Partie bleibt zehn.
