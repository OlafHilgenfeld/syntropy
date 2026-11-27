# M1 · Web-Demo

Die Demo zieht zehn unterschiedliche Karten aus dem M1-Standarddeck. Du kannst einzelne Karten und zusammenhängende Blöcke verschieben. Der Zugzähler und die Endzustände `SOLVED` und `PERFECT` folgen der [M1-Baseline](baseline.md).

## Lokal spielen und prüfen

Im Projektstamm ausführen und [die lokale Demo öffnen](http://127.0.0.1:8000/).

```sh
python3.10 -m http.server 8000 --bind 127.0.0.1 --directory web/m1
```

Der Browser lädt HTML, CSS und JavaScript direkt. Für den Regelvergleich benötigst du zusätzlich zur regulären Testumgebung Node.js 18 oder neuer. Der Test verwendet Python und Node.js ohne zusätzliche Web-Abhängigkeiten.

```sh
python -m pytest -q tests/test_m1_web.py
```

## GitHub Pages nach Freigabe

Vorgesehene Adresse · [olafhilgenfeld.github.io/syntropy/](https://olafhilgenfeld.github.io/syntropy/)

1. Den Pull Request in `main` übernehmen.
2. Unter **Settings → Pages → Build and deployment → Source** die Quelle **GitHub Actions** wählen. [GitHub-Anleitung](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
3. Unter **Actions → M1 Web-Demo veröffentlichen → Run workflow** den Branch `main` wählen und den Lauf starten.
4. Nach erfolgreichem Lauf die Adresse öffnen und den Einstieg aus der Haupt-README prüfen. Den Freigabehinweis neben dem README-Link bei der Veröffentlichung entfernen.

Der Workflow startet ausschließlich manuell und veröffentlicht das Verzeichnis `web/m1`. Für jede weitere Veröffentlichung den Workflow auf `main` erneut starten.
