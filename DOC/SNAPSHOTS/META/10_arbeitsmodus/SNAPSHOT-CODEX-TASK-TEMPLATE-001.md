ID: SNAPSHOT-CODEX-TASK-TEMPLATE-001
Version: v1.0
Status: aktiv
Pfad: SNAPSHOTS/META/10_arbeitsmodus/
Datum: 2026-05-12
Kategorie: Arbeitsmodus

Bezug:
- [ARBEITSMODUS-CODEX-TASK-VALIDIERUNG-001](ARBEITSMODUS-CODEX-TASK-VALIDIERUNG-001%20v2.0.md)
- `SNAPSHOT-CODEX-TASK-AUTO-001`
- [SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001](../../SYSTEM/10_architecture/SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001.md)
- `SNAPSHOT-ARBEITSMODUS-POLICY-FASTPATH-TASKS-001`

Zweck:
Dieser Snapshot definiert das verpflichtende operative Grundtemplate für alle zukünftigen Codex-Tasks im Projekt SYNTROPY.

Der Snapshot standardisiert:
- die Struktur von Codex-Tasks,
- die verpflichtende Operationalisierung von Snapshot-Regeln,
- die interne Validierung vor Ausgabe,
- die explizite Ableitung konkreter Arbeitsregeln aus deklarativen Snapshots,
- die Vermeidung impliziter oder vergessener Projektregeln.

Problem:
Bloße Snapshot-Referenzen reichen nicht zuverlässig aus, um sicherzustellen, dass alle operativen Konsequenzen korrekt im Codex-Task umgesetzt werden.

Insbesondere können:
- Testregeln,
- FastPath-Regeln,
- Legacy-Erhalt,
- Parallelisierungsregeln,
- Architekturregeln,
- Policy-Sonderregeln

zwar referenziert, aber nicht vollständig operationalisiert werden.

Regel:
Jeder zukünftige Codex-Task muss:
- dieses Template strukturell einhalten,
- konkrete operative Ableitungen aus referenzierten Snapshots formulieren,
- den Validierungsblock vollständig ausfüllen,
- bei Nicht-Konformität vor Ausgabe intern neu generiert werden.

Verpflichtende Template-Struktur:

TASK:
- kurzer präziser Titel

STATUS:
- offen
- in arbeit
- blockiert
- abgeschlossen

PRIORITÄT:
- niedrig
- mittel
- hoch
- kritisch

PROJEKT:
- verpflichtend angeben

KONTEXT:
- fachlicher und technischer Ausgangspunkt

VERBINDLICHE SNAPSHOTS:
- alle relevanten Snapshots explizit referenzieren

KONKRETE ABLEITUNGEN AUS DEN SNAPSHOTS:
Für jeden referenzierten Snapshot verpflichtend:
- konkrete operative Konsequenzen formulieren
- keine bloßen Verweise ohne Operationalisierung

Beispiel:
- Aus [SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001](../../SYSTEM/10_architecture/SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001.md) folgt:
  - pytest muss mit multiprocessing ausgeführt werden
  - FastPath-Regeln sind verpflichtend
  - deterministische Parallelisierung erhalten

ZIEL:
- eindeutiges Ziel formulieren

NICHT-ZIELE:
- explizit ausschließen, was nicht geändert werden soll

UMSETZUNG:
- konkrete Arbeitsschritte
- keine rein abstrakten Beschreibungen

ARCHITEKTURREGELN:
- bestehende DAG-/Layer-/Registerregeln einhalten
- keine unnötige Redundanz
- keine verdeckten Semantikänderungen
- Legacy explizit erhalten, falls gefordert
- keine typing-Imports
- built-in Generics verwenden
- jede neue Funktion mit kurzer Ein-Satz-Docstring

TESTS:
Verpflichtend:
- gezielte Semantiktests
- Regressionstests
- DAG-/Registervalidierung

Standard (verpflichtend):
- pytest -q -n auto

Falls Tests nicht parallelisierbar:
- explizit markieren
- begründen
- separat ausführen

ABBRUCHBEDINGUNGEN:
- widersprüchliche Snapshot-Regeln
- nicht operationalisierbare Anforderungen
- nicht erhaltbare Legacy-Semantik
- verletzte DAG-/Registerregeln
- unerwartete Architekturfolgen

ABSCHLUSSBERICHT:
Verpflichtend:
- geänderte Dateien
- neue/geänderte Features
- entfernte Features
- Semantik geändert: ja/nein
- Legacy erhalten: ja/nein/nicht relevant
- Tests grün: ja/nein
- ausgeführter Testbefehl
- offene Risiken

VALIDIERUNG VOR AUSGABE:
Jeder Codex-Task muss vor Ausgabe intern gegen folgende Punkte geprüft werden:

- Arbeitsmodus-Snapshots explizit referenziert: ja/nein
- Operative Konsequenzen aus Snapshots konkret umgesetzt: ja/nein
- FastPath relevant: ja/nein
- pytest -q -n auto enthalten: ja/nein
- Policy-Implementierung betroffen: ja/nein
- Falls Policy betroffen:
  - [SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001](../../SYSTEM/10_architecture/SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001.md) referenziert: ja/nein
  - `SNAPSHOT-ARBEITSMODUS-POLICY-FASTPATH-TASKS-001` referenziert: ja/nein
  - konkrete FastPath-Ableitungen umgesetzt: ja/nein
- Redundanzprüfung durchgeführt: ja/nein
- Legacy-/Semantikerhalt geprüft: ja/nein
- Testbefehl korrekt: ja/nein
- Nicht-konform = Task neu generieren: ja

Verbindliche Erkenntnis:
Deklarative Snapshot-Regeln allein sind nicht ausreichend zuverlässig.

Zwischen:
- Snapshot-Regel
und
- operativem Codex-Task

existiert eine fehleranfällige Übersetzungsschicht.

Diese muss durch:
- explizite Operationalisierung
und
- verpflichtende Validierung

gehärtet werden.

Folge:
Alle zukünftigen Codex-Tasks müssen:
- deklarative Regeln
- plus konkrete operative Konsequenzen
- plus Validierungsprüfung

enthalten.
