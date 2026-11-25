ID: SNAPSHOT-ARCHITEKTUR-ROLE-COORDINATE-EXPORT-SCHEMA-001
Version: 1.0
Datum: 2026-06-05
Status: aktiv
Pfad: DOC/SNAPSHOTS/
Historische Kategorieablage: SNAPSHOTS/SYSTEM/10_architecture/
Kategorie: Architecture

ZWECK

Definition eines stabilen Export-Schemas für Rollen, Koordinaten,
Rollengrößen, Koordinatenmultiplikitäten und Entropien der
Zustandsraumvermessung.

Der Snapshot legt fest, wie Role-Coordinate-Daten technisch abgelegt
werden sollen, ohne die BFS-, Move- oder Kanonisierungssemantik zu
verändern.

------------------------------------------------------------
GELTUNGSBEREICH

- Role-Graph-Export
- JSON-Export
- CSV-Summary-Export
- Koordinatenaggregation
- Rollenaggregation
- Validierung von Rollen- und Koordinatensummen
- spätere Report- und Visualisierungsnotebooks

------------------------------------------------------------
ARCHITEKTURGRUNDSATZ

Der Export ist eine reine Analyse- und Reporting-Schicht.

Verbindlich gilt:

- keine Änderung an legal moves,
- keine Änderung an FastPath-Move-Basis,
- keine Änderung an Next-State-Semantik,
- keine Änderung an BFS-Distanzsemantik,
- keine Änderung an Kanonisierungslogik,
- keine Änderung an bestehender Role-Graph-Semantik ohne separaten
  Snapshot.

------------------------------------------------------------
SCHEMA-EBENEN

Der Export soll mindestens drei Ebenen enthalten:

1) Summary-Ebene

   Eine kompakte Übersicht pro n.

2) Rollen-Ebene

   Detaildaten pro Rolle.

3) Koordinaten-Ebene

   Detaildaten pro belegter (dP,dR)-Koordinate.

Optional:

4) Mapping-Ebene

   Explizite Zuordnungen zwischen Rolle, Koordinate und State-Anzahl.

------------------------------------------------------------
SUMMARY-SCHEMA

Pflichtfelder pro n:

- n: int
- graph_mode: str
- states: int
- roles: int
- coordinates: int
- max_distance: int
- farthest_state_count: int
- farthest_role_count: int
- farthest_coordinate_count: int
- max_role_size: int
- max_coordinate_size: int
- role_entropy: float
- role_entropy_normalized: float | null
- coordinate_entropy: float
- coordinate_entropy_normalized: float | null
- roles_per_state: float
- coordinates_per_state: float
- roles_per_coordinate: float
- roles_per_coordinate_mean: float
- roles_per_coordinate_max: int
- coordinate_multiplicity_gt_1_count: int
- parity: str
- generated_at: str
- source_export: str

------------------------------------------------------------
ROLLEN-SCHEMA

Pflichtfelder pro Rolle:

- role_id: str
- n: int
- dP: int
- dR: int
- coordinate_key: str
- state_count: int
- role_fraction: float
- is_farthest_role: bool
- reverse_role_id: str | null
- has_reverse_pair: bool
- metadata: dict

Empfohlene Zusatzfelder:

- label: str
- visual_x: float | null
- visual_y: float | null
- feature_signature: dict | null
- notes: str

------------------------------------------------------------
KOORDINATEN-SCHEMA

Pflichtfelder pro Koordinate:

- coordinate_key: str
- n: int
- dP: int
- dR: int
- role_ids: list[str]
- role_count: int
- state_count: int
- coordinate_fraction: float
- is_degenerate: bool
- is_diagonal: bool
- contains_farthest_role: bool
- contains_farthest_state: bool

Empfohlene Zusatzfelder:

- reverse_coordinate_key: str | null
- visual_x: float | null
- visual_y: float | null
- notes: str

------------------------------------------------------------
MAPPING-SCHEMA

Falls separat exportiert, soll die Mapping-Ebene enthalten:

- n: int
- role_id: str
- coordinate_key: str
- dP: int
- dR: int
- state_count: int

------------------------------------------------------------
JSON-ZIELSTRUKTUR

Empfohlene Top-Level-Struktur:

{
  "schema_id": "SNAPSHOT-ARCHITEKTUR-ROLE-COORDINATE-EXPORT-SCHEMA-001",
  "schema_version": "1.0",
  "generated_at": "...",
  "graph_mode": "...",
  "items": {
    "7": {
      "summary": {},
      "roles": [],
      "coordinates": [],
      "role_to_coordinate": {}
    }
  }
}

------------------------------------------------------------
VALIDIERUNGSREGELN

Der Export muss folgende Bedingungen prüfen:

1) Jede Rolle hat genau eine Koordinate.

2) Jede Koordinate enthält mindestens eine Rolle.

3) Summe role.state_count == summary.states.

4) Summe coordinate.state_count == summary.states.

5) max_role_size == max(role.state_count).

6) max_coordinate_size == max(coordinate.state_count).

7) coordinates == len(coordinates).

8) roles == len(roles).

9) coordinate.role_count == len(coordinate.role_ids).

10) coordinate.is_degenerate == (coordinate.role_count > 1).

11) coordinate.is_diagonal == (dP == dR).

12) parity ist:
    - "even" für gerade n
    - "odd" für ungerade n

------------------------------------------------------------
DATEINAMEN

Empfohlene Dateinamen:

- analysis_exports/role_coordinate_compression_summary.csv
- analysis_exports/role_coordinate_compression_summary.json
- analysis_exports/role_coordinate_compression_detail.json

Falls pro n exportiert wird:

- analysis_exports/role_coordinate_compression_n{n}.json

------------------------------------------------------------
NICHT-ZIELE

Nicht Teil dieses Snapshots:

- neue Role-Definition,
- neue Koordinatenlayout-Definition,
- Änderung der graphischen Darstellung,
- Änderung der BFS,
- Änderung der Move-Erzeugung,
- Änderung des Reverse-Quotienten,
- neue mathematische Interpretation der Ergebnisse.

------------------------------------------------------------
OPERATIVE KONSEQUENZEN

1) Jeder zukünftige Codex-Task zum Compression-Report muss dieses
   Schema referenzieren.

2) Exportdaten müssen maschinenlesbar und reproduzierbar sein.

3) Visualisierung darf nicht die einzige Datenquelle für Rollen- und
   Koordinatenanzahlen bleiben.

4) Degenerationen sind im Export explizit zu markieren.

5) Schemaänderungen benötigen einen neuen Architektur-Snapshot oder eine
   versionierte Fortschreibung.

------------------------------------------------------------
STATUS

aktiv

Dieser Snapshot definiert das verbindliche Export-Schema für
Role-/Coordinate-Kompressionsdaten.

## Kleines Referenzbeispiel

„Rolle“ bezeichnet hier eine strukturelle Signaturklasse (technisch `role_id`).
Der [Kleinversuch der Zustandsraumanalyse](../portfolio/A-zustandsraum/belege.md#kleinversuch-mit-vier-rängen) erzeugt und
prüft den vorhandenen [n=4-Graphen](../../analysis_exports/realstate_role_graph_direct_n4.json).
Der Direktgraph ist die Eingabe für den [Kompressionsreport](../../analysis/role_coordinate_compression_report.py),
der die in diesem Schema beschriebenen Berichte erzeugt. CSV, Plots und Berichte
über mehrere Kartenzahlen sind separat erzeugte Laufprodukte.
