# Öffentliches Feature-Register

## Auswahl und Umsetzung

- Das Register von `syntropy-public` enthält 47 der bisherigen 103 Einträge. 29 stammen aus öffentlichen Beispielen einschließlich der M1-Statusanzeige und des P-Kernsets, aus den Histogrammspalten und aus den Zielgrößen der in den Histogrammen gezeigten Feature-Pusher. 14 Einträge ergänzen Berechnungsabhängigkeiten und vier weitere erhalten die dokumentierten Interpretationsbedingungen.
- Die 47 YAML-Einträge stimmen inhaltlich mit dem bisherigen öffentlichen Register überein. Die zur Laufzeit registrierten Python-Implementierungen entsprechen dem Auszug. Ihre Berechnungsformeln und die kanonische Zustandsorientierung bleiben erhalten.
- Zwei Diagnose-Policies für die aus dem Register entfernten Zielgrößen Richtungs- und Blockgrößenrepetition wurden aus dem öffentlichen Katalog und den Paketexporten entfernt. Die vier weiterhin unterstützten Diagnose-Policies nutzen Ziele im Auszug.
- Die eigenständige Auswertung der E-Features bindet die signierten Verschiebungen als Abhängigkeit der Zugdistanzen ein. Die direkten Auswertungen von Zugrichtung und Zugdistanz verwenden denselben Feature-Kontext wie die zentrale Engine. Tests für Formeln, Abhängigkeiten, Symmetrie und Determinismus prüfen den veröffentlichten Umfang. Ein Registertest prüft zusätzlich die Abdeckung der Histogrammspalten und der Policy-Ziele. Die Dokumentation beschreibt die Auswahl.

## Gates und Tests

- Auswahl und Metadaten grün. Alphabetische Sortierung, Übereinstimmung der Einträge mit der vorherigen Fassung, Deckung von YAML und Python-Registrierung sowie die Auflösung aller deklarierten Abhängigkeiten sind geprüft.
- Beispiele grün. Das Sechs-Knoten-Beispiel, die drei Zugfolgen, der Kleinversuch mit vier Rängen und das dokumentierte Spiegelbeispiel liefen im öffentlichen Checkout. Der Histogrammrenderer erzeugte in derselben Umgebung eine bytegleiche Datei zum neu gerenderten Ausgangsstand. Vier Diagnose-Policies und eine deterministische Session mit kanonischen Featurewerten wurden ausgeführt. Die direkten Auswertungen der 35 A-, E- und M-Features stimmten mit der zentralen Engine überein.
- Tests grün. `pytest -q -n auto` mit Python 3.10.6 und Qt Offscreen im öffentlichen Checkout ergab 223 bestandene Tests und 15 erwartete Skips für Merkmale ohne öffentliche Symmetrieklasse. Desktop- und Browsertests liefen mit.
- Vergleich und Formatierung grün. `git diff --check` meldete keine Fehler.
- Kein Benchmark durchgeführt.

## Entscheidungen und Abweichungen

Der zunächst in einer temporären Kopie geprüfte reine Austausch der YAML-Datei ließ die bestehende Laufzeit bereits beim Import scheitern. Nach Freigabe wurde die öffentliche Laufzeit auf den Auszug begrenzt. Es gab keinen Konflikt zwischen den maßgeblichen Snapshots. Die Arbeit liegt auf `codex/public-feature-register` im öffentlichen Checkout. Das Hauptrepo und die zuvor vorhandenen lokalen Änderungen in `syntropy-public` wurden nicht bearbeitet.
