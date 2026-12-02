ID: SNAPSHOT-THEORIE-ROLLENRAUM-UND-KOORDINATENRAUM-001
Version: 1.0
Datum: 2026-06-05
Status: experimentell
Pfad: DOC/SNAPSHOTS/
Historische Kategorieablage: SNAPSHOTS/SYSTEM/00_theory/
Kategorie: Theory

ZWECK

Definition des Rollenraums und des (dP,dR)-Koordinatenraums als
eigenständige theoretische Betrachtungsebenen oberhalb des realen
Zustandsraums.

Der Snapshot formuliert die neue Leitidee, dass die Strukturtheorie
nicht direkt auf einzelnen Permutationen, sondern auf Projektionen,
Rollen, Koordinaten und Quotientenräumen aufgebaut werden soll.

------------------------------------------------------------
GELTUNGSBEREICH

- Zustandsraumvermessung
- RealState-Graph
- CanonicalState-Graph
- Reverse-Quotient
- Role-Graph
- Distanzpaare (dP,dR)
- Makrostruktur der Distanzgeometrie
- spätere Invarianten- und Feature-Auswertung

------------------------------------------------------------
THEORETISCHES OBJEKT

Der reale Zustandsraum besteht aus Permutationen und erlaubten Moves.

Für die Strukturtheorie wird folgende Ebenenfolge eingeführt:

1) State Space

   Einzelne konkrete Zustände.

2) Reverse-Quotient

   Zustände werden nach Reverse-Äquivalenz bzw. kanonischer
   Reverse-Repräsentation zusammengefasst, sofern die jeweilige Messung
   dies verlangt.

3) Role Space

   Zustände oder kanonische Zustände werden zu Rollen aggregiert, wenn
   sie gleiche makroskopische Strukturmerkmale besitzen.

4) Coordinate Space

   Rollen werden zusätzlich auf belegte (dP,dR)-Koordinaten projiziert.

------------------------------------------------------------
KERNFRAGE

Die zentrale theoretische Frage lautet:

Besitzt der faktoriell wachsende Zustandsraum eine stark kleinere
makroskopische Struktur, die sich über Rollen und (dP,dR)-Koordinaten
beschreiben lässt?

------------------------------------------------------------
ARBEITSHYPOTHESE

Hypothese:

Die erlaubten Moves erzeugen eine Distanzgeometrie, deren makroskopische
Freiheitsgrade deutlich langsamer wachsen als die Anzahl realer
Zustände.

Insbesondere könnten Rollen und (dP,dR)-Koordinaten:

- logarithmisch wachsen,
- schwach polynomial wachsen,
- teilweise saturieren,
- oder zwischen geraden und ungeraden n oszillieren.

Diese Möglichkeiten sind offen und müssen empirisch geprüft werden.

------------------------------------------------------------
BEGRIFFSREGELN

State:
- konkreter Zustand bzw. konkrete Permutation.

Canonical State:
- kanonische Repräsentation eines Zustands unter der jeweils aktiven
  Kanonisierungsregel.

Role:
- Aggregatklasse von Zuständen, die im Role-Graph als eine
  makroskopische Rolle erscheinen.

Coordinate:
- belegter Punkt im Distanzpaarraum (dP,dR).

dP:
- minimale Distanz zu Perfect innerhalb der jeweiligen Messsemantik.

dR:
- minimale Distanz zu Reverse bzw. zur Reverse-Referenz innerhalb der
  jeweiligen Messsemantik.

Degeneration:
- mehrere unterschiedliche Rollen fallen auf dieselbe (dP,dR)-
  Koordinate.

------------------------------------------------------------
VERBINDLICHE UNTERSCHEIDUNG

Rollen und Koordinaten dürfen nicht gleichgesetzt werden.

Es gilt:

- gleiche Rolle impliziert eine bestimmte makroskopische Signatur.
- gleiche (dP,dR)-Koordinate impliziert nur gleiche Distanzposition.
- mehrere Rollen auf einer Koordinate zeigen gleiche Distanzgeometrie,
  aber unterschiedliche Binnenstruktur.

Diese Differenz ist für die Strukturtheorie zentral.

------------------------------------------------------------
OPERATIVE KONSEQUENZEN

1) Jede Role-Graph-Auswertung muss Rollen und Koordinaten getrennt
   zählen.

2) Jede Koordinate muss ihre Rollenmultiplikität ausweisen.

3) Jede Rolle muss ihre Zustandsanzahl ausweisen.

4) Jede Rolle muss eindeutig einer Koordinate zugeordnet werden.

5) Die Projektion
   State -> Role -> Coordinate
   muss exportierbar und validierbar sein.

6) Degenerierte Koordinaten sind nicht als Fehler zu behandeln,
   sondern als eigenes Strukturphänomen zu markieren.

------------------------------------------------------------
STATUS

experimentell

Dieser Snapshot definiert den Rollenraum und den Koordinatenraum als
Arbeitsobjekte einer entstehenden Strukturtheorie.

## Kleines Referenzbeispiel

„Rolle“ bezeichnet hier eine strukturelle Signaturklasse (technisch `role_id`).
Der [Kleinversuch der Zustandsraumanalyse](../portfolio/B-zustandsraum/belege.md#kleinversuch-mit-vier-rängen) erzeugt und
prüft den vorhandenen [n=4-Graphen](../../analysis_exports/realstate_role_graph_direct_n4.json).
Der Direktgraph ist die Eingabe für den [Kompressionsreport](../../analysis/role_coordinate_compression_report.py),
der Berichte nach dem [Exportschema](SNAPSHOT-ARCHITEKTUR-ROLE-COORDINATE-EXPORT-SCHEMA-001.md) erzeugt. CSV, Plots und Berichte
über mehrere Kartenzahlen sind separat erzeugte Laufprodukte.
