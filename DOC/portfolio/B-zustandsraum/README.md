# B · Zustandsraumanalyse

Die Frage nach dem Zusammenhang verschiedener Permutationen und die Vermutung, das dieser bei steigendem `n` zunehmend komplex wird, hat zu einer systematischen Analyse des Zustandsraumes geführt.
Vordegründig war die Frage, wie viele Züge `R` von `P` entfernt liegt, und ob es Zustände gibt, die noch weiter entfernt liegen. Zunächst wurden beispielhafte Betrachtungen für kleine `n` durchgeführt.

## Vollständige Zustandsgraphen

Jeder Knoten ist eine einzelne Permutation. In den symmetrischen Adjazenzmatrizen markiert ein dunkles Feld einen legalen Übergang zwischen der Permutation der Zeile und derjenigen der Spalte.

[![n=3 mit sechs Permutationen, zwölf Kanten und Adjazenzmatrix](diagramme/zustandsgraph-n3-adjazenz.png)](diagramme/zustandsgraph-n3-adjazenz.png)

[![n=4 mit 24 Permutationen, 120 Kanten und Adjazenzmatrix](diagramme/zustandsgraph-n4-spiegelanordnung-polfarben.png)](diagramme/zustandsgraph-n4-spiegelanordnung-polfarben.png)

Aus der Abbildung des vollständigen Zustandsgraphen für n=3 lässt sich ersehen, das `P` in einem Zug in 4 verschiedene Zustände überführt werden kann. Jeder dieser 4 kann nun in einem Zug zurück zu `P` oder weiter zu `R` wechseln. Darüber hinaus können noch 2 der verbleibenden 3 direkt erreicht werden. Es existieren hier also 3 Rollen mit unterschiedlichen Distanzkoordinaten `(dP, dR)`
Damit ergeben sich für `P` `(0,2)`, für `R` `(2,0)` und für die dritte Rolle `(1,1)`.
Die Rollen `(0,2)` und `(2,0)` enthalten naturgemäß je genau einen Zustand. Entscheidend ist hier die Erkenntnis, dass in der Rolle `(1,1)` mehrere Zustände zusammenfallen.

- **Untersuchte Fragestellungen**
	- Auf wieviele Rollen lässt sich der Zustandsraum für ein gegebenes `n` reduzieren?
	- Wie verlässlich lässt sich die Rolle eines Zustandes aus dem Zustand selbst ableiten?

- **Implementierte Lösungsansätze**
	- Die BFS-Läufe lieferten für jeden Zustand das Distanzpaar `(dP,dR)`. Nun wird für jeden Zustand bestimmt, ob Züge existieren, die `dP` und `dR` jeweils verringern, vergrößern oder beibehalten. Diese Information wird in 6 Flags gespeichert und bildet zusammen mit dem Distanzpaar die Rollen-Signatur eines Zustandes.
	- Der Rollen-Graph gruppiert die Zustände nach ihren Signaturen. [Koordinaten und Signaturklassen](koordinaten.md)

**Ergebnis:** Bei drei Karten verbinden zwölf eindeutige Kanten sechs Permutationen. Vier davon liegen bei `(1,1)`. Bei vier Karten gibt es 24 Permutationen und 120 eindeutige Kanten. Eine **strukturelle Signaturklasse** fasst Zustände mit demselben Distanzpaar, demselben Distanzpaar ihrer Umkehrung und denselben Nachbarschaftsmerkmalen zusammen. Eine Koordinate kann mehrere Zustände und mehrere Signaturklassen enthalten. Bei sechs Karten liegen 16 Klassen auf 14 Koordinaten.

## Koordinatengraphen

Jeder Knoten steht für eine strukturelle Signaturklasse. Seine Zahl zählt ihre Zustände. Kanten bündeln Züge zwischen Klassen.

[Interaktiven Zustandsgraphen öffnen](http://127.0.0.1:8765/realstate_viewer/) (lokale Vorschau)

**Direkte Vorhersagbarkeit aus einer Permutation**
- **P-Features**: Um die Frage zu klären, wie gut aus der Anordnung eines Zustandes `(dP,dR)` geschätzt werden kann, wurden zwölf Permutationsmerkmale implementiert. Diese messen Breakpoints, erhaltene Nachbarschaften, dichte Blöcke und monotone Runs. [P-Features](../../../features/p_features.py)
- **MCCF**: Die *Most Common Coordinate Fraction* ist bei festem `n` der Anteil des häufigsten exakten Distanzpaars unter Zuständen mit derselben P-Feature-Signatur. Werte unter eins belegen Mehrdeutigkeit der Signatur. Dieser Wert ist den Zustandsgraphen als Heatmap hinterlegbar. Interessant ist hierbei, dass niedrige Werte auch vor dem jeweils maximalen Abstand zu `P` und `R` vorkommen. [Berechnung und Bildlesart](belege.md#mccf)

## Wachstum

Das [Bestandsdiagramm BFS State-Space Growth by N – RealState](diagramme/bfs-wachstum-realstate.png) zeigt legale Zugparameter pro Zustand, erreichte Zustände und Zustände der äußersten BFS-Schale. Das sind alle Zustände mit maximalem Abstand zu `P`. Deren Zahl bleibt bei `n=1…4` bei eins. Sie steigt danach mit unterschiedlich großen Sprüngen, etwa von 2.836 bei acht auf 114.327 bei neun Karten. Das ist eine Beobachtung in der gemessenen Reihe. Das [Bestandsdiagramm BFS State-Space Growth by N – CanonicalState](diagramme/bfs-wachstum-canonicalstate.png) zeigt erreichte Zustände und Zustände mit maximalem Abstand zu `P` und `R`. Die Zustandsgraphen zählen RealStates. Das sind also die CanonicalStates und ihre Spiegelbilder. Daher sind die Zahlen dort doppelt so groß.
[Messwerte und Reproduktion](belege.md#wachstum)

**Grenzen:** Aggregierte Kanten allein geben einzelne Zustände und ihre Pfade nicht vollständig wieder. Eine Signatur-MCCF von eins beschreibt Eindeutigkeit innerhalb der untersuchten Daten.
