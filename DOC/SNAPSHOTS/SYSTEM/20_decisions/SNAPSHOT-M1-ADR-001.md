ID: SNAPSHOT-M1-ADR-001
Version: v1.0
Status: aktiv
Datum: 2026-11-23

# ADR A01 · Bestehende Spielarchitektur wiederverwenden

**ADR-Status** ACCEPTED

## Kontext

M1 benötigt ein Standarddeck, zusammenhängende Blockzüge, Zugzählung und die fachliche Erkennung von `SOLVED` und `PERFECT`. Die Bestandsprüfung hat diese Bausteine im Syntropy-Kern verifiziert. Der NiceGUI-Walking-Skeleton zeigt die Grenze zwischen Oberfläche, Adapter und Engine, hat aber beim Start, bei der Spielerorientierung und bei verspäteten Aktionen bekannte Abweichungen. [M1-Baseline](../../../demo/m1/baseline.md) · [Controller](../../../../m1_controller.py)

## Entscheidung

M1 verwendet die bestehende Syntropy-Spielarchitektur. Der Controller orchestriert Partien und bestätigte Züge mit den vorhandenen Engine-APIs. Die Engine liefert das Kartenmodell, die Zugmechanik, Historie und Zählung, Kanonisierung und Lösungserkennung. Die GUI zeichnet die sichtbare Projektion und führt Gesten und lokale Auswahl.

## Begründung

Die öffentlichen Engine-Funktionen decken den erforderlichen fachlichen Pfad ab. `generate_state()` liefert die Kandidatenhand, `apply_block_move()` erzeugt den mechanischen Nachfolger, `GameState.commit()` zählt und schreibt die Zughistorie, und die vorhandenen Features klassifizieren den kanonischen Zustand. Der Controller kann Startzulassung, Revisionsprüfung und gemeinsame Übernahme ergänzen. [Integrationsvertrag und API-Zuordnung](../10_architecture/SYNTROPY_M1_INTEGRATIONSVERTRAG.md#6-vorhandene-apis-und-erforderliche-adapterarbeit)

## Verworfene Alternativen

- **Eigene M1-Engine oder Spielregeln in der GUI.** Eine zweite Implementierung müsste Zuglegalität und beide Endzustände unabhängig korrekt halten. Dafür gibt es bereits geprüfte fachliche APIs.
- **Unveränderter NiceGUI-Controller als M1-Controller.** Seine APIs liefern positionsbasierte Move-IDs ohne Partie- und Revisionsschutz. Der Abschluss bindet Scoring und Persistenz ein. Die Architekturgrenze bleibt als Vorlage verwendbar.

## Konsequenzen

Phase 5 arbeitet an einem M1-Adapter für die vorhandenen APIs. Er übernimmt die Startzulassung, koordiniert Mechanik und Endzustandsprüfung und veröffentlicht den gesamten Partiestand gemeinsam. Die Engine bleibt die fachliche Instanz. Der Adapter und die GUI werden mit dem vereinbarten Controller-Vertrag geprüft. [Integrationsvertrag](../10_architecture/SYNTROPY_M1_INTEGRATIONSVERTRAG.md)
