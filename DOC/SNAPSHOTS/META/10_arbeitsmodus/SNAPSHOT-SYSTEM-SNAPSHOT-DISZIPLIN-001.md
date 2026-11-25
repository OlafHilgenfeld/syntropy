ID: SNAPSHOT-SYSTEM-SNAPSHOT-DISZIPLIN-001
Version: v1.1
Status: aktiv
Datum: 2026-04-28

Titel:
Snapshot-Disziplin und Trennung von Denkraum und Systemzustand

KONTEXT:
Im iterativen Arbeiten mit ChatGPT und Codex entstehen Inhalte zunächst im Denkraum (Chat).
Snapshots hingegen stellen persistente, verlässliche Systemzustände dar.

Es wurde festgestellt, dass Inhalte mit SNAPSHOT-Präfix ohne vollständigen Header erzeugt wurden.
Dies führt zu Inkonsistenzen und untergräbt die Verlässlichkeit des Snapshot-Systems.

ENTSCHEIDUNG:
Der Begriff "SNAPSHOT" ist strikt reserviert für vollständig gültige, persistente Artefakte.

Ein Snapshot ist nur dann ein Snapshot, wenn er:
- einen vollständigen Header besitzt
- alle Pflichtfelder korrekt enthält
- den Ablageregeln entspricht
- in das Snapshot-System eingeordnet werden kann

Alle anderen Inhalte sind:
- Entwürfe
- Vorschläge
- Arbeitsmaterial

und dürfen NICHT als "SNAPSHOT" bezeichnet werden.

REGELN:

1. SNAPSHOT-PRÄFIX
Wenn ein Dokument mit "SNAPSHOT-" beginnt,
MUSS es vollständig regelkonform sein.

2. KEINE MISCHFORMEN
Es ist verboten, halb-formale Snapshots zu erzeugen.
Entweder:
- vollständig gültig
oder:
- klar als Entwurf gekennzeichnet

3. HEADER-PFLICHT
Jeder Snapshot MUSS enthalten:
- ID
- Version
- Status
- Datum

Optional:
- Titel

4. TRENNUNG DER EBENEN
- Chat = Denkraum (explorativ, unstrukturiert erlaubt)
- Snapshot = Systemzustand (formal, stabil, referenzierbar)

5. CODEX-REGEL
Codex darf:
- Snapshots nur im gültigen Format erzeugen
- bei Unsicherheit STOP auslösen

6. VERSTOSSBEHANDLUNG
Wenn ein Snapshot ohne Header entsteht:
- gilt er als ungültig
- darf nicht ins System übernommen werden
- muss entweder korrigiert oder verworfen werden

ABGRENZUNG:

Nicht Teil dieser Regel:
- Inhaltliche Qualität von Snapshots
- Entscheidung, ob ein Snapshot notwendig ist

Diese Regel betrifft ausschließlich die FORM.

FOLGEARBEIT:

- Integration in SNAPSHOT-ABLAGEREGELN
- optional: automatisierte Validierung (z. B. durch Skript oder Codex-Check)
- langfristig: Template-Erzwingung bei Snapshot-Erstellung

EINORDNUNG:

ABLAGEPFAD:
SNAPSHOTS/META/10_arbeitsmodus/

INDEX-EINTRAG:
# Arbeitsmodus
- [[SNAPSHOT-SYSTEM-SNAPSHOT-DISZIPLIN-001]]

BEGRÜNDUNG:
Diese Regel definiert eine grundlegende Arbeitskonvention und gehört damit zur Meta-Ebene des Projekts, nicht zur Architektur oder Projektchronologie.
