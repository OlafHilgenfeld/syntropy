ID: SNAPSHOT-M1-INTEGRATIONSVERTRAG-001
Version: v1.0
Status: aktiv
Datum: 2026-11-23

# SYNTROPY M1 · Integrationsvertrag

Der Integrationsvertrag v1.0 definiert die Schnittstelle zwischen Desktop-GUI, Controller und Engine. `GameViewState`, `new_game()` und `submit_move()` bilden die Kern-Schnittstelle. [Controller](../../../../m1_controller.py) · [Desktop-App](../../../../m1_desktop/app.py)

Die fachliche M1-Baseline und die drei ADRs legen Umfang und Architektur fest. Die Runtime-Vorgabe beschreibt die sichtbare Folge als „rekonstruierbar aus: canonical_state, mirror_flag“. Das gilt auch für den Live-Zustand. M1 zeigt während des Drags eine Einfügelinie bei stabiler Kartenreihe. [Baseline](../../../demo/m1/baseline.md) · [Runtime-Vertrag](SNAPSHOT-CANONICAL-SEMANTIC-RUNTIME-001.md) · [A01](../20_decisions/SNAPSHOT-M1-ADR-001.md) · [A02](../20_decisions/SNAPSHOT-M1-ADR-002.md) · [A03](../20_decisions/SNAPSHOT-M1-ADR-003.md)

Der historische Policy-Input-Vertrag markiert die frühere Autorität von `state_real` für die Runtime ausdrücklich als ersetzt. Für die M1-Lösungserkennung gilt die [kanonische Runtime-Semantik](SNAPSHOT-CANONICAL-SEMANTIC-RUNTIME-001.md).

## 1. Komponenten und Zuständigkeit

| Komponente | Verantwortung |
| --- | --- |
| PySide6-GUI | Einen unveränderlichen Snapshot zeichnen, Zugzähler und Status anzeigen. Karten, Blockauswahl, Mausgesten und Einfügelinie verwalten. Beim Drag-Start Quelle, Blocklänge und Versionspaar des sichtbaren Snapshots festhalten. Beim gültigen Drop die sichtbare Lücke in einen Einfügeindex der Restfolge übersetzen. |
| Controller | Partie, kanonischen `GameState`, Anzeigeflag, Status, Partie-ID und Revision verwalten. Befehle validieren, Engine-Aufrufe orchestrieren und jeweils einen neuen konsistenten Partiestand veröffentlichen. Die sichtbare Folge bei der Ausgabe ableiten. |
| Engine | Kartenmodell, Ziehung aus dem Standarddeck, Blockzugmechanik, Zählung und Historie, Kanonisierung und fachliche Lösungserkennung bereitstellen. |

Die GUI hält ihren letzten `GameViewState` und daraus abgeleitete Grafikobjekte. Während eines Drags bleiben Kartenidentitäten und Positionen dieses Snapshots erhalten. Der Drop sendet einen Befehl. Die Ansicht übernimmt die Reihenfolge aus dem bestätigten Snapshot. Der Controller verwendet bei neuen Partien und bestätigten Zügen den bestehenden Kern. Scoring, Partiepersistenz und Replay liegen außerhalb des M1-Vertrags. [Kartenansicht](../../../../m1_desktop/cards.py) · [Baseline §1](../../../demo/m1/baseline.md#1-ziel-und-umfang)

## 2. Schnittstelle

### Controller → GUI

`GameViewState` ist ein unveränderlicher Werttyp. Alle Felder sind unveränderlich, einschließlich der Tokens im Kartentupel. Eine gefrorene Dataclass kann die Struktur abbilden.

| Feld | Typ und Garantie |
| --- | --- |
| `visible_cards` | `core.domain_types.Hand`, also `tuple[Token, ...]`, mit zehn unterschiedlichen `Token`-Paaren in sichtbarer Links-nach-rechts-Reihenfolge. Für `Token = (color_id, value_id)` gilt `color_id ∈ 0…3` und `value_id ∈ 0…7`. Die GUI zeichnet `value_id + 1` und wählt die RGB-Palette nach `color_id`. |
| `move_count` | `int ≥ 0`, direkt aus `GameState.moves`. |
| `status` | `GameStatus` mit exakt `PLAYING`, `SOLVED` und `PERFECT`. Die beiden letzteren Werte beenden die Partie. |
| `game_id` | Undurchsichtiger `str`, bei jedem erfolgreichen Neustart frisch, auch bei gleicher Starthand. |
| `revision` | `int ≥ 0`, für jede Partie ab 0. Jeder bestätigte Zug erhöht die Revision exakt um eins. Die Revision identifiziert gemeinsam mit `game_id` den Stand, auf den sich eine Aktion bezieht. |

`GameViewState` verwendet `Hand` und `Token` direkt. Die GUI bekommt die sichtbare Folge als Tupel innerhalb dieses eingefrorenen Werttyps. [Domänentypen](../../../../core/domain_types.py#L3) · [Controller](../../../../m1_controller.py)

### GUI → Controller

```text
new_game() -> GameViewState
submit_move(
    start_index: int,
    block_length: int,
    insertion_index: int,
    game_id: str,
    revision: int
) -> GameViewState | None
```

`new_game()` liefert den veröffentlichten Startzustand. `submit_move()` liefert beim Erfolg den veröffentlichten Folgezustand. `None` bedeutet reguläre Ablehnung ohne Zustandsänderung, etwa bei einer alten Revision, einem No-op oder einer beendeten Partie. Technische Fehler gehen an den Fehlerpfad der Anwendung. Die GUI hält sich bei einer Ablehnung an ihren letzten maßgeblichen Snapshot. Keine der beiden Operationen nimmt eine Kartenliste oder die aktuelle GUI-Auswahl entgegen.

## 3. Koordinaten und Übergabe

Die Indizes beziehen sich auf die beim Drag-Start sichtbare Folge. Sei `n = len(visible_cards)`, `s = start_index` und `L = block_length`. Der Block enthält die Positionen `s` bis `s + L - 1`. Die GUI zählt eine Lücke `g` in der **ursprünglichen** Reihe von `0` vor der ersten bis `n` nach der letzten Karte. Das Argument `d = insertion_index` ist dagegen der **0-basierte Einfügeindex nach Entnahme** des Blocks, also die Anzahl verbliebener Karten links vom eingesetzten Block.

| Position der sichtbaren Lücke | Übersetzung |
| --- | --- |
| `0 ≤ g < s` | `d = g` |
| `s < g < s + L` | Lücke im bewegten Block. Keine Markierung, kein Befehl. |
| `g = s` oder `g = s + L` | Beide Randlücken entsprechen `d = s`. No-op, kein Befehl. |
| `s + L < g ≤ n` | `d = g - L` |

Außerhalb der Ablagezone entsteht keine gültige Lücke. Beispiel mit zehn Karten und Block `[C D]` aus `A B C D E F G H I J` bei `s = 2, L = 2`. `g = 0` wird zu `d = 0`, `g = 7` vor H zu `d = 5`, und `g = 10` zu `d = 8`. Bei Auswahl der ganzen Reihe sind nur innere Lücken oder No-op-Randlücken erreichbar. Der Controller prüft die bereits umgerechneten Koordinaten erneut.

Bei gesetztem Mirror-Flag werden **Quelle und Restfolgenziel** gespiegelt. `s_c = n - L - s`, `d_c = n - L - d`. Die Länge bleibt gleich. Ohne Flag gilt `s_c = s`, `d_c = d`. Für die Engine ergibt sich das 1-basierte Tupel `tuple(range(s_c + 1, s_c + L + 1))` und der Shift `d_c - s_c`. Ein Tupel mit `10` adressiert die zehnte Karte eindeutig. `mirror_move()` führt die Spiegelung aus. Die Formeln definieren die erwartete Abbildung und dienen als Testreferenz. [Zugspiegelung](../../../../core/mirror.py#L28) · [Blockmechanik](../../../../core/mechanics.py#L5)

## 4. Zustandsübergänge

### Neue Partie

Der Controller verwendet `generate_state(seed, {"cards": 10, "rules": RULES_STD})` mit einem frischen Zufallskandidaten pro Versuch. Der Generator baut ein frisches Standarddeck auf und zieht ohne Zurücklegen. Der Controller kanonisiert den Kandidaten mit `canonicalize(raw_state)` und wertet auf dem kanonischen Ergebnis die beiden Statusfeatures aus. Gelöste oder perfekte Kandidaten werden verworfen. Ein Kandidat gelangt bei beiden Flags `False` als `PLAYING` mit dem von `canonicalize()` gelieferten Startflag `f`, neuem `game_id`, Revision 0 und Zugzähler 0 zur GUI. Dadurch entspricht die initiale sichtbare Reihenfolge der gezogenen Reihenfolge. Bis zur Veröffentlichung bleibt eine etwaige frühere Partie vollständig gültig. [Generator](../../../../core/repro.py#L134) · [Deck und Ziehung](../../../../core/state_model.py#L5) · [Kanonisierung](../../../../core/policy_canonicalization.py#L16)

### Move verarbeiten

1. **Partie und Revision prüfen.** Ein installierter Partiestand ist Voraussetzung. Das übermittelte Paar `(game_id, revision)` muss mit diesem Stand übereinstimmen. Die ID ist ein String, die Revision eine nichtnegative Ganzzahl ohne Bool-Werte. Eine kanonische Zustands-ID oder der Seed kann bei verschiedenen Situationen übereinstimmen und ersetzt das Paar nicht.
2. **Status und Parameter prüfen.** Status muss `PLAYING` sein. `s`, `L` und `d` müssen Ganzzahlen sein, Bool-Werte zählen hier nicht. Es gelten `1 ≤ L ≤ n`, `0 ≤ s ≤ n - L`, `0 ≤ d ≤ n - L` und `d ≠ s`. Für den ganzen Block ist nur `s = d = 0` möglich und damit kein Zug. Bei eindeutigen Karten ändert jeder mechanisch zulässige Zug mit `d ≠ s` die sichtbare Reihenfolge.
3. **Koordinaten in die Engine-Orientierung überführen.** Für `f = True` `mirror_move({"src_idx": s, "dst_idx": d, "length": L}, n_tokens=n)` verwenden. Aus den kanonischen Koordinaten Blocktupel und Shift ableiten. Das Koordinaten-Dictionary enthält keine Sequenz- oder Historienfelder.
4. **Engine-Zug vorbereiten.** `apply_block_move(C.seq, block, shift)` liefert die mechanische Folge `U` und die Effektdaten. Daraus `Move(n=C.moves + 1, **effect)` bilden. `Move.n` ist die Zugnummer, bei einem Legal-Move-Dictionary ist `n` die Handgröße. Auf einer abgegrenzten Kopie von `C` mit eigener Historienliste `commit(U, move)` ausführen. Beispielsweise trennt `dataclasses.replace(C, move_history=C.move_history.copy())` die Liste. Der gespeicherte Move beschreibt den Übergang von `C.seq` zu `U`. `Move.after` enthält damit die mechanische Folge vor der abschließenden Kanonisierung.
5. **Nachfolger kanonisieren.** `canonicalize(candidate)` liefert `C_neu, q`. Es erhält den erhöhten Zähler und überführt den neuen Historieneintrag in die bestehende kanonische History-Form. Der veröffentlichte Zustand samt Historie wurde bis dahin nicht mutiert.
6. **Anzeigeflag fortschreiben.** `f_neu = f ^ q`. `q` zeigt die Umkehrung von `U` bei dieser Kanonisierung an. Es beschreibt damit einen Orientierungswechsel relativ zur Eingabe. Das bisherige Live-Flag bleibt für die XOR-Berechnung erforderlich.
7. **Fachlichen Status bestimmen.** `FeatureEngine.eval_many(C_neu, ("a_is_solved", "a_is_perfect"))` auswerten. Bei gesetztem Perfect-Flag `PERFECT` liefern, sonst bei gesetztem Solved-Flag `SOLVED`, sonst `PLAYING`. Auch fehlende Farben und richtungsneutrale Einzelfarbblöcke laufen über dieselben Features.
8. **Gemeinsam übernehmen.** Vor der Übernahme muss die geprüfte Partie und Revision weiterhin aktuell sein. Diese Bedingung muss mit der Veröffentlichung unteilbar sein. Kanonischer Zustand samt Historie und neuem Zähler, `f_neu`, Status und `revision + 1` werden als eine Einheit veröffentlicht. `game_id` bleibt innerhalb der Partie gleich. Hier liegt der Commit des Controllers.
9. **Snapshot aus dem übernommenen Stand ableiten.** Bei `f_neu = False` ist `visible_cards = C_neu.seq`, andernfalls `visible_cards = mirror_seq(C_neu.seq)`. Zähler, Status, ID und Revision stammen aus demselben übernommenen Stand. Die Anzeige räumt die Auswahl auf und zeichnet den Snapshot.

Mechanischer Zug und Spiegelung kommutieren bei gespiegelten Koordinaten. Im mechanischen Nachfolger `U` liegt die Spielerfolge daher weiterhin um `f` gespiegelt vor. Die Kanonisierung führt die zusätzliche eventuelle Spiegelung `q` ein. Die Projektion mit `f ^ q` stellt genau die sichtbare Folge wieder her, auch wenn der Flagwert bei mehreren Zügen wiederholt wechselt. `CanonicalHistoryEntry.mirrored_from_real` bezieht sich auf den jeweiligen Move-Eingang. Es ist kein Feld für die aktuelle Spielerorientierung. [Kanonische Historie](../../../../core/policy_canonicalization.py#L7) · [Controller-Spiegeltests](../../../../tests/test_m1_controller.py#L97)

## 5. Fehler, Abbruch und Zustellung

| Situation | Verhalten |
| --- | --- |
| Drop außerhalb, No-op-Lücke, ganze Reihe | Die GUI entfernt die Drag-Markierung und sendet keinen Befehl. Die beim Abbruch bestehende Auswahl bleibt. Ein zuvor begonnener Einzel-Drag außerhalb der alten Auswahl hat diese bereits gelöscht. |
| Ungültige Parameter, veraltete ID oder Revision, Partie beendet | Reguläre Ablehnung. Folge, Historie, Zähler, Status, Flag und Revision bleiben aus Sicht dieses Befehls unverändert. |
| Derselbe Move wird zweimal zugestellt | Wenn die erste Zustellung erfolgreich war, ist die zweite mit derselben Revision veraltet. Auch zwei gleichzeitig geprüfte Befehle für denselben Stand dürfen höchstens einmal veröffentlichen. |
| Neustart während eines Drags | Die GUI bricht den Drag beim Neustart ab und räumt mit dem neuen Snapshot die alte Auswahl auf. Ein schon eingereichter oder verspätet zugestellter Drop trägt das ursprüngliche Versionspaar. Hat der Neustart veröffentlicht, kann dieser Drop die neue Partie nicht verändern. |
| Unterbrechung vor Veröffentlichung | Die Kandidatenberechnung ist isoliert. Eine Mechanik-, Kanonisierungs- oder Statusausnahme lässt den bisherigen Spielstand vollständig erhalten. Wurde unterdessen ein anderer Stand veröffentlicht, wird der vorbereitete Kandidat verworfen. |
| Unterbrechung nach Veröffentlichung | Der Zug ist samt Revision bereits übernommen. Eine Wiederholung mit dem ursprünglichen Versionspaar erhöht den Zähler nicht erneut. Die Anzeige kann aus dem veröffentlichten Stand erneut abgeleitet werden. Verzögerte Antworten dürfen einen bereits neueren oder durch Neustart ersetzten Snapshot nicht überschreiben. |
| Endzustand | Nach dem abschließenden Zug werden Endzustand, Zähler und sichtbare Folge zusammen angezeigt. Weitere Moves werden abgewiesen. `new_game()` ist weiterhin möglich. |

Ein Klick auf freie Fläche, eine neue Blockauswahl und die laufende Einfügemarkierung betreffen nur die GUI. Die GUI bindet einen Drop an die Version, auf der der Drag begann. Ein Versionswechsel durch einen anderen bestätigten Befehl beendet diesen Drag lokal. Die Controller-Prüfung ist auch dann Pflicht, wenn die GUI bereits aufräumt.

## 6. Vorhandene APIs und erforderliche Adapterarbeit

| Vorhandene API | Verwendung in M1 |
| --- | --- |
| `core.repro.generate_state(seed: int, config: dict[str, object] \| None) -> GameState`, intern `Deck.standard(rules)` und `GameState.new_hand(deck, *, rules, cards=10, seed=None)` | Aufbauen jeder Kandidatenhand. Controller ergänzt die kanonische Startzulassung und den Veröffentlichungsrahmen. [Generator](../../../../core/repro.py#L134) · [Zustandsaufbau](../../../../core/state_model.py#L106) |
| `core.mirror.mirror_move(move, n_tokens=None, n=None)` und `mirror_seq(seq)` | Koordinaten beziehungsweise Anzeigefolge transformieren. Beim Dictionary werden zusätzliche Felder nicht mitgespiegelt. Das Live-Flag liegt im Controller. [Zug- und Folgespiegelung](../../../../core/mirror.py#L5) |
| `core.mechanics.apply_block_move(seq: Hand, blk: object, shift: int) -> tuple[Hand, dict[str, object]]` | Reine Mechanik mit Engine-seitiger Validierung und Effektdaten. Controller übersetzt den sichtbaren Befehl und ordnet bewusst das Ergebnis einem `Move` zu. Die Sortierung von `GameState.legal_moves()` hat Policy-Zweck. Die ganze Kandidatenliste ist für einen eingereichten Einzelbefehl entbehrlich. [Mechanik](../../../../core/mechanics.py#L20) · [Legal-Move-Sortierung](../../../../core/legal_moves.py#L54) |
| `Move`, `GameState.commit(new_seq: Hand, move: Move) -> None` und `canonicalize(state: GameState) -> tuple[GameState, bool]` | Historie und Zugzählung auf dem Kandidaten wiederverwenden. `commit()` prüft weder Zuglegalität noch Spielende. `canonicalize()` erzeugt einen neuen Zustand und liefert `q`, speichert das Live-Flag aber nicht. [Move und Commit](../../../../core/state_model.py#L34) · [Kanonisierung](../../../../core/policy_canonicalization.py#L16) |
| `FeatureRegistry()`, `register_feature_list(registry, ALL_FEATURES)`, `FeatureEngine(registry)`, `eval_many(state, fids)` | Bestehende Registry aufbauen und die beiden Status-IDs samt ihren Abhängigkeiten auswerten. `eval_many()` überlässt die Kanonisierung dem Aufrufer. Der Controller bildet die beiden Ergebnisse auf genau einen Anzeigestatus ab. [Feature-API](../../../../features/feature_engine.py#L270) · [Registrierung](../../../../features/feature_engine.py#L407) · [SOLVED](../../../../features/a_features.py#L828) · [PERFECT](../../../../features/a_features.py#L908) |

Der Adapter prüft den Startkandidaten, übersetzt den sichtbaren Auftrag in Engine-Koordinaten, bereitet den isolierten Übergang vor, schützt den Commit und projiziert die Ansicht. A01 trägt die Wiederverwendung des Kerns und seiner Architekturgrenzen. [Controller](../../../../m1_controller.py) · [ADR A01](../20_decisions/SNAPSHOT-M1-ADR-001.md)

## 7. Testanforderungen und Nachweise

| Fall | Testbeleg | Vertragsanforderung |
| --- | --- | --- |
| Start, Neustart, fehlende Farben | [Controller-Starttests](../../../../tests/test_m1_controller.py#L35) | Kontrollierte Folge aus gelöstem, perfektem und ungelöstem Kandidaten. Nur den letzten veröffentlichen, auch mit fehlender Farbe. Revision und Zähler 0, frische ID bei erneut identischem Blatt, vollständige sichtbare Startfolge in beiden Orientierungen. |
| Anfang, Ende, Position 10, ganzer Block, No-op, Grenzen | [Drop-Tests](../../../../tests/test_m1_desktop.py#L165) | Viewport-Gesten an die tatsächliche Controller-Schnittstelle anbinden. Exakte `g → d`-Argumente, beide Seiten des Blocks, Position 10 und ungültige Typen sowie untere und obere Grenzen prüfen. Bei Ablehnung alle verbindlichen Felder vergleichen. |
| Fehlende Farben, Priorität und abgeschlossene Partie | [Endzustands-Tests](../../../../tests/test_m1_controller.py#L171) | Mit gespiegelten M1-Moves je `SOLVED` und `PERFECT` erreichen. Bei beiden Flags muss die Anzeige `PERFECT` heißen. Weitere Moves sperren, danach Neustart in `PLAYING`. |
| Mehrfache Orientierungswechsel | [Orientierungswechsel](../../../../tests/test_m1_controller.py#L97) | Alle vier Flagübergänge im echten Controller prüfen. Nach jedem Zug die gesamte sichtbare Folge mit der erwarteten Folge vergleichen. Revision, Zugzähler und kanonische Historie prüfen. |
| Doppelte und verspätete Zustellung, Neustart beim Drag | [Neustart und doppelte Zustellung](../../../../tests/test_m1_desktop.py#L311) | Dasselbe Versionspaar zweimal zustellen, danach einen alten Befehl nach Neustart erneut zustellen, auch wenn das Startblatt identisch ist. Einen realistisch simulierten Qt-Drag vor dem Neustart beginnen und danach loslassen. Jeweils die vollständige neue Partie verifizieren. |
| Unterbrechung zwischen Validierung und Commit | [Controller-Fehlerpfade](../../../../tests/test_m1_controller.py#L231) und [GUI-Fehlerpfade](../../../../tests/test_m1_desktop.py#L372) | Fehler vor Veröffentlichung in Mechanik, Kanonisierung und Statusauswertung injizieren. Zusätzlich eine Revision oder Partie zwischen Prüfung und Veröffentlichung überholen lassen. Auf ganze Zustandsinvarianten und höchstens einen erfolgreichen Commit prüfen. Bei unterbrochener Antwort denselben Auftrag erneut schicken und den aktuellen Snapshot ableiten. |

[M1-Nachweismatrix](../../../demo/m1/nachweise.md#ak-01-bis-ak-17) · [Kanonisierungstests](../../../../tests/test_canonical_policy_architecture.py) · [Chiralitätstests](../../../../tests/test_chirality_invariants.py#L86) · [Perfect-Semantik](../../../../tests/test_a_is_perfect_semantics.py#L194)

## 8. Implementierungsstand und native Prüfung

Der Controller setzt den veröffentlichten Partiestand gemeinsam unter einem Lock.
Die GUI kann bei unklarer Zustellung den aktuellen Snapshot über `current_view()`
lesen. Die native Prüfung von Maus und Trackpad, Loslassen außerhalb des Fensters
und Display-Skalierung bleibt ein eigener Abnahmeschritt. [Controller](../../../../m1_controller.py) · [M1-Demonstration](../../../demo/m1/README.md)
