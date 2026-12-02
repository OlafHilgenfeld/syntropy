# A · Breitensuche bis `n=12`

- **Forschungsfrage und Untersuchungsansatz**
	- Wie viele Blockzüge sind mindestens nötig, um eine Permutation zu sortieren, und wie groß ist dieses Minimum im schlechtesten Fall? Vollständige Breitensuchen (BFS) liegen für `n=1…12` vor. Bei `n=12` wurden alle 479.001.600 Permutationen erreicht, die maximale Distanz zu `P` bzw. `R` beträgt sieben Züge. [Messwerte](../../notebooks/summary_by_n.tuple)

- **Aufgetretene Probleme, insbesondere RAM und Laufzeit**
	- Der Zustandsraum wächst mit `n!`. BFS-Fronten und Nachfolger belegen entsprechend viel Arbeitsspeicher, der dokumentierte RealState-Lauf für `n=12` dauerte rund 109 Minuten. Diese Größenordnung war noch komplett im RAM zu bewältigen.
	- Hardware: MacBook Pro M1 MAX, 64 GB RAM
	- [BFS-Implementierung](../move_graph_worker.py#L703) · [Laufzeit](../../notebooks/summary_by_n.tuple)

- **Implementierte Lösungen**
	- Lehmer-Ränge indizieren kompakte NumPy-Distanzarrays, Nachfolger werden blockweise erzeugt und die Rangberechnung kann mit Numba parallel laufen. Ein separater Reverse-Quotient fasst für `n≥2` je zwei Permutationen zusammen. [BFS-Implementierung](../move_graph_worker.py) · [Quotienten-Messwerte](../../notebooks/summary_by_n_canonical.tuple)
	  [OFFEN: Allgemeines Distanzgesetz und vollständige Vermessung für `n>12`.]
