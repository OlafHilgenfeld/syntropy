# E · Agentische Qualitätssicherung

**Frage:** Wie lassen sich verbindliche Snapshot-Regeln von Entwürfen trennen und in Codex-Aufträge übersetzen, die vor der Ausgabe geprüft werden und deren Umsetzung nachvollziehbar belegt ist?

**Zusammenarbeit:** Der Projektverantwortliche legt Fachregeln fest und entscheidet über Freigaben. ChatGPT unterstützt bei der Ausarbeitung und Prüfung von Anforderungen. Codex setzt die vereinbarten Änderungen um, führt Tests aus und dokumentiert Abweichungen. [Arbeitsregeln](arbeitsregeln.md)

**Beispiel:** Der Snapshot-Validator akzeptiert einen gültigen Header ohne optionalen Titel und lehnt einen fehlenden Pflichtwert ab. Ein zweites Gate schützt Referenzdaten vor parallelen Golden-Updates. Bei der Portfolio-Überarbeitung wurde die Beschreibung von `a_dist_to_perfect` an die belegte Inversionsberechnung angepasst. Die Formelentscheidung bleibt offen. [Positive und negative Nachweise](belege.md) · [Featureanalyse](../C-featureanalyse/README.md)

**Grenze:** Tests prüfen die dokumentierten Verträge. Die fachliche und öffentliche Freigabe erteilt der Projektverantwortliche.
