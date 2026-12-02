# A · Breitensuche bis `n=12`

- **Forschungsfrage und Untersuchungsansatz**
	- Wie viele Blockzüge sind mindestens nötig, um eine Permutation zu sortieren, und wie groß ist dieses Minimum im schlechtesten Fall? Vollständige Breitensuchen (BFS) liegen für `n=1…12` vor. Bei `n=12` wurden alle 479.001.600 Permutationen erreicht, die maximale Distanz zu `P` bzw. `R` beträgt sieben Züge.

| `n` | Legale Züge je Zustand | Erreichte Zustände | Zustände in maximaler Distanz | Maximale Distanz |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 1 | 1 | 0 |
| 2 | 2 | 2 | 1 | 1 |
| 3 | 8 | 6 | 1 | 2 |
| 4 | 20 | 24 | 1 | 3 |
| 5 | 40 | 120 | 31 | 3 |
| 6 | 70 | 720 | 45 | 4 |
| 7 | 112 | 5 040 | 1 513 | 4 |
| 8 | 168 | 40 320 | 2 836 | 5 |
| 9 | 240 | 362 880 | 114 327 | 5 |
| 10 | 330 | 3 628 800 | 255 053 | 6 |
| 11 | 440 | 39 916 800 | 12 537 954 | 6 |
| 12 | 572 | 479 001 600 | 31 599 601 | 7 |

- **Aufgetretene Probleme, insbesondere RAM und Laufzeit**
	- Der Zustandsraum wächst mit `n!`. BFS-Fronten und Nachfolger belegen entsprechend viel Arbeitsspeicher, der dokumentierte RealState-Lauf für `n=12` dauerte rund 109 Minuten. Diese Größenordnung war noch komplett im RAM zu bewältigen.
	- Hardware: MacBook Pro M1 MAX, 64 GB RAM

- **Implementierte Lösungen**
	- Lehmer-Ränge indizieren kompakte NumPy-Distanzarrays, Nachfolger werden blockweise erzeugt und die Rangberechnung kann mit Numba parallel laufen. Ein separater Reverse-Quotient fasst für `n≥2` je zwei Permutationen zusammen. [OFFEN: Allgemeines Distanzgesetz und vollständige Vermessung für `n>12`.]
