# SYNTROPY

SYNTROPY ist ein Forschungs- und Softwareentwicklungsprojekt über das Sortieren von Spielkarten.
Das Projekt untersucht die kürzesten Zugwege, die Struktur des entstehenden Zustandsraums und messbare Unterschiede zwischen verschiedenen Lösungswegen.

Dieses Portfolio dokumentiert den Erkenntnisstand, ausführbare Experimente,  offene Fragen, Softwareentscheidungen und die Entwicklung eines Projektgedächtnisses.

## Geschichte und Ausgangslage

Beim Sortieren von Spielkarten vor Beginn einer Skatrunde trat die Frage auf, wieviele Züge dafür maximal gebraucht werden. Ein Zug beschreibt dabei das Umstecken einer Karte oder auch mehrerer nebeneinander liegender Karten innerhalb der 10 Karten der Hand.

Das angestrebte Sortierergebnis ist wie folgt definiert:
- die Karten bilden genau ein Cluster pro Farbe
- innerhalb dieser Cluster sind die Karten nach Wert sortiert
- die Sortierrichtungen innerhalb aller Cluster sind gleich (entweder alle auf- oder alle absteigend)
- die Sortierrichtung der Cluster nach Farbwert gleicht der inneren Sortierrichtung der Cluster nach Kartenwert

Beispiel: ♦7, ♦8, ♦10, ♥9, ♥10, ♤8, ♤D, ♤K, ♤A, ♧A

Aus den Bedingungen folgt, dass eine perfekte Sortierung nicht von ihrem Spiegelbild unterschieden wird. Beide Anordnungen sind gleichwertig.

## Abstraktion, Begriffe

Zur Greifbarmachung als Forschungsgegenstand wurde zunächst das Kartenbild:
1. Die Spielfarbe wird zu Hintergrundfarbe.
	- Karo -> Rot
	- Herz -> Gelb
	- Pik -> Grün
	- Kreuz -> Blau
2. Die Kartenwerte werden zu 1 bis 8.

Es wurden Begriffe eingeführt:
- `P` = Perfekte Sortierung (`PERFECT`)![PERFECT](DOC/demo/m1/m1-perfect.png)
- `R` = Spiegelbild von `P`

Es wurde eine weitere gültige Sortierung wie folgt definiert:
- die Karten bilden genau ein Cluster pro Farbe
- innerhalb dieser Cluster sind die Karten nach Wert sortiert
Dies ist eine abgeschwächte Version von `P` und wird forthin als `SOLVED` bezeichnet.
![SOLVED](DOC/demo/m1/m1-solved.png)


## Zugmechanik

Zur Veranschaulichung kann die Zugmechanik direkt ausprobiert werden. In einer Hand mit zehn Karten lassen sich Einzelkarten direkt bewegen oder zusammenhängende Karten vorher  markieren. Die Oberfläche zeigt die Zugzahl und den Spielstatus (`PLAYING`, `SOLVED`, `PERFECT`).
[Zugmechanik im Browser probieren](http://127.0.0.1:8000/) · [Demo lokal starten](DOC/demo/m1/web.md#lokal-spielen-und-prüfen)

## Forschungsfragen

1. Wie viele Züge sind mindestens erforderlich, um eine Kartenpermutation in einen definierten Zielzustand zu überführen, und welche Strukturen ergeben sich im Zustandsraum?
2. Lassen sich unterschiedliche Arten von Lösungswegen durch die Gewichtung mehrerer Klassen von Merkmalen, so bewerten dass sie statistisch äquivalent sind?

[![Sechs Kartenpermutationen mit zwölf legalen Verbindungen, BFS-Distanzpaaren und Adjazenzmatrix](DOC/portfolio/B-zustandsraum/diagramme/zustandsgraph-n3-adjazenz.png)](DOC/portfolio/B-zustandsraum/README.md)

## Fallstudien

| Fallstudie | Beleg |
| --- | --- |
| [A · Breitensuche bis `n=12`](DOC/portfolio/A-breitensuche/README.md) | Inhalt folgt noch. |
| [B · Zustandsraumanalyse](DOC/portfolio/B-zustandsraum/README.md) | BFS-Distanzen, strukturelle Signaturklassen und MCCF |
| [C · Multidimensionale Featureanalyse](DOC/portfolio/C-featureanalyse/README.md) | Zehn Merkmale, unterschiedliche Lösungsprofile und der Auswertungsgraph |
| [D · Spiegelinvarianz](DOC/portfolio/D-spiegelinvarianz/README.md) | Spiegeloperatoren, kanonischer Zustand und sichtbare Reihenfolge |
| [E · Agentische Qualitätssicherung](DOC/portfolio/E-agentische-qs/README.md) | Anforderungen, positive und negative Tests sowie Review-Gates |

[Technische Snapshots](DOC/SNAPSHOTS/META/SNAPSHOT_INDEX.md) · [Copyright · All Rights Reserved](COPYRIGHT.md) · [Drittanbieterhinweise](THIRD_PARTY_NOTICES.md)
