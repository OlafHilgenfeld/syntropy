# B · Multidimensionale Featureanalyse

**Frage.** Lassen sich unterschiedliche Lösungswegklassen durch Gewichte statistisch gleichwertig bewerten? Diese Forschungsfrage ist offen.

**Vorgehen.** A misst Anordnung und Zustand, E den Aufwand und M Zugmuster. Das vollständige technische Register dokumentiert alle implementierten Merkmale. [Register und Implementierung](../../FEATURE_REGISTER.md)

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

**Auswertung.** Die Feature-Engine liest deklarierte Abhängigkeiten aus dem Register, prüft den Graphen auf Zyklen und wertet die benötigten Knoten topologisch aus. Zwischenergebnisse im Auswertungskontext werden gemeinsam genutzt. [Reales Sechs-Knoten-Beispiel und Testbefehle](belege.md#sechs-knoten-im-auswertungsgraphen)

**Beobachtung.** Drei kurze Zugfolgen erreichen denselben Endzustand mit unterschiedlichen Aufwand- und Zugmustern. Die Beispiele messen Einzelmerkmale. Eine statistische Gleichwertigkeit und geeignete Gewichte bleiben zu prüfen. [Reproduzierbares Beispiel](belege.md#drei-wege-zum-selben-endzustand)

[Histogramme für neun skalare Merkmale und Stichprobenbeschreibung](belege.md#historische-histogramme)
