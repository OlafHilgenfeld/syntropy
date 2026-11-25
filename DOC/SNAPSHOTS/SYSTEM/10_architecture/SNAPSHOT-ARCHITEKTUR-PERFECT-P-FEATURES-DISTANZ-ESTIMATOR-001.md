ID: SNAPSHOT-ARCHITEKTUR-PERFECT-P-FEATURES-DISTANZ-ESTIMATOR-001
Version: v1.1
Status: aktiv
Datum: 2026-06-17
Titel: P-Feature-Kernset fuer Perfect-Distanzschaetzung

Portfolio-Auszug vom 25.11.2026 zum implementierten P-Kernset.

Kontext:
Die Portfolio-Auswertung vergleicht vollständige P-Signaturen mit den per
Breitensuche bestimmten Distanzpaaren dP und dR.

Entscheidung:
Fuer die Perfect-Betrachtung wird die Hand auf eine reine Permutation der Tokens 1..n abstrahiert. Farben, Klassen, Farbsegmente, Klassensegmente und Alignment-Features gehoeren nicht zur Perfect-Abstraktion. Die bestehenden A-Features bleiben fuer Solved-Zustaende weiterhin gueltig und werden nicht ersetzt.

Die Feature-Registry erhaelt fuer diese Perfect-Permutationsabstraktion eine eigene Achse P. Die bestehenden Achsen A, M und E bleiben semantisch unveraendert. P-Features duerfen nicht unter A versteckt werden, weil sie weder Solved-/Color-/Class-Semantik noch Alignment-Semantik verwenden.

Ergebnis:
Fuer die Perfect-Abstraktion wird ein eigenes P-Feature-Kernset definiert:

- p_breakpoints_to_P
- p_breakpoints_to_R
- p_adjacency_preservation_to_P
- p_adjacency_preservation_to_R
- p_block_count_to_P
- p_block_count_to_R
- p_longest_increasing_block
- p_longest_decreasing_block
- p_num_increasing_runs
- p_num_decreasing_runs
- p_longest_increasing_run
- p_longest_decreasing_run

Begriffsabgrenzung:
Ein Block ist eine zusammenhaengende Subsequenz direkt aufeinanderfolgender Werte in korrekter Richtung, z. B. 1 2 3 4 oder 9 8 7.
Ein Run ist eine monotone Subsequenz beziehungsweise monotone Teilstruktur, die Luecken enthalten darf, z. B. 1 3 5 7 9.
Damit gilt:
- Block = dicht und bereits lokal perfekt.
- Run = relativ geordnet, aber nicht zwingend dicht.

Verworfene Kandidaten:
- p_cyclic_breakpoints_to_P/R werden nicht in das Kernset aufgenommen, weil Ende-zu-Anfang-Kontinuitaet fuer die praktische Move-Distanz nicht hinreichend aussagekraeftig ist.
- p_position_displacement_sum/max werden nicht aufgenommen, weil sie denselben Schwachpunkt wie Inversionszahlen haben: rotierte oder blockweise verschobene Sequenzen koennen hohe Positionsabweichung besitzen und trotzdem in wenigen Moves erreichbar sein.
- p_run_lengths werden nicht aufgenommen, weil Run-Laengen ohne Dichteinformation missverstaendlich sein koennen.

Abgrenzung:
Dieser Snapshot aendert keine Move-Semantik, keine Solved-A-Features, keine A-Feature-Definitionen, keine bestehenden A/M/E-Achsensemantiken und keine bestehenden Policies.

Folgearbeit:
Der [P-Feature-Code](../../../../features/p_features.py) und das [Register](../../../../features/feature_register.yaml) enthalten den implementierten Satz. Der [n=4-Versuch](../../../portfolio/A-zustandsraum/belege.md#kleinversuch-mit-vier-rängen) prüft Merkmalsvektoren gegen BFS-Distanzpaare. Die ausgewiesene Messung gilt für alle 24 Permutationen von vier Rängen.

ABLAGEPFAD:
SNAPSHOTS/SYSTEM/10_architecture/

BEGRUENDUNG:
Der Snapshot definiert eine technische Feature-Semantik fuer die Perfect-Abstraktion und gehoert deshalb in die Architektur-Ebene.
