# Drittkomponenten von SYNTROPY

Stand 24.11.2026. Grundlage sind die auf macOS arm64 mit CPython 3.10.6 geprüften Installationsprofile. Vorgesehen ist die Veröffentlichung des Python-Quellbaums mit separat aus PyPI installierbaren Abhängigkeiten. Die Lizenzangaben gelten für die jeweils angeführten Drittkomponenten. Für den SYNTROPY-Projektinhalt gilt der separate [Copyright-Hinweis](COPYRIGHT.md).

## A · Veröffentlichung des Python-Quellcodes

Der geplante Quellbaum enthält Requirements und Imports. Die Profile beziehen die Abhängigkeiten über PyPI. Für dieses Szenario erfolgt keine Weitergabe der genannten Wheels, nativen Frameworks oder Schriften durch SYNTROPY. Aus der bloßen Deklaration oder Nutzung der separat installierten Bibliotheken folgt im geprüften Szenario keine Pflicht, den eigenen Python-Code unter deren Lizenz zu stellen. Übernommene Dritttexte, Codefragmente, Daten und Ressourcen sind anhand ihrer jeweiligen Herkunft zu prüfen.

| Profil | Geprüfte Distributionen |
| --- | --- |
| M1 | PySide6 Essentials 6.10.3, shiboken6 6.10.3, NumPy 2.2.6, PyYAML 6.0.4 |
| Forschung | NumPy 1.23.4, PyYAML 6.0.1, Matplotlib 3.5.3 sowie cycler 0.12.1, fonttools 4.65.0, kiwisolver 1.5.1, packaging 26.4, Pillow 12.3.0, pyparsing 3.3.3, python-dateutil 3.0.0, six 1.17.0 und tzdata 2026.6 |
| Tests | M1-Binding und Forschungsprofil sowie pytest 7.1.3, pytest-xdist 3.8.0, attrs 26.1.0, execnet 2.1.2, iniconfig 2.3.1, pluggy 1.7.0, py 1.11.0 und tomli 2.5.0 |

PySide6 Essentials und Shiboken nennen in den Wheel-Metadaten `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. Qt-Module, Plattformplugins und eingebettete Komponenten haben eigene Lizenztexte. NumPy ist BSD-3-Clause, PyYAML und LibYAML stehen unter MIT und Matplotlib verwendet eine PSF-basierte Lizenz. [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/6.10.3/) · [Shiboken](https://pypi.org/project/shiboken6/6.10.3/) · [Lizenztexte des Qt-for-Python-Tags](https://github.com/qtproject/pyside-pyside-setup/tree/v6.10.3/LICENSES) · [Qt-Drittkomponenten 6.10.3](https://doc.qt.io/qt-6.10/licenses-used-in-qt.html)

Für die optionale Reproduktion der zwei MCCF-Abbildungen lesen Polars und polars-runtime-32 (jeweils 1.41.2, MIT) kompakte Parquet-Aggregate. Beide Pakete werden separat installiert. [Polars-Lizenz](https://github.com/pola-rs/polars/blob/main/LICENSE)

## B · Prüfbedarf bei einem späteren macOS-Bundle

Ein macOS-Bundle gehört nicht zum vorgesehenen Veröffentlichungsumfang. Die folgenden Punkte gelten für eine gesonderte spätere Bundle-Entscheidung.

Ein künftiges Bundle braucht eine Inventur seiner tatsächlichen Dateien, einschließlich Python-Laufzeit, Qt-Frameworks, Cocoa-Plattformplugin, nativer Erweiterungen und gegebenenfalls Schriften oder Grafikressourcen. Lizenztexte und Copyright-Hinweise sind je Komponente dem gewählten Distributionsweg entsprechend beizulegen. Die M1-Zeichnung greift auf eine Systemschrift zu. Ob ein Bundle zusätzliche Schriften enthält, ergibt sich aus dem fertigen Paket.

Bei einem LGPLv3-Pfad sind insbesondere die Lizenz- und Nutzungshinweise, der korrespondierende Quellcode der tatsächlich ausgelieferten Bibliotheken und ihre Austauschbarkeit bzw. ein zulässiger Weg zum erneuten Kombinieren zu prüfen. Nutzungsbedingungen müssen Änderungen an den Bibliotheksteilen und Reverse Engineering zu deren Debugging zulassen. Je nach Auslieferung können Installationsinformationen erforderlich sein. Ersatz und Start sind im realen Signierungs- und Distributionsweg zu testen. GPL-only-Komponenten oder eine kommerzielle Qt-Lizenz erfordern eine eigene Entscheidung. [LGPLv3 §4](https://spdx.org/licenses/LGPL-3.0-only.html) · [Qt-Lizenzpflichten](https://www.qt.io/development/open-source-lgpl-obligations) · [Qt-SBOM](https://doc.qt.io/qt-6.10/sbom.html) · [Apple-Notarisierung](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)

NumPy 2.2.6 nutzt im geprüften macOS-arm64-Wheel für den untersuchten Rechenkern das systemseitige Accelerate. NumPy 1.23.4 enthält OpenBLAS und GCC-Laufzeitbibliotheken. PyYAML 6.0.4 bzw. 6.0.1 enthält LibYAML 0.2.6 bzw. 0.2.5. Ein Forschungsbundle mit Matplotlib oder Pillow muss zusätzlich deren Schriften und native Bibliotheken erfassen. Diese Liste beschreibt den Prüfstand. Die abschließenden Hinweise hängen von der real ausgelieferten Dateiliste und den dazugehörigen Lizenztexten ab.
