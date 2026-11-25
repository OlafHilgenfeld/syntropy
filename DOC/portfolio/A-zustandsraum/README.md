# A · Zustandsraumanalyse

**Frage.** Wie viele Blockzüge braucht eine Permutation bis zum Ziel, und welche Struktur zeigt der Zustandsraum?

**Vorgehen.** Ein Blockzug versetzt eine zusammenhängende Kartenfolge an eine andere Stelle und erhält ihre innere Reihenfolge. Jeder RealState ordnet `n` verschiedene Ränge an. Perfect **P** ist die aufsteigende und Reverse **R** die absteigende Folge. Breitensuche ab beiden Referenzen liefert die minimalen Zugdistanzen `(dP,dR)`. Die Züge sind umkehrbar.

**Ergebnis.** Bei drei Karten verbinden zwölf eindeutige Kanten sechs Permutationen. Vier davon liegen bei `(1,1)`. Bei vier Karten gibt es 24 Permutationen und 120 eindeutige Kanten. Eine **strukturelle Signaturklasse** fasst Zustände mit demselben Distanzpaar, demselben Distanzpaar ihrer Umkehrung und denselben Nachbarschaftsmerkmalen zusammen. Eine Koordinate kann mehrere Zustände und mehrere Signaturklassen enthalten. Bei sechs Karten liegen 16 Klassen auf 14 Koordinaten.

## Vollständige Zustandsgraphen

Jeder Knoten ist eine einzelne Permutation. In den symmetrischen Adjazenzmatrizen markiert ein dunkles Feld einen legalen Übergang zwischen der Permutation der Zeile und derjenigen der Spalte.

[![n=3 mit sechs Permutationen, zwölf Kanten und Adjazenzmatrix](diagramme/zustandsgraph-n3-adjazenz.png)](diagramme/zustandsgraph-n3-adjazenz.png)

[![n=4 mit 24 Permutationen, 120 Kanten und Adjazenzmatrix](diagramme/zustandsgraph-n4-spiegelanordnung-polfarben.png)](diagramme/zustandsgraph-n4-spiegelanordnung-polfarben.png)

Bei n=4 sind die beiden mittleren Spalten innerhalb vorgegebener Hälften bestmöglich spiegelnd angeordnet. [Vergleich der legalen Kanten](belege.md#spiegelanordnung-bei-vier-karten)

## Koordinatengraphen

Jeder Knoten steht für eine strukturelle Signaturklasse. Seine Zahl zählt ihre Zustände. Kanten bündeln Blockzüge zwischen Klassen. Die Koordinaten stehen in der [Datentabelle](koordinaten.md).

| Ohne Heatmap | Mit MCCF-Heatmap |
| --- | --- |
| [n=3](diagramme/koordinaten-n3.png) · [n=4](diagramme/koordinaten-n4.png) · [n=5](diagramme/koordinaten-n5.png) · [n=8](diagramme/koordinaten-n8.png) | [n=6](diagramme/koordinaten-n6-mccf.png) · [n=10](diagramme/koordinaten-n10-mccf.png) |

Die Heatmap hinterlegt denselben Koordinatengraphen mit einem Aggregat der **Most Common Coordinate Fraction**. Die Distanzpaare stammen aus der BFS. Identische Vektoren aus zwölf P-Features bilden P-Signaturen. Die MCCF einer P-Signatur ist der Anteil ihres häufigsten Distanzpaars. Die Farbe einer Koordinate zeigt das nach lokalen Zustandszahlen gewichtete Mittel der dort vertretenen Signatur-MCCFs. Niedrige Werte kommen auch vor dem jeweils maximalen Abstand zu P und R vor. [Berechnung und Bildlesart](belege.md#mccf)

## Wachstum

Das [Bestandsdiagramm BFS State-Space Growth by N – RealState](diagramme/bfs-wachstum-realstate.png) zeigt legale Zugparameter pro Zustand, erreichte Zustände und Zustände der äußersten BFS-Schale. Deren Zahl bleibt bei `n=1…4` bei eins. Sie steigt danach mit unterschiedlich großen Sprüngen, etwa von 2.836 bei acht auf 114.327 bei neun Karten. Das ist eine Beobachtung in der gemessenen Reihe. [Messwerte und Reproduktion](belege.md#wachstum)

**Grenzen.** Aggregierte Kanten allein geben einzelne Zustände und ihre Pfade nicht vollständig wieder. Eine Signatur-MCCF von eins beschreibt Eindeutigkeit innerhalb der untersuchten Daten. [Ausführbarer Kleinversuch](belege.md#kleinversuch-mit-vier-rängen)
