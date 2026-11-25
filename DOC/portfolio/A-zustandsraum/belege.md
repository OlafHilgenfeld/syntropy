# Belege zur Zustandsraumanalyse

## Kleinversuch mit vier Rängen

Mit dem [Forschungsprofil](../../../requirements-research.txt) aus dem Stammverzeichnis ausführen. Die RealState-BFS beginnt bei `1234`. Der kanonische Vergleich fasst eine Permutation und ihre Umkehrung zusammen. Seine Startdistanz misst Abstände im Quotientengraphen.

```sh
python - <<'PY'
from collections import defaultdict
from itertools import permutations
import json
from pathlib import Path

import numpy as np

from analysis.build_realstate_role_graph_direct import bfs_distance_array, build_direct_role_graph
from analysis.move_graph_worker import factorial_weights, lehmer_rank_states, run_measurement_for_n, validate_fastpath_rows
from analysis.role_coordinate_compression_report import build_item
from features import evaluate_p_features_batch

n = 4
expected = {"real": (24, 3, [1, 10, 12, 1]), "canonical": (12, 2, [1, 10, 1])}
for mode, target in expected.items():
    record = run_measurement_for_n(n, graph_mode=mode, lehmer_backend="numpy", export_farthest_states_json=False)
    histogram = {int(key): value for key, value in record["distance_histogram"].items()}
    actual = (record["reached_states"], record["max_distance"], [histogram[d] for d in range(record["max_distance"] + 1)])
    assert record["completed"] and actual == target, (mode, actual)

graph = build_direct_role_graph(n, backend="numpy", verbose=False)
fixture = Path("analysis_exports/realstate_role_graph_direct_n4.json")
reference = json.loads(fixture.read_text(encoding="utf-8"))
assert json.loads(json.dumps(graph)) == reference
report = build_item(graph, fixture.as_posix())
summary = report["summary"]
assert (summary["states"], summary["roles"], summary["coordinates"]) == (24, 5, 5)
assert report["validation"]["valid"]

states = np.array(list(permutations(range(1, n + 1))), dtype=np.int64)
columns = evaluate_p_features_batch(states)
rows, *_ = validate_fastpath_rows(n)
weights = factorial_weights(n)
ranks = lehmer_rank_states(states - 1, weights, backend="numpy")
d_p = bfs_distance_array(n, rows, weights, tuple(range(n)), "numpy", verbose=False)[ranks]
d_r = bfs_distance_array(n, rows, weights, tuple(reversed(range(n))), "numpy", verbose=False)[ranks]
groups = defaultdict(set)
for index, signature in enumerate(zip(*columns.values(), strict=True)):
    groups[signature].add((int(d_p[index]), int(d_r[index])))
assert (len(states), len(columns), len(groups), sum(len(pairs) > 1 for pairs in groups.values())) == (24, 12, 16, 0)
assert (int(d_p[0]), int(d_r[0])) == (0, 3)
assert (int(d_p[-1]), int(d_r[-1])) == (3, 0)
print("RealState, kanonischer Graph, Referenzexport und P-Signaturen geprüft.")
PY
```

Die fünf strukturellen Signaturklassen aus dem Direktbuilder und die 16 P-Signaturen beruhen auf verschiedenen Gruppierungsregeln. In den 24 Permutationen von vier Karten ist jede P-Signatur bezüglich ihres BFS-Distanzpaars eindeutig. [Direktbuilder](../../../analysis/build_realstate_role_graph_direct.py) · [Exportschema](../../SNAPSHOTS/SNAPSHOT-ARCHITEKTUR-ROLE-COORDINATE-EXPORT-SCHEMA-001.md) · [P-Features](../../../features/p_features.py)

## Spiegelanordnung bei vier Karten

Die Abbildung vergleicht die 80 legalen Kanten zwischen und innerhalb der beiden Gruppen `(1,2)` und `(2,1)`. Die Zuordnung jedes Zustands zur oberen oder unteren Hälfte ist fest vorgegeben. Bei festgehaltener linker Spalte wurden alle 14.400 möglichen Paarungen mit der rechten Spalte geprüft. Die Spiegelung ordnet jeweils zwei Kästchen auf gleicher Höhe einander zu. Im Minimum bleiben 24 vorhandene Kanten ohne reflektierte Gegenkante. P, R und die Gruppe `(2,2)` gehören zum vollständigen Bild und bleiben bei diesem Vergleich außer Betracht. [Renderer und gewählte Reihenfolge](../../../tools/render_portfolio_state_space.py)

## Koordinatengraphen

Die Position entspricht dem BFS-Paar `(dP,dR)`. Benachbarte Knoten derselben Koordinate sind für die Lesbarkeit leicht versetzt. Knotenfarben gruppieren per Umkehrung verknüpfte strukturelle Signaturklassen. Die Darstellung fasst Übergangsrichtungen zusammen und blendet Übergänge innerhalb einer Klasse aus. Der Export enthält außerdem die gerichteten Zugzahlen und die separat berechnete Umkehrbeziehung. Mehrere Zugparameter können denselben Zustandsübergang erzeugen. Die aggregierten Kanten beschreiben keine individuellen Pfade. [Koordinaten und Zustandszahlen](koordinaten.md) · [Exportschema](../../SNAPSHOTS/SNAPSHOT-ARCHITEKTUR-ROLE-COORDINATE-EXPORT-SCHEMA-001.md)

## MCCF

1. Zwei Breitensuchen bestimmen für jede Permutation das exakte Paar `(dP,dR)`.
2. Das [P-Kernset](../../../features/p_features.py) liefert zwölf Werte pro Permutation.
3. Identische vollständige P-Vektoren bilden eine P-Signatur.
4. Für jede Signatur werden die beobachteten Distanzpaare gezählt.
5. Die **Most Common Coordinate Fraction** einer Signatur ist die größte dieser Häufigkeiten geteilt durch ihre Zustandszahl.
6. In jeder Koordinate werden die MCCFs der dort vertretenen Signaturen gemittelt. Das Gewicht einer Signatur ist die Zahl ihrer Zustände an dieser Koordinate.

Eine Signatur-MCCF von eins beschreibt ein einziges beobachtetes Paar in der untersuchten Datenmenge. Das Koordinatenaggregat misst die Konzentration der dort vertretenen Signaturen. Das häufigste Paar einer dieser Signaturen kann an einer anderen Koordinate liegen. Bei `n=6` liegt die Koordinaten-MCCF für `(2,2)` bei rund 0,576 gegenüber 0,704 bei `(1,4)`. Bei `n=10` hat `(4,4)` rund 0,495 gegenüber 0,519 bei `(6,6)`. [Tabellierte Messwerte](koordinaten.md)

Die Hintergrundfläche interpoliert die Werte zwischen belegten Punkten in einem Dreiecksnetz. Die Magma-Farbskala verwendet pro Bild dessen Wertebereich und eine logarithmische Farbspreizung. Exakte Werte stehen in der Tabelle. Die jeweiligen Skalen sind für den Vergleich der beiden Bilder zu berücksichtigen. [Heatmap n=6](diagramme/koordinaten-n6-mccf.png) · [Heatmap n=10](diagramme/koordinaten-n10-mccf.png)

## Wachstum

![RealState-BFS für n=1 bis n=12 mit Zugparametern, erreichten Zuständen und äußerster Schale](diagramme/bfs-wachstum-realstate.png)

`legal_move_count` zählt legale Zugparameter pro Zustand. `reached_states` zählt die ab Perfect erreichten Permutationen. `count_farthest_states` zählt Zustände in der äußersten Schale der jeweiligen Breitensuche. Die beiden Zustandsachsen sind logarithmisch. Die Zugparameterachse verwendet eine symmetrische logarithmische Skala, die den Wert null bei `n=1` einschließt. [Messwerte als CSV](diagramme/bfs-wachstum-realstate.csv)

## Abbildungen reproduzieren

Der Generator leitet die zwölf Kanten für `n=3` und die 120 Kanten für `n=4` aus der Zugmechanik ab. Die Adjazenzmatrix verwendet jeweils dieselben eindeutigen Nachbarn. Jede Kante erscheint als zwei gespiegelte Felder. Die Koordinatengraphen nutzen kompakte, vorberechnete JSON-Exporte. Die Heatmaps nutzen zusätzlich 42 tabellierte MCCF-Werte für `n=6` und `n=10`. Ihr Renderlauf braucht keine BFS für diese Größen. Die Wachstumsabbildung ist ein Bestandsbild aus den tabellierten Messwerten für `n=1…12`. [Generator](../../../tools/render_portfolio_state_space.py) · [MCCF-Aggregate](../../../analysis_exports/portfolio_mccf_n6_n10.parquet)

```sh
python -m tools.render_portfolio_state_space --out /tmp/syntropy-state-space
python -m pip install polars==1.41.2
python -m tools.render_portfolio_state_space --heatmaps --out /tmp/syntropy-state-space
```
