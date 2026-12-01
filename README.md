# SYNTROPY

SYNTROPY ist ein Forschungs- und Softwareentwicklungsprojekt über das Sortieren von Spielkarten. Dieses Portfolio dokumentiert ausführbare Experimente, Softwareentscheidungen und die Zusammenarbeit mit KI-Assistenten.

> **[▶ M1 im Browser spielen](https://olafhilgenfeld.github.io/syntropy/)** · verfügbar nach Freigabe und Veröffentlichung über GitHub Pages

## Geschichte und Ausgangslage

Beim Sortieren von Spielkarten vor Beginn einer Skatrunde trat die Frage auf, wieviele Züge dafür maximal gebraucht werden. Ein Zug beschreibt dabei das Umstecken einer Karte oder auch mehrerer nebeneinander liegender Karten innerhalb der 10 Karten der Hand.
Das angestrebte Sortierergebnis ist wie folgt definiert:
- die Karten bilden genau ein Cluster pro Farbe
- innerhalb dieser Cluster sind die Karten nach Wert sortiert
- die Sortierrichtungen innerhalb aller Cluster sind gleich (entweder alle auf- oder alle absteigend)
- die Sortierrichtung der Cluster nach Farbwert gleicht der inneren Sortierrichtung der Cluster nach Kartenwert

Beispiel: ♦7, ♦8, ♦10, ♥9, ♥10, ♤8, ♤D, ♤K, ♤A, ♧A

Aus den Bedingungen folgt, dass eine perfekte Sortierung nicht von ihrem Spiegelbild unterschieden wird. Beide Anordnungen sind gleichwertig.

♧A, ♤A, ♤K, ♤D, ♤8, ♥10, ♥9, ♦10, ♦8, ♦7 ist also ebenfalls perfekt sortiert


## Forschungsfragen

1. Wie viele Blockzüge sind mindestens erforderlich, um eine Kartenpermutation in einen definierten Zielzustand zu überführen, und welche Strukturen ergeben sich im Zustandsraum?
2. Lassen sich unterschiedliche Arten von Lösungswegen durch die Gewichtung mehrerer Klassen von Merkmalen, so bewerten dass sie statistisch äquivalent sind?

Breitensuche liefert exakte Distanzen in den untersuchten Permutationsgraphen. Merkmalsmessungen unterscheiden Lösungswege mit demselben Endzustand. Die Frage nach statistisch gleichwertiger Bewertung bleibt offen. Tests belegen den dokumentierten Spiegelvertrag und die Referenzparität ausgewählter Optimierungen.

[![Sechs Kartenpermutationen mit zwölf legalen Verbindungen, BFS-Distanzpaaren und Adjazenzmatrix](DOC/portfolio/A-zustandsraum/diagramme/zustandsgraph-n3-adjazenz.png)](DOC/portfolio/A-zustandsraum/README.md)

## Fallstudien

| Fallstudie | Beleg |
| --- | --- |
| [A · Zustandsraumanalyse](DOC/portfolio/A-zustandsraum/README.md) | BFS-Distanzen, strukturelle Signaturklassen und MCCF |
| [B · Multidimensionale Featureanalyse](DOC/portfolio/B-featureanalyse/README.md) | Zehn Merkmale, unterschiedliche Lösungsprofile und der Auswertungsgraph |
| [C · Spiegelinvarianz](DOC/portfolio/C-spiegelinvarianz/README.md) | Spiegeloperatoren, kanonischer Zustand und sichtbare Reihenfolge |
| [D · Semantikerhaltende Optimierung](DOC/portfolio/D-optimierung/README.md) | NumPy-Zugbasis und Vergleiche mit der Referenz |
| [E · Agentische Qualitätssicherung](DOC/portfolio/E-agentische-qs/README.md) | Anforderungen, positive und negative Tests sowie Review-Gates |

## Interaktive Demonstration

Die [M1-Web-Demo](DOC/demo/m1/web.md) läuft ohne Installation im Browser und unterstützt Maus, Touch und Tastatur.

**SOLVED** · Die Farbblöcke stehen in der Reihenfolge Pik, Herz, Karo, Kreuz. Ihre Sortierrichtung wechselt zwischen absteigend und aufsteigend.

![SOLVED mit zehn Karten: Pik 7 5 2, Herz 1 6, Karo 8 6 2, Kreuz 3 8](DOC/demo/m1/m1-solved.png)

**PERFECT** · Die zehn Karten sind nach Farbe und innerhalb jeder Farbe aufsteigend sortiert.

![PERFECT im M1-Browser mit zehn aufsteigend nach Farbe und Wert sortierten Karten](DOC/demo/m1/m1-perfect.png)

Die lokale M1-Anwendung zeigt die Zugmechanik in Rot, Orange, Grün und Blau. Einzelne Karten oder markierte Blöcke lassen sich mit der Maus verschieben. [Starten und bedienen](DOC/demo/m1/README.md)

## Tests

Mit Python **3.10.6** aus dem Stammverzeichnis ausführen.

```sh
python3.10 -m venv .venv-test
source .venv-test/bin/activate
python -m pip install -r requirements-test.txt
python -m pip check
QT_QPA_PLATFORM=offscreen python -m pytest -q -n auto
```

[Technische Snapshots](DOC/SNAPSHOTS/META/SNAPSHOT_INDEX.md) · [Copyright · All Rights Reserved](COPYRIGHT.md) · [Drittanbieterhinweise](THIRD_PARTY_NOTICES.md)
