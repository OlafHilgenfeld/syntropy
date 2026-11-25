# Review-Gates reproduzieren

## Anforderungen und Gegenbeispiele

Bei Snapshots sind ID, Version, Status und Datum Pflicht. Der Titel ist optional. Der [Validator](../../../tools/validate_snapshot_index.py) und der [Headeraudit](../../../tools/audit_snapshot_headers.py) prüfen den tatsächlich ausgelieferten Baum. [Auswahlindex](../../SNAPSHOTS/META/SNAPSHOT_INDEX.md)

| Eingabe | Erwarteter Befund |
| --- | --- |
| Gültiger synthetischer Snapshot ohne Titel | Validator akzeptiert ihn |
| Synthetischer Header ohne Pflichtfeld | Validator meldet das fehlende Feld |
| Fehlender oder doppelter Indexeintrag | Validator meldet die Abweichung |
| Golden-Update mit parallelem Testlauf | Guard lehnt den Start im Test-Unterprozess ab |

Die Golden-Guard-Tests setzen die Konfliktkombination in einem temporären Testbaum. Der normale Prüflauf schreibt keine Referenzdateien. [Validator-Tests](../../../tests/test_validate_snapshot_index.py) · [Golden-Guard](../../../tests/test_update_golden_guard.py)

## Prüflauf

Mit dem [Testprofil](../../../requirements-test.txt) aus dem Stammverzeichnis ausführen.

```sh
python tools/validate_snapshot_index.py
python tools/audit_snapshot_headers.py --json .validation/snapshot_headers.json
python -m pytest -q -ra tests/test_validate_snapshot_index.py \
  tests/test_update_golden_guard.py tests/test_determinism.py
```

Der Headeraudit erfasst 14 ausgewählte Snapshots. Die Determinismustests vergleichen Wiederholungen mit festem Seed. Die öffentlichen Prozessbelege bestehen aus Anforderungen, Entscheidungen und ausführbaren Tests.
