# C · Multidimensionale Featureanalyse

Es existieren beliebig viele Wege, die Kartenreihenfolge in eine der beiden perfekten Sortierungen, `P` und `R`, zu überführen. Diese Wege können anhand verschiedener Merkmale differenziert werden.

**Frage**
- Lassen sich unterschiedliche Lösungswegklassen durch Gewichte statistisch gleichwertig bewerten? Diese Forschungsfrage ist offen.

**Vorgehen**
- Relevante Eigenschaften (Features) der Domäne wurden messbar implementiert

**Featureklassen A (Arrangement), E (Efficiency), M (Movement)**
- A-Features messen Zustandsstruktur, E-Features den Zugaufwand und M-Features messen Bewegungsmuster im Zugverlauf. Geplant ist ein mehrdimensionales Scoring.

Beispiele:

| Achse | Feature | Bedeutung |
| --- | --- | --- |
| A | `a_is_solved` | Kennzeichen für einen gelösten Zustand |
| A | `a_color_fragmentation_defects` | Anzahl der Farbsegmente minus eins je vorkommender Farbe |
| A | `a_dist_to_perfect` | Zahl der Ranginversionen der kanonischen Folge |
| A | `a_color_direction_alignment_defect` | Defekt der Übereinstimmung von Farb- und Sortierrichtung |
| E | `e_num_moves` | Zahl der Züge |
| E | `e_total_work` | Summe aus Blockgröße mal absoluter Verschiebung je Zug |
| E | `e_total_deadhead_distance` | Summe der Abstände vom Ziel eines Zugs zur Quelle des nächsten |
| M | `m_dir_changes` | Zahl der Richtungswechsel zwischen aufeinanderfolgenden Zügen |
| M | `m_repetition_rate_token_use` | Anteil der Züge in Wiederholungsfolgen mit überlappenden Kartenmengen benachbarter Züge |
| M | `m_unique_tokens_touched` | Zahl verschiedener insgesamt bewegter Karten |

**Architekturanforderungen**
- **einfache Erweiterbarkeit**: Jedes neue Feature ergänzt eine Python-Berechnung und einen YAML-Eintrag mit derselben ID und expliziten Abhängigkeiten. [Feature-Register](../../../features/feature_register.yaml)
- **Testläufe mit Feature-Pushern**: Diagnostische Policies minimieren oder maximieren ausgewählte Features über legale Folgezustände und sind für Batchläufe separat auswählbar.
- **Laufzeitproblematik:** Batch-Läufe mit mehreren Policies über signifikante Mengen von Ausgangszuständen erfordern effiziente Feature-Berechnung. Aufgrund der Abhängigkeiten vieler komplexer Features von wenigen einfachen Features, ist unnötige Redundanz für teils erhebliche Laufzeiten verantwortlich. Auch ist die Erzeugung der Folgezüge stark optimierbar. Der sog. FastPath nutzt eine vorberechnete Matrix, um die Folgezustände zu erzeugen. NumPy bündelt einen Teil der Bewertung, und der Feature-Cache vermeidet doppelte Teilberechnungen innerhalb einer Auswertung. [FastPath](../../../policies/fast_numpy/move_basis.py)

**Implementierte Lösung mittels DAG und Cache**
- **Layers**: Jedes Feature gehört einem Layer an, der sie in Rohgrößen (`basis`), Ableitungen zu Mustern oder Defekten (`structure`) und gebündelte Kennzahlen (`composite`) unterteilt. [Layer-Deklaration im Feature-Register](../../FEATURE_REGISTER.md#pflichtfelder-pro-feature)
- **weitere wesentliche Bestandteile:** Die Registry prüft Abhängigkeiten, Zyklen und Layer-Regeln. Die Engine wertet den angeforderten Teilgraphen topologisch aus und speichert Zwischenwerte im `FeatureContext` der jeweiligen Auswertung.

**Absicherung durch Tests**
- **insbesondere Mirror-Invarianz**: Tests vergleichen Zustände und ganze Zugverläufe mit ihren Spiegelbildern, unter anderem für die Distanz-Features auf kanonischer Eingabe. [Mirror-Tests](../../../tests/test_feature_mirror_properties.py)
- **Symmetrieklassen**: Verschiedene Klassen von Features zeigen unterschiedliches Verhalten bei Spiegelung. Die Korrektheit dieses Verhaltens wird ebenfalls durch Tests abgesichert. Die meisten Features haben flache Listen als Datentyp. Folgende Transformationen wurden unter Spiegelung beobachtet:
  - `invariant` –  keine Veränderung
  - `antisymmetric` – Vorzeichenumkehrung bei gleicher Reihenfolge
  - `equivariant_reverse` – die Reihenfolge kehrt sich um
  - `equivariant_sign_reverse` – Reihenfolge und Vorzeichen kehren sich um


**Auswertung:**
- Die Feature-Engine liest deklarierte Abhängigkeiten aus dem Register, prüft den Graphen auf Zyklen und wertet die benötigten Knoten topologisch aus. Zwischenergebnisse im Auswertungskontext werden gemeinsam genutzt. [Reales Sechs-Knoten-Beispiel und Testbefehle](belege.md#sechs-knoten-im-auswertungsgraphen)

**Beobachtung:**
- Drei kurze Zugfolgen erreichen denselben Endzustand mit unterschiedlichen Aufwand- und Zugmustern. Die Beispiele messen Einzelmerkmale. Eine statistische Gleichwertigkeit und geeignete Gewichte bleiben zu prüfen. [Reproduzierbares Beispiel](belege.md#drei-wege-zum-selben-endzustand)

**Beispiel aus 1000seed-Batch-Lauf mit 4 Policies**
Es wurden 1000 zufällige Hände von je 4 Policies gespielt. Maximal wurden 12 Züge ausgeführt.
- *random_fast_numpy* – Baseline-Policiy führt zufällige Züge aus
- *greedy_effort_numpy* – minimiert zuerst Distanz zu `P/R` (`a_dist_to_perfect`) und wählt bei Gleichstand (Tie-Break) den Zug mit kleinerem Aufwand (`e_move_work_units` (`e_total_work` ist dessen Integral))
- *feature_push_m_unique_tokens_touched* – minimiert zuerst Distanz zu `PERFECT` und bei Tie-Break den Zuwachs an bisher bewegten Karten (`m_unique_tokens_touched`)
- *feature_push_a_dist_to_solved* – minimiert nur Distanz zu `SOLVED` (`a_dist_to_solved`)

Die 3 Histogramme pro Feature zeigen:
- `end` – Werte zum Endstand
- `start` ODER `raw` – Werte zu Beginn (vor 1. Zug) ODER akkumuliert über alle Züge
- `end | policy target reached` – Werte zum Endstand wenn `PERFECT` oder  `SOLVED` (nur bei *feature_push_a_dist_to_solved*) erreicht wurde

![Gruppierte Histogramme für neun skalare Merkmale](histogramme.png)

[weiteres zur Stichprobenbeschreibung](belege.md#historische-histogramme)
