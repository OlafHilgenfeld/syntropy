ID: SNAPSHOT-M1-ADR-003
Version: v1.0
Status: aktiv
Datum: 2026-11-23

# ADR A03 · PySide6 und QGraphicsView unter macOS

**ADR-Status** ACCEPTED

## Kontext

M1 braucht ein Desktop-Fenster und Mausgesten für die horizontale Blockauswahl und das Ablegen. Die Baseline verlangt eine Einfügelinie und eine bis zum Ablegen stabile Kartenfolge. Das isolierte Experiment hat diese Interaktionen einschließlich äußerer Lücken und Abbruch mit PySide6 unter macOS geprüft. [M1-Baseline](../../../demo/m1/baseline.md) · [M1-Demonstration](../../../demo/m1/README.md)

## Entscheidung

PySide6 mit `QGraphicsView` ist die GUI-Technologie für M1. Die erste Zielplattform ist macOS. Die im Auftrag erteilte Freigabe ist die Grundlage für diesen ADR-Status. Die manuelle macOS-Abnahme bleibt ein eigener Prüfschritt.

## Begründung

Die Viewport- und Szenenkoordinaten reichen für Trefferflächen, Blockauswahl und Einfügelinie. Die Ziffernkonturen lassen sich auf die geforderte sichtbare Höhe skalieren. Der Prototypbericht dokumentiert je 24 bestandene GUI-Fälle unter Cocoa und Offscreen sowie den nativen Start. Die Tests verifizieren insbesondere die vollständige Reihenfolge und die Abbruchreaktion auf Qt-Ebene. [Produktive GUI-Tests](../../../../tests/test_m1_desktop.py)

## Verworfene Alternativen

**NiceGUI-Walking-Skeleton als M1-Oberfläche.** Der bestehende Browser-Prototyp ordnet im Drag bereits um. Für M1 wären Gesten, Markierung und Ereignisübergabe zu überarbeiten. Für die freigegebene native Variante liegt ein ausführbarer, getesteter Interaktionsprototyp vor.

## Konsequenzen

Phase 5 übernimmt das erprobte Darstellungs- und Interaktionsprinzip und bindet es an den Controller-Vertrag. Während eines Drags bleibt der Snapshot sichtbar. Beim Loslassen wird aus der sichtbaren Lücke ein Restfolgenindex. Die nächste Kartenfolge stammt aus dem bestätigten Snapshot. Native Maus- und Trackpad-Bedienung sowie unterschiedliche Display-Skalierungen sind manuell zu prüfen. Auslieferungsformat und CI werden in der Implementierungsphase konkretisiert. [Integrationsvertrag](../10_architecture/SYNTROPY_M1_INTEGRATIONSVERTRAG.md) · [Stand der nativen Prüfung](../../../demo/m1/nachweise.md#abnahmestand)
