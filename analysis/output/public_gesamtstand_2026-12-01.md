# Öffentlicher Gesamtstand

Der Branch `codex/public-gesamtstand` fasst den bisherigen M1-Commit und den offenen Arbeitsstand ab `58f6773` zusammen. Enthalten sind die M1-Oberfläche, die Änderungen an README und Portfolio, das CanonicalState-Diagramm mit beiden Verweisen, das reduzierte Feature-Register mit Laufzeit und Tests sowie die beiden vorhandenen Berichte.

Die 30 übernommenen Dateien wurden mit der Sicherung des Arbeitsstands abgeglichen. Der Git-Diff ist frei von Whitespace-Fehlern. Die bisherigen Branches `codex/m1-hand-status` und `codex/public-feature-register` zeigen weiterhin auf `1908427`. Das Forschungsrepo war von der Zusammenführung ausgenommen. Es wurde kein Benchmark durchgeführt.

Die vollständige Testsuite lief mit Python 3.10.6 und Qt Offscreen. `pytest -q -n auto` ergab 223 bestandene Tests und 15 erwartete Skips.
