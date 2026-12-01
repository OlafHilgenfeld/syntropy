# Feature Register

## Zweck
[`features/feature_register.yaml`](../features/feature_register.yaml) enthält die Features aus den veröffentlichten Beispielen und Histogrammen sowie die Features,
die für ihre Berechnung und dokumentierte Interpretation benötigt werden. Das YAML liefert die kanonischen Metadaten für die Feature-Laufzeit in diesem Repository.

## Featurefamilien

A erfasst Ausrichtung und Ordnung einschließlich der M1-Statusprädikate.
M beschreibt mechanische Eigenschaften.
E beschreibt aufwandsbezogene Merkmale.
P beschreibt reine Permutationen anhand von Beziehungen, dichten Blöcken
und monotonen Teilstrukturen. Die [Zustandsraumanalyse](portfolio/B-zustandsraum/README.md) verwendet P für die
deskriptive Signaturanalyse. Die [Featureanalyse](portfolio/C-featureanalyse/README.md)
zeigt je eine Auswahl aus A, E und M.

## Trennung
- Metadaten: `features/feature_register.yaml`
- Berechnungslogik: [A](../features/a_features.py), [E](../features/e_features.py), [M](../features/m_features.py), [P](../features/p_features.py)
- Zusammenführung: [`features/feature_engine.py`](../features/feature_engine.py) über `register_feature_list(...)`
- Regel: deklarative Metadaten werden ausschließlich im YAML gepflegt, nicht in Feature-Klassen.

## Pflichtfelder pro Feature
Unter `features.<feature_id>` sind folgende Felder verpflichtend:
- `axis` (`A|M|E|P`)
- `layer` (`basis|structure|composite`)
- `status` (`observing|describing|ui_relevant|scorable|excluded`)
- `deps` (Liste von Feature-IDs)
- `symmetry_class` (`invariant|antisymmetric|equivariant_reverse|equivariant_sign_reverse|unclassified`)
- `value_type` (nicht-leerer Typ-String)
- `description`
- `notes`
- `tags`

## Sichtbarkeit / Symmetrie
- `internal_only: true` erfordert `symmetry_class: unclassified`.
- Klassifizierte Registry-Einträge (`internal_only` fehlt oder `false`) müssen klassifiziert sein:
  - `invariant`
  - `antisymmetric`
  - `equivariant_reverse`
  - `equivariant_sign_reverse`

## Neues Feature hinzufügen
1. Das Feature einem öffentlichen Beispiel oder Histogramm zuordnen oder seine Abhängigkeit dort belegen. Die Implementierung in der passenden Python-Liste (`A_FEATURES`, `E_FEATURES`, `M_FEATURES` oder `P_FEATURES`) registrieren.
2. Passenden Eintrag in `features/feature_register.yaml` hinzufügen (alphabetisch sortiert).
3. `pytest -q` ausführen.

## Minimale Bindung im Python-Code
- Feature-Klassen behalten nur noch `name` als minimale ID-Bindung.
- Grund: `name` wird für das stabile Matching Python-Implementierung ↔ YAML-Eintrag und für `extract(...)`-Keys benötigt.
- Felder wie `axis`, `layer`, `status`, `deps`, `description`, `version` werden nicht mehr in den Klassen gepflegt.

## Build-Verhalten
`register_feature_list(...)` lädt YAML-Metadaten, matched sie 1:1 mit den Python-Implementierungen über `feature_id` und baut daraus die Runtime-`FeatureSpec`-Objekte.
