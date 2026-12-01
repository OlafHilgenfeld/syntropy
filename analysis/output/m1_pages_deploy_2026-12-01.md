# GitHub-Pages-Deploy der M1-Demo

## Ergebnis und Prüfstatus

- Rot · GitHub lehnte das Anlegen der Pages-Site per API mit HTTP 422 ab. Der aktuelle Tarif unterstützt GitHub Pages für dieses private Repository nicht.
- Der Ziel-Branch `main` enthält den Veröffentlichungsworkflow bislang nicht. Der offene Pull Request [#1](https://github.com/OlafHilgenfeld/syntropy/pull/1) enthält die M1-Demo und den Workflow. GitHub meldete ihn als mergefähig.
- Der Deploy wurde durch die fehlende Pages-Freigabe blockiert. Der Pull Request blieb offen. Die Repository-Sichtbarkeit wurde beibehalten.

## Tests und Entscheidung

- Repository-Sichtbarkeit, Pages-Status, Workflow und Pull Request über GitHub geprüft. Der HTTP-Status der Pages-Aktivierung dokumentiert die konkrete Sperre.
- Die Dateiprüfung für die Demo ist im [vorherigen Prüfbericht](public_readme_links_2026-12-01.md) dokumentiert. Für diesen Hostingversuch gab es keine Codeänderung oder neue Browserprüfung.
- GitHub Pages benötigt hier einen Tarif mit Unterstützung für private Repositorys oder ein öffentliches Repository. Eine öffentliche Freigabe des gesamten Repositorys erfordert eine ausdrückliche Entscheidung.
- Benchmark entfällt.
