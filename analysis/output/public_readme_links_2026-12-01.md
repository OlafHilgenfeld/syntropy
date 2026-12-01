# Fallstudien und README-Links

## Ergebnisse

- Die Zustandsraumanalyse verlinkt den interaktiven RealState-Graphen auf Port 8765. Der Link öffnet die vorhandene lokale Vorschau, solange deren Server läuft.
- Fallstudie A heißt „Breitensuche bis `n=12`“. Ihr Inhalt folgt. Zustandsraumanalyse, multidimensionale Featureanalyse und Spiegelinvarianz stehen jetzt unter B, C und D. Die Ordner, die Portfolio-Verweise und die Pfade in beiden Diagrammgeneratoren wurden entsprechend angepasst.
- Zehn fehlerhafte README-Verweise wurden korrigiert. Die Zustandsraumanalyse verweist auf die vorhandene Tabelle für Koordinaten und Signaturklassen. Die Featureanalyse verweist auf die Layer-Deklaration im Feature-Register. Die Haupt-README führt zur lokalen Zugmechanik und zur Startanleitung.

## Prüfstatus

- Grün · Alle acht READMEs geprüft. 43 Repository-Verweise, darunter sieben mit Abschnittsanker, und zwei lokale HTTP-Verweise waren erreichbar. Beide Browserziele lieferten HTTP 200. Der Graphserver lieferte zusätzlich die zwölf Rollen-Exporte und die Heatmap-Daten.
- Grün · `pytest -q -n auto` mit Python 3.10.6 und `QT_QPA_PLATFORM=offscreen`. 222 bestanden, 21 übersprungen. Die Tests gaben Abhängigkeitswarnungen von Matplotlib und Pyparsing aus.
- Grün · Beide Diagrammgeneratoren liefen mit einem temporären Ausgabeziel. `git diff --check` war ohne Befund.
- Grün · Nach Freigabe wurden sechs Snapshot-Linkpfade aktualisiert. Alle sechs Ziele und die drei Abschnittsanker wurden geprüft. Der Dateivergleich bestätigt ausschließlich Pfadänderungen in den Snapshots.
- Benchmark entfällt.

## Entscheidungen und offene Punkte

- Die zuvor aus der Portfolioübersicht entfernte Optimierungsstudie behält ihren Ordner `D-optimierung`.
- Für die Browser-Demos wurden die vorhandenen lokalen Vorschauen geprüft. Die Links setzen den jeweiligen lokalen Server voraus.
