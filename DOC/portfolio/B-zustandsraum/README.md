# B · Zustandsraumanalyse

Die Frage nach dem Zusammenhang verschiedener Permutationen und die Vermutung, das dieser bei steigendem `n` zunehmend komplex wird, hat zu einer systematischen Analyse des Zustandsraumes geführt.
Vordegründig war die Frage, wie viele Züge `R` von `P` entfernt liegt, und ob es Zustände gibt, die noch weiter entfernt liegen. Zunächst wurden beispielhafte Betrachtungen für kleine `n` durchgeführt.

## Vollständige Zustandsgraphen

Jeder Knoten ist eine einzelne Permutation. In den symmetrischen Adjazenzmatrizen markiert ein dunkles Feld einen legalen Übergang zwischen der Permutation der Zeile und derjenigen der Spalte.

[![n=3 mit sechs Permutationen, zwölf Kanten und Adjazenzmatrix](diagramme/zustandsgraph-n3-adjazenz.png)](diagramme/zustandsgraph-n3-adjazenz.png)

Aus dieser Abbildung des vollständigen Zustandsgraphen für `n=3` lässt sich ersehen, das `P` in einem Zug in 4 verschiedene Zustände überführt werden kann. Jeder dieser 4 kann nun in einem Zug zurück zu `P` oder weiter zu `R` wechseln. Darüber hinaus können noch 2 der verbleibenden 3 direkt erreicht werden. Es existieren hier also 3 Rollen mit unterschiedlichen Distanzkoordinaten `(dP,dR)`
Damit ergeben sich für `P` `(0,2)`, für `R` `(2,0)` und für die dritte Rolle `(1,1)`.
Die Rollen mit `(0,2)` und `(2,0)` enthalten naturgemäß je genau einen Zustand. Entscheidend ist hier die Erkenntnis, dass in der Rolle mit `(1,1)` mehrere Zustände zusammenfallen.

Der folgende vollständige Zustandsgraph für `n=4` zeigt einerseits das starke Wachstum des Zustandraumes (`n!`) andererseits das nur moderate Wachstum der Rollen.
[![n=4 mit 24 Permutationen, 120 Kanten und Adjazenzmatrix](diagramme/zustandsgraph-n4-spiegelanordnung-polfarben.png)](diagramme/zustandsgraph-n4-spiegelanordnung-polfarben.png)

- **Untersuchte Fragestellungen**
	- Auf wieviele Rollen komprimiert der Zustandsraum für ein gegebenes `n`?
	- Wie verlässlich lässt sich das Distanzpaar `(dP,dR)` eines Zustandes aus dem Zustand selbst ableiten?

- **Implementierte Lösungsansätze**
	- Die BFS-Läufe lieferten für jeden Zustand das Distanzpaar `(dP,dR)`. Nun wird für jeden Zustand bestimmt, ob Züge existieren, die `dP` und `dR` jeweils verringern, vergrößern oder beibehalten. Diese Information wird in 6 Flags gespeichert und bildet zusammen mit dem Distanzpaar die Nachbarschaftsmerkmale eines Zustandes.
	- Der Struktur-Graph gruppiert die Zustände nach ihren Signaturen.

**Ergebnisse**
- Bei `n=3` verbinden zwölf eindeutige Kanten sechs Permutationen. Vier davon liegen bei `(1,1)`. Bei `n=4` gibt es 24 Permutationen und 120 eindeutige Kanten.
- Eine strukturelle *Signaturklasse* fasst Zustände mit demselben Distanzpaar und denselben Nachbarschaftsmerkmalen zusammen. Eine Koordinate kann demnach mehrere Zustände und mehrere *Signaturklassen* enthalten. Bei `n=6` liegen z.B. 16 *Signaturklassen* auf 14 Koordinaten. [Koordinaten und Signaturklassen](koordinaten.md)

## Strukturgraphen

Jeder Knoten steht für eine *Signaturklasse*. Seine Zahl zählt ihre Zustände. Kanten sind Übergänge zwischen *Signaturklasse* in einem Zug.

[Interaktiven Strukturgraphen öffnen](https://olafhilgenfeld.github.io/syntropy/realstate_viewer/)

**Direkte Vorhersagbarkeit aus einer Permutation**
- **P-Features**: Um die Frage zu klären, wie gut aus der Anordnung eines Zustandes dessen Distanzpaar `(dP,dR)` geschätzt werden kann, wurden zwölf Permutationsmerkmale implementiert. Diese messen Breakpoints, erhaltene Nachbarschaften, dichte Blöcke und monotone Runs. [P-Features](../../../features/p_features.py)
- **MCCF**: Die *Most Common Coordinate Fraction* ist bei festem `n` der Anteil des häufigsten exakten Distanzpaars unter Zuständen mit derselben P-Feature-Signatur. Werte unter eins belegen Mehrdeutigkeit der Signatur. Dieser Wert ist den Strukturgraphen als Heatmap hinterlegbar. Interessant ist hierbei, dass niedrige Werte auch vor dem jeweils maximalen Abstand zu `P` und `R` vorkommen. [Berechnung und Bildlesart](belege.md#mccf)

## Wachstum

Im folgenden Bestandsdiagramm zeigen:
- `legal_move_count` Anzahl möglicher Züge
- `reached_states` die Anzahl der ab `P` erreichten Permutationen
- `count_farthest_states` kanonische Zustände mit maximalem Abstand zu `P` und `R`
(Die Strukturgraphen zählen RealStates. Das sind also die CanonicalStates und ihre Spiegelbilder. Daher sind die Zahlen dort doppelt so groß.)
![Bestandsdiagramm BFS State-Space Growth by N – CanonicalState](diagramme/bfs-wachstum-canonicalstate.png)
[Messwerte und Reproduktion](belege.md#wachstum)
