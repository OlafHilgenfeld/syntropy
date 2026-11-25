# Technische Nachweise zur M1-Demonstration

## AK-01 bis AK-17

Die Prüfungen vergleichen unter anderem die vollständige Anzeigefolge, den bestätigten Controllerstand und die gerenderten RGB- und Geometriewerte. [Fachliche Baseline](baseline.md#5-akzeptanzkriterien-zur-fachlichen-abnahme)

| AK | Automatisierter Nachweis |
| --- | --- |
| 01 | Zehn eindeutige Karten aus dem 32er-Deck, ungelöster Start, null Züge und zulässige fehlende Farben. [Startfälle](../../../tests/test_m1_controller.py#L35) · [Szenenprüfung](../../../tests/test_m1_desktop.py#L147) |
| 02 | Ein zusammenhängender Block bleibt intern geordnet. Die Tests enthalten Mehrkartenblöcke in beide Richtungen und die äußeren Lücken. [Drop](../../../tests/test_m1_desktop.py#L165) |
| 03 | No-op, innere Lücke, ganze Reihe und Abbruch lassen Zustand und Zähler unverändert. [Ungültige Drops](../../../tests/test_m1_desktop.py#L192) · [Controller-Ablehnung](../../../tests/test_m1_controller.py#L155) |
| 04 | Jeder bestätigte Zug erhöht Zähler und Revision genau einmal. [Drop](../../../tests/test_m1_desktop.py#L165) · [Doppelte Zustellung](../../../tests/test_m1_desktop.py#L332) |
| 05 | Zwei gespiegelte Zugfolgen prüfen alle vier Flagübergänge und die komplette Spielerfolge. [Controller](../../../tests/test_m1_controller.py#L97) · [Anzeige](../../../tests/test_m1_desktop.py#L260) |
| 06 | Der erste `SOLVED`-Zug beendet die Partie und sperrt weitere Kartengesten. [Endzustände](../../../tests/test_m1_desktop.py#L286) |
| 07 | Bei gleichzeitig erfüllten Bedingungen hat `PERFECT` Vorrang. [Statuspriorität](../../../tests/test_m1_controller.py#L171) |
| 08 | Gespiegelte Spiele mit korrespondierenden Zügen erreichen denselben Endstatus. [Spiegelpaare](../../../tests/test_m1_controller.py#L171) |
| 09 | Neustart erzeugt eine neue ungelöste Partie mit Zähler 0 und verwirft verspätete Drops. [Endzustände](../../../tests/test_m1_desktop.py#L286) · [Neustart im Drag](../../../tests/test_m1_desktop.py#L311) |
| 10 | Horizontaler Auswahlzug in beide Richtungen markiert den beabsichtigten Block, auch bei vertikaler Zeigerbewegung. [Auswahl und Ablage](../../../tests/test_m1_desktop.py#L165) |
| 11 | Drag auf einer markierten Karte übernimmt den Block. Drag auf einer anderen Karte übernimmt sofort die Einzelkarte. [Block](../../../tests/test_m1_desktop.py#L165) · [Einzelkarte](../../../tests/test_m1_desktop.py#L237) |
| 12 | Einfügelinie an inneren und äußeren Lücken. Kartenobjekte und Positionen bleiben bis zum Drop erhalten. [Markierung](../../../tests/test_m1_desktop.py#L165) |
| 13 | Bestätigter Drop löscht die Auswahl. Abgebrochener Block-Drag erhält sie. [Bestätigung](../../../tests/test_m1_desktop.py#L165) · [Abbruch](../../../tests/test_m1_desktop.py#L192) |
| 14 | Klick auf freie Fläche löscht die Auswahl ohne Zustandsänderung. [Freie Fläche](../../../tests/test_m1_desktop.py#L217) |
| 15 | `PERFECT` ist mit fehlender Farbe und richtungsneutralem Einzelfarbblock in beiden Orientierungen erreichbar. [Controller](../../../tests/test_m1_controller.py#L171) · [GUI](../../../tests/test_m1_desktop.py#L286) |
| 16 | Pixel der vier Hintergrund- und Ziffernfarben sowie genau ein Ziffernpfad je Karte. [Rendering](../../../tests/test_m1_desktop.py#L413) |
| 17 | Sichtbare Glyphenhöhe 60 % der Kartenhöhe mit ±2 px und Zentrierung mit ±1,5 px Testtoleranz. [Pixelmessung](../../../tests/test_m1_desktop.py#L413) |

## Abnahmestand

Die fachliche Baseline wurde am 23.11.2026 freigegeben. Die automatisierten Prüfungen decken den Controller und die Qt-Ansicht ab. Ein Protokoll zur manuellen Abnahme mit Maus, Trackpad, Loslassen jenseits der Fenstergrenze und verschiedenen Display-Skalierungen liegt für diese Fassung nicht vor. [Baseline-Freigabe](baseline.md#8-freigabe--und-übergabevermerk) · [ADR A03](../../SNAPSHOTS/SYSTEM/20_decisions/SNAPSHOT-M1-ADR-003.md)

## Reproduktion

Mit dem [Testprofil](../../../requirements-test.txt) aus dem Stammverzeichnis ausführen. Der zweite Aufruf benötigt eine grafische macOS-Sitzung.

```sh
QT_QPA_PLATFORM=offscreen python -m pytest -q -ra tests/test_m1_controller.py tests/test_m1_desktop.py
QT_QPA_PLATFORM=cocoa python -m pytest -q -ra tests/test_m1_desktop.py
```
