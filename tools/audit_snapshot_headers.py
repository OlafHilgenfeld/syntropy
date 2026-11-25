#!/usr/bin/env python3
"""Audit snapshot header completeness without modifying files."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ALLOWED_STATUS = {"aktiv", "archiviert", "ersetzt", "experimentell"}
REQUIRED_FIELDS = ["ID", "Version", "Status", "Datum"]
VERSION_RE = re.compile(r"v?(\d+(?:\.\d+)*)", re.IGNORECASE)
ID_NUMBER_RE = re.compile(r"(\d+)(?!.*\d)")


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for audit execution."""

    parser = argparse.ArgumentParser(description="Audit snapshot headers under DOC/SNAPSHOTS")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1], help="Repository root path")
    parser.add_argument(
        "--json",
        type=Path,
        default=Path("reports/snapshot_header_audit.json"),
        help="Optional JSON report output path; pass empty string to disable",
    )
    return parser.parse_args()


def find_snapshot_files(snapshots_root: Path) -> list[Path]:
    """Collect all snapshot markdown files except the index file."""

    files: list[Path] = []
    for path in snapshots_root.rglob("*.md"):
        if path.name == "SNAPSHOT_INDEX.md":
            continue
        files.append(path)
    return sorted(files)


def extract_field(text: str, field: str) -> str | None:
    """Extract one header field value using case-insensitive matching."""

    match = re.search(rf"^{re.escape(field)}:\s*(.+?)\s*$", text, re.IGNORECASE | re.MULTILINE)
    if not match:
        return None
    value = match.group(1).strip()
    return value or None


def validate_field_values(values: dict[str, str | None]) -> dict[str, str]:
    """Validate header field semantics and return invalid-field reasons."""

    invalid: dict[str, str] = {}

    status = values.get("Status")
    if status is not None and status.lower() not in ALLOWED_STATUS:
        invalid["Status"] = f"ungueltig: '{status}' (erlaubt: {', '.join(sorted(ALLOWED_STATUS))})"

    version = values.get("Version")
    if version is not None and VERSION_RE.search(version) is None:
        invalid["Version"] = f"nicht parsebar: '{version}'"

    datum = values.get("Datum")
    if datum is not None:
        try:
            datetime.strptime(datum, "%Y-%m-%d")
        except ValueError:
            invalid["Datum"] = f"nicht parsebar: '{datum}' (erwartet YYYY-MM-DD)"

    snapshot_id = values.get("ID")
    if snapshot_id is not None and ID_NUMBER_RE.search(snapshot_id) is None:
        invalid["ID"] = f"ID-Nummer fehlt: '{snapshot_id}'"

    return invalid


def audit_file(path: Path, snapshots_root: Path) -> dict:
    """Audit one snapshot file and return structured findings."""

    text = path.read_text(encoding="utf-8")
    values = {field: extract_field(text, field) for field in REQUIRED_FIELDS}

    missing = [field for field, value in values.items() if value is None]
    invalid = validate_field_values(values)

    status = values.get("Status")
    relative_path = str(path.relative_to(snapshots_root.parent)).replace("\\", "/")

    summary = {
        "has_issues": bool(missing or invalid),
        "missing_count": len(missing),
        "invalid_count": len(invalid),
    }

    return {
        "path": relative_path,
        "id": values.get("ID"),
        "missing_fields": missing,
        "invalid_fields": invalid,
        "status": status,
        "summary": summary,
    }


def render_console_report(results: list[dict]) -> None:
    """Print a readable audit report to stdout."""

    total = len(results)
    issue_rows = [row for row in results if row["summary"]["has_issues"]]

    print("SNAPSHOT HEADER AUDIT")
    print(f"- Dateien gescannt: {total}")
    print(f"- Dateien mit Problemen: {len(issue_rows)}")

    if not issue_rows:
        print("- Ergebnis: keine Header-Probleme gefunden")
        return

    print("- Ergebnis: Header-Probleme gefunden")
    for row in issue_rows:
        print("---")
        print(f"Pfad: {row['path']}")
        print(f"ID: {row['id']}")
        print(f"Status: {row['status']}")
        print(f"Fehlende Pflichtfelder: {row['missing_fields']}")
        print(f"Ungueltige Pflichtfelder: {row['invalid_fields']}")
        print(f"Summary: {json.dumps(row['summary'], ensure_ascii=True)}")


def build_json_payload(results: list[dict], snapshots_root: Path) -> dict:
    """Build machine-readable JSON payload for downstream processing."""

    issue_rows = [row for row in results if row["summary"]["has_issues"]]
    return {
        "scan_root": str(snapshots_root),
        "total_files": len(results),
        "files_with_issues": len(issue_rows),
        "files": results,
    }


def write_json_report(payload: dict, out_path: Path, repo_root: Path) -> None:
    """Write JSON report to disk using a repo-root-relative path."""

    resolved = out_path if out_path.is_absolute() else repo_root / out_path
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def main() -> int:
    """Run the header audit and return process exit code."""

    try:
        args = parse_args()
        repo_root = args.root.resolve()
        snapshots_root = repo_root / "DOC" / "SNAPSHOTS"

        if not snapshots_root.exists():
            print(f"Technischer Fehler: Verzeichnis fehlt: {snapshots_root}")
            return 1

        files = find_snapshot_files(snapshots_root)
        results = [audit_file(path, snapshots_root) for path in files]

        render_console_report(results)

        if str(args.json) != "":
            payload = build_json_payload(results, snapshots_root)
            write_json_report(payload, args.json, repo_root)
            output_path = args.json if args.json.is_absolute() else repo_root / args.json
            print(f"JSON-Report: {output_path}")

        return 0
    except Exception as exc:
        print(f"Technischer Fehler: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
