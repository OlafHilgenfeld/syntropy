ID: ARBEITSMODUS-CODEX-TASK-VALIDIERUNG-001
Version: v2.0
Status: aktiv
Pfad: SNAPSHOTS/META/10_arbeitsmodus/
Datum: 2026-05-12
Kategorie: Arbeitsmodus

Bezug:
- [SNAPSHOT-CODEX-TASK-TEMPLATE-001](SNAPSHOT-CODEX-TASK-TEMPLATE-001.md)
- `SNAPSHOT-CODEX-TASK-AUTO-001 v1.1`
- [SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001](../../SYSTEM/10_architecture/SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001.md)
- `SNAPSHOT-ARBEITSMODUS-POLICY-FASTPATH-TASKS-001`

Ersetzt:
- ARBEITSMODUS-CODEX-TASK-VALIDIERUNG-001 v1.0

Zweck:
Dieser Snapshot definiert die verpflichtende Meta-Validierungsregel für alle zukünftigen Codex-Tasks im Projekt SYNTROPY.

Der Snapshot legt fest:
- dass Codex-Tasks vor Ausgabe intern validiert werden müssen,
- dass deklarative Snapshot-Regeln operationalisiert werden müssen,
- dass nicht-validierte oder nicht-konforme Tasks nicht ausgegeben werden dürfen,
- dass die konkrete operative Struktur durch [SNAPSHOT-CODEX-TASK-TEMPLATE-001](SNAPSHOT-CODEX-TASK-TEMPLATE-001.md) definiert wird.

Grundsatz:
Ein Codex-Task gilt nicht als valide, nur weil relevante Snapshots referenziert wurden.

Zwischen:
- deklarativer Regel
und
- operativer Taskumsetzung

existiert eine fehleranfällige Übersetzungsschicht.

Diese muss verpflichtend validiert werden.

Regel:
Jeder Codex-Task muss vor Ausgabe intern geprüft werden auf:

- vollständige Snapshot-Referenzierung,
- korrekte operative Ableitung aus den referenzierten Snapshots,
- vollständige Umsetzung relevanter FastPath-/Policy-Regeln,
- korrekte Testregeln,
- unnötige Redundanz,
- unbeabsichtigte Semantikänderungen,
- korrekten Legacy-Erhalt,
- strukturelle Konsistenz.

Nicht-konforme Tasks:
- dürfen nicht ausgegeben werden,
- müssen intern verworfen werden,
- müssen vor Ausgabe neu generiert werden.

Verpflichtende Operationalisierung:
Die konkrete operative Struktur aller Codex-Tasks wird durch:

- [SNAPSHOT-CODEX-TASK-TEMPLATE-001](SNAPSHOT-CODEX-TASK-TEMPLATE-001.md)

festgelegt.

Dieser Snapshot definiert insbesondere:
- Pflichtsektionen,
- Validierungsblock,
- operative Snapshot-Ableitungen,
- Testregeln,
- Abschlussberichte,
- FastPath-Regeln,
- Nicht-Konformitätsbehandlung.

Verbindliche Erkenntnis:
Bloße Snapshot-Referenzen sind nicht ausreichend zuverlässig.

Snapshots sind:
- deklarative Wissens- und Regelquellen.

Codex-Tasks sind:
- operative Arbeitsaufträge.

Die Übersetzung zwischen beiden Ebenen muss explizit validiert werden.

Folge:
Jeder Codex-Task muss:
- relevante Snapshots referenzieren,
- deren operative Konsequenzen explizit formulieren,
- gegen das gültige Task-Template validiert werden,
- bei Nicht-Konformität neu generiert werden.

Spezialregel FastPath:
Falls ein Task:
- Policies,
- Feature-Architektur,
- Feature-DAG,
- Parallelisierung,
- deterministische Ausführung,
- Batch-/Policy-Analysen

betrifft, gelten zusätzlich:
- [SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001](../../SYSTEM/10_architecture/SNAPSHOT-ARCHITEKTUR-MATRIX-FASTPATH-CLOSEOUT-001.md)
- `SNAPSHOT-ARBEITSMODUS-POLICY-FASTPATH-TASKS-001`

als verpflichtend operationalisierungspflichtig.

Verpflichtende Konsequenz:
FastPath-relevante Tasks müssen:
- multiprocessing-Testpfade korrekt verwenden,
- deterministische Parallelisierung erhalten,
- relevante Testbefehle explizit operationalisieren.

Statusregel:
Nicht-validierte Codex-Tasks gelten arbeitsmodusseitig als nicht-konform.
