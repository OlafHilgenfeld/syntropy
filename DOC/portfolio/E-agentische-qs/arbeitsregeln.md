# Arbeitsregeln für prüfbare Änderungen

## Verbindliche Arbeitsmodus-Snapshots

- **Snapshot-Disziplin.** Entwürfe entstehen im Denkraum. Ein Snapshot hält den verbindlichen Systemstand fest und braucht einen gültigen Header sowie eine eindeutige Ablage. [Snapshot-Disziplin v1.1](../../SNAPSHOTS/META/10_arbeitsmodus/SNAPSHOT-SYSTEM-SNAPSHOT-DISZIPLIN-001.md)
- **Task-Template.** Der Auftrag leitet konkrete Arbeitsschritte aus den relevanten Snapshot-Regeln ab und nennt Tests sowie Abbruchbedingungen. Der Abschlussbericht hält die Ausführung und ihre Nachweise fest. [Codex-Task-Template v1.0](../../SNAPSHOTS/META/10_arbeitsmodus/SNAPSHOT-CODEX-TASK-TEMPLATE-001.md)
- **Task-Validierung.** Vor der Ausgabe prüft ChatGPT den Auftrag gegen das Template und kontrolliert, ob die Regeln in überprüfbare Schritte übersetzt sind. Nicht konforme Aufträge werden überarbeitet und erneut geprüft. [Codex-Task-Validierung v2.0](../../SNAPSHOTS/META/10_arbeitsmodus/ARBEITSMODUS-CODEX-TASK-VALIDIERUNG-001%20v2.0.md)

Die Verweise auf Task-Auto und den gesonderten Policy-/FastPath-Arbeitsmodus sind in den Snapshot-Kopien als IDs erhalten. [Auswahlindex](../../SNAPSHOTS/META/SNAPSHOT_INDEX.md)

## Anwendung im Projekt

1. Die geltenden Anforderungen und vorhandenen Schnittstellen vor der Änderung lesen. Eine widersprüchliche Fachregel explizit dokumentieren und durch die zuständige Person entscheiden lassen.
2. Tests auf das beobachtbare Verhalten und dessen Eingaben zurückführen. Bei Optimierungen Vergleichswerte aus der bestehenden Referenzsemantik ableiten.
3. Kleine, deterministische Beispiele verwenden. Eingaben, Seeds, Befehle, erwartete Ausgaben und tatsächliche Ergebnisse zusammen benennen.
4. Normale Prüfungen ohne Golden-Schreibmodus laufen lassen. Ein vorgeschlagenes Update der Referenzdaten braucht einen eigenen Auftrag und eine Begründung.
5. Befunde, Änderungen, offene Entscheidungen und Prüfergebnisse in einem Abschlussbericht festhalten. Freigabeentscheidungen nur mit dem jeweiligen Beleg zuordnen.

Der Auswahlindex ist ein kleines Prüfbeispiel. Pflichtfelder und deren Format lassen sich maschinell prüfen. Eine Änderung am fachlichen Inhalt braucht zusätzlich die passenden fachlichen Tests oder eine dokumentierte Entscheidung. [Validator-Fallstudie](README.md) · [FastPath-Vergleich](../D-optimierung/README.md)
