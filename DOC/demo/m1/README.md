# M1 · Interaktive Demonstration

M1 zeigt zehn Karten mit Ziffern auf rotem, orangem, grünem oder blauem Hintergrund. Eine Karte direkt ziehen oder einen zusammenhängenden Block oberhalb der Reihe horizontal markieren und ziehen. Die Einfügelinie zeigt das Ziel. Der Zähler erhöht sich nach einem bestätigten Zug. Die Runde endet bei `SOLVED` oder `PERFECT`. [Regeln und Akzeptanzkriterien](baseline.md)

## Start unter macOS

In einer grafischen Sitzung aus dem Projektstamm mit Python **3.10.6** ausführen.

```sh
python3.10 -m venv .venv-m1
source .venv-m1/bin/activate
python -m pip install -r m1_desktop/requirements.txt
python -m pip check
python -m m1_desktop
```

Die Qt-Ansicht übernimmt die vom Controller bestätigte Reihenfolge. Controller- und GUI-Tests prüfen die Gestenlogik und den Spiegelvertrag. Trackpad, Display-Skalierung und andere Plattformen benötigen eine eigene Abnahme. [Integrationsvertrag](../../SNAPSHOTS/SYSTEM/10_architecture/SYNTROPY_M1_INTEGRATIONSVERTRAG.md) · [Testnachweise](nachweise.md)
