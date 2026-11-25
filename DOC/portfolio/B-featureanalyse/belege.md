# Belege zur Featureanalyse

## Sechs Knoten im Auswertungsgraphen

Die Pfeile zeigen vom Ergebnislieferanten zum Verbraucher. Bei einer gemeinsamen Abfrage von `e_num_moves` und `e_total_work` nutzen beide Pfade dieselbe Liste der Blockgrößen. Für den Arbeitswert kommen die Beträge der Verschiebungen hinzu. [Feature-Engine](../../../features/feature_engine.py) · [E-Features](../../../features/e_features.py) · [M-Features](../../../features/m_features.py)

```mermaid
flowchart LR
    B["m_blocksizes"] --> N["e_num_moves"]
    B --> W["e_move_work_units"]
    S["m_move_signed_disps"] --> D["m_move_distances"]
    D --> W
    W --> T["e_total_work"]
```

## Drei Wege zum selben Endzustand

Die Hand `((0,0),(1,0),(0,1),(1,1))` führt über drei konstruierte Zugfolgen zu `((0,0),(0,1),(1,0),(1,1))`. Die Blockpositionen beginnen bei eins. Die Verschiebung ist vorzeichenbehaftet.

| Weg | Zugfolge `(Block, Verschiebung)` | Züge | Arbeit | Leerfahrt | Richtungswechsel | Token-Repetition | Verschiedene Karten |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Direkt | `((3,), -1)` | 1 | 1 | 0 | 0 | 0 | 1 |
| Gleichgerichtete Züge | `((3,), +1)`, `((2,3), +1)` | 2 | 3 | 2 | 0 | 0 | 3 |
| Karte erneut bewegt | `((2,), -1)`, `((1,), +2)` | 2 | 3 | 0 | 1 | 1 | 1 |

Mit dem [Forschungsprofil](../../../requirements-research.txt) aus dem Stammverzeichnis ausführen.

```sh
python - <<'PY'
from core.mechanics import apply_block_move
from core.policy_canonicalization import canonicalize
from core.rules import RULES_STD
from core.state_model import GameState, Move
from features import ALL_FEATURES, FeatureEngine, FeatureRegistry, register_feature_list

registry = FeatureRegistry()
register_feature_list(registry, ALL_FEATURES)
engine = FeatureEngine(registry)
dag = {
    "m_blocksizes": (),
    "m_move_signed_disps": (),
    "m_move_distances": ("m_move_signed_disps",),
    "e_num_moves": ("m_blocksizes",),
    "e_move_work_units": ("m_move_distances", "m_blocksizes"),
    "e_total_work": ("e_move_work_units",),
}
assert set(registry.toposort(["e_num_moves", "e_total_work"])) == set(dag)
for name, dependencies in dag.items():
    assert set(registry.all_specs()[name].deps) == set(dependencies)

initial = ((0, 0), (1, 0), (0, 1), (1, 1))
target = ((0, 0), (0, 1), (1, 0), (1, 1))
features = (
    "a_is_solved", "e_num_moves", "e_total_work", "e_total_deadhead_distance",
    "m_dir_changes", "m_repetition_rate_token_use", "m_unique_tokens_touched",
)
examples = (
    ((((3,), -1),), (1, 1, 1, 0, 0, 0, 1)),
    ((((3,), 1), ((2, 3), 1)), (1, 2, 3, 2, 0, 0, 3)),
    ((((2,), -1), ((1,), 2)), (1, 2, 3, 0, 1, 1, 1)),
)
for path, expected in examples:
    state = GameState.from_hand(initial, rules=RULES_STD)
    for index, (block, shift) in enumerate(path, start=1):
        next_hand, effect = apply_block_move(state.seq, block, shift)
        state.commit(next_hand, Move(n=index, **effect))
    canonical, _ = canonicalize(state)
    result = engine.eval_many(canonical, features)
    assert state.seq == target and tuple(result.values()) == expected, result
    print(result)
PY
```

## Historische Histogramme

[Gruppierte Histogramme für neun skalare Merkmale](histogramme.png) · [Bin-Grenzen und Häufigkeiten](histogramm-bins.json) · [Renderer](../../../tools/render_portfolio_histograms.py)

Vier Policies nutzten jeweils dieselben 1.000 Seeds (0 bis 999), mit zehn Karten und maximal zwölf Zügen pro Sitzung. Das sind 4.000 gekoppelte Sitzungen mit 25.680 ausgeführten Zügen. Die Panels beziehen sich auf kanonische Featurewerte.

| Panel | Stichprobe |
| --- | --- |
| `end` | Letzter protokollierter Wert je Sitzung, auch bei Nichterreichen des Ziels |
| `start` / `raw` | A einmal am Start aus dem ersten verfügbaren Vor-Zug-Snapshot. E/M aus jedem protokollierten Nachzustand einschließlich der Initialzeile |
| `end \| policy target reached` | Endwerte der Sitzungen mit erreichtem Policy-Ziel. Je Policy auf den Anteil ihrer Endwerte im jeweiligen Bin normiert |

Der Solved-Pusher hat `SOLVED` als Ziel, die anderen drei Policies `PERFECT`. Im gefilterten Panel blieben bei Zufall null, bei GreedyEffort, Solved-Pusher und Token-Pusher jeweils 1.000 Sitzungen. Die Werte im Verlauf sind Messpunkte wiederholter Beobachtungen derselben Sitzungen.

Das historische Balkenlayout, die Farben, Achsen und Bins stammen aus dem damaligen Plot. Für die kompakte Neuausgabe stehen Titel und Legende auf getrennten Zeilen. `a_color_fragmentation_defects` liefert eine Zuordnung von Farbe zu Defektzahl. Der historische Plot verarbeitet skalare Werte. Für dieses Merkmal ist eine eigenständige Darstellung je Farbe oder eine ausdrücklich definierte Aggregation zu entscheiden.

```sh
python -m tools.render_portfolio_histograms --out /tmp/syntropy-histogramme.png
```

## Tests

```sh
python -m pytest -q -ra tests/test_feature_register_yaml.py tests/test_dag_invariants.py \
  tests/test_feature_migration_e_full_block.py tests/test_e_total_deadhead_distance.py \
  tests/test_feature_m_repetition_family.py tests/test_feature_migration_m_token_contact_reuse_cluster.py
```
