#!/usr/bin/env python3
"""Validate snapshot index integrity and ordering rules."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ALLOWED_STATUS = {"aktiv", "archiviert", "ersetzt", "experimentell"}
ENTRY_RE = re.compile(r"^- \[\[(.+?)\]\]\s*$")
HEADER_RE = re.compile(r"^#\s+(.+?)\s*$")
VERSION_RE = re.compile(r"v?(\d+(?:\.\d+)*)", re.IGNORECASE)
ID_NUMBER_RE = re.compile(r"(\d+)(?!.*\d)")


@dataclass
class SnapshotMeta:
    """Store normalized header metadata for one snapshot file."""

    path: Path
    relative_no_suffix: str
    stem: str
    snapshot_id: str
    version: str
    status: str
    date_text: str
    date_obj: datetime
    version_tuple: tuple[int, ...]
    id_number: int


@dataclass
class IndexEntry:
    """Store one parsed index entry with its category context."""

    category: str
    raw_target: str
    file_path: Path | None


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments for validator execution."""

    parser = argparse.ArgumentParser(description="Validate DOC/SNAPSHOTS/META/SNAPSHOT_INDEX.md")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1], help="Repository root path")
    return parser.parse_args()


def collect_snapshot_files(snapshots_root: Path) -> dict[str, list[Path]]:
    """Collect all snapshot markdown files except the index file."""

    files: dict[str, list[Path]] = {}
    for path in snapshots_root.rglob("*.md"):
        if path.name == "SNAPSHOT_INDEX.md":
            continue
        files.setdefault(path.stem, []).append(path)
    return files


def parse_header_value(text: str, field: str, path: Path, errors: list[str]) -> str | None:
    """Extract a required header field and report clear errors when missing."""

    match = re.search(rf"^{re.escape(field)}:\s*(.+?)\s*$", text, re.IGNORECASE | re.MULTILINE)
    if not match:
        errors.append(f"[{path}] Header fehlt: '{field}:'")
        return None
    value = match.group(1).strip()
    if not value:
        errors.append(f"[{path}] Header leer: '{field}:'")
        return None
    return value


def parse_snapshot_meta(path: Path, snapshots_root: Path, errors: list[str]) -> SnapshotMeta | None:
    """Parse and normalize snapshot metadata required by index rules."""

    text = path.read_text(encoding="utf-8")
    snapshot_id = parse_header_value(text, "ID", path, errors)
    version = parse_header_value(text, "Version", path, errors)
    status = parse_header_value(text, "Status", path, errors)
    date_text = parse_header_value(text, "Datum", path, errors)
    if not all([snapshot_id, version, status, date_text]):
        return None

    status_norm = status.lower()
    if status_norm not in ALLOWED_STATUS:
        errors.append(f"[{path}] Ungueltiger Status: gefunden '{status}', erwartet einer von {sorted(ALLOWED_STATUS)}")
        return None

    version_match = VERSION_RE.search(version)
    if not version_match:
        errors.append(f"[{path}] Version nicht parsebar: gefunden '{version}', erwartet z.B. v1.0 oder 1.0")
        return None

    try:
        date_obj = datetime.strptime(date_text, "%Y-%m-%d")
    except ValueError:
        errors.append(f"[{path}] Datum nicht parsebar: gefunden '{date_text}', erwartet YYYY-MM-DD")
        return None

    id_match = ID_NUMBER_RE.search(snapshot_id)
    if not id_match:
        errors.append(f"[{path}] ID-Nummer nicht parsebar: gefunden '{snapshot_id}', erwartet Endnummer wie ...-001")
        return None

    relative_no_suffix = str(path.relative_to(snapshots_root).with_suffix("")).replace("\\", "/")
    version_tuple = tuple(int(part) for part in version_match.group(1).split("."))
    id_number = int(id_match.group(1))

    return SnapshotMeta(
        path=path,
        relative_no_suffix=relative_no_suffix,
        stem=path.stem,
        snapshot_id=snapshot_id,
        version=version,
        status=status_norm,
        date_text=date_text,
        date_obj=date_obj,
        version_tuple=version_tuple,
        id_number=id_number,
    )


def parse_index(index_path: Path, errors: list[str]) -> tuple[list[str], list[IndexEntry]]:
    """Parse categories and entry targets from the snapshot index file."""

    if not index_path.exists():
        errors.append(f"Index fehlt: {index_path}")
        return [], []

    categories: list[str] = []
    entries: list[IndexEntry] = []
    current_category: str | None = None

    for line_number, raw_line in enumerate(index_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.rstrip("\n")

        header_match = HEADER_RE.match(line)
        if header_match:
            current_category = header_match.group(1).strip()
            categories.append(current_category)
            continue

        entry_match = ENTRY_RE.match(line.strip())
        if entry_match:
            if current_category is None:
                errors.append(f"[{index_path}:{line_number}] Eintrag ohne Kategorie-Header: '{line.strip()}'")
                continue
            target = entry_match.group(1).split("|", 1)[0].strip()
            entries.append(IndexEntry(category=current_category, raw_target=target, file_path=None))

    if not categories:
        errors.append(f"[{index_path}] Keine Kategorien gefunden")

    if "Archive" not in categories:
        errors.append(f"[{index_path}] Kategorie 'Archive' fehlt")

    return categories, entries


def resolve_entry_target(target: str, snapshots_root: Path, by_stem: dict[str, list[Path]]) -> list[Path]:
    """Resolve an index target to one or more candidate snapshot files."""

    if "/" in target:
        path = snapshots_root / f"{target}.md"
        return [path] if path.exists() else []

    candidates = by_stem.get(target, [])
    if candidates:
        return candidates

    return []


def attach_files_to_entries(entries: list[IndexEntry], snapshots_root: Path, by_stem: dict[str, list[Path]], errors: list[str]) -> None:
    """Resolve each index entry to exactly one existing snapshot file."""

    for entry in entries:
        candidates = resolve_entry_target(entry.raw_target, snapshots_root, by_stem)

        if not candidates:
            errors.append(
                f"[Index:{entry.category}] Referenzierte Snapshot-Datei fehlt: '{entry.raw_target}'"
            )
            continue

        if len(candidates) > 1:
            options = ", ".join(str(path.relative_to(snapshots_root)) for path in sorted(candidates))
            errors.append(
                f"[Index:{entry.category}] Mehrdeutige Referenz '{entry.raw_target}'; nutze Pfad-Link, Kandidaten: {options}"
            )
            continue

        entry.file_path = candidates[0]


def verify_coverage_and_duplicates(entries: list[IndexEntry], all_files: set[Path], errors: list[str]) -> None:
    """Check full filesystem coverage and exactly-once index representation."""

    resolved_paths = [entry.file_path for entry in entries if entry.file_path is not None]

    seen: set[Path] = set()
    duplicate_paths: set[Path] = set()
    for path in resolved_paths:
        if path in seen:
            duplicate_paths.add(path)
        seen.add(path)

    for path in sorted(duplicate_paths):
        errors.append(f"Duplikat im Index: {path}")

    missing_in_index = sorted(all_files - set(resolved_paths))
    for path in missing_in_index:
        errors.append(f"Fehlt im Index: {path}")


def verify_status_category_rules(entries: list[IndexEntry], meta_by_path: dict[Path, SnapshotMeta], errors: list[str]) -> None:
    """Enforce status placement rules between archive and active categories."""

    for entry in entries:
        if entry.file_path is None:
            continue
        meta = meta_by_path.get(entry.file_path)
        if meta is None:
            continue

        is_archive_category = entry.category == "Archive"
        is_archive_status = meta.status in {"archiviert", "ersetzt"}

        if is_archive_status and not is_archive_category:
            errors.append(
                f"[{entry.file_path}] Status '{meta.status}' muss in Kategorie 'Archive' stehen, gefunden: '{entry.category}'"
            )

        if not is_archive_status and is_archive_category:
            errors.append(
                f"[{entry.file_path}] Status '{meta.status}' darf nicht in 'Archive' stehen, gefunden: 'Archive'"
            )


def verify_sort_order(entries: list[IndexEntry], meta_by_path: dict[Path, SnapshotMeta], errors: list[str]) -> None:
    """Ensure each category is sorted descending by date, version, and id number."""

    by_category: dict[str, list[IndexEntry]] = {}
    for entry in entries:
        by_category.setdefault(entry.category, []).append(entry)

    for category, category_entries in by_category.items():
        sortable: list[tuple[IndexEntry, tuple[datetime, tuple[int, ...], int]]] = []
        for entry in category_entries:
            if entry.file_path is None:
                continue
            meta = meta_by_path.get(entry.file_path)
            if meta is None:
                continue
            sortable.append((entry, (meta.date_obj, meta.version_tuple, meta.id_number)))

        actual_order = [item[0] for item in sortable]
        expected_order = [item[0] for item in sorted(sortable, key=lambda item: item[1], reverse=True)]

        if [entry.file_path for entry in actual_order] != [entry.file_path for entry in expected_order]:
            first_mismatch_index = 0
            for index, (actual, expected) in enumerate(zip(actual_order, expected_order)):
                if actual.file_path != expected.file_path:
                    first_mismatch_index = index
                    break

            actual_entry = actual_order[first_mismatch_index]
            expected_entry = expected_order[first_mismatch_index]
            errors.append(
                "Sortierung verletzt in Kategorie "
                f"'{category}': Position {first_mismatch_index + 1} ist '{actual_entry.raw_target}', "
                f"erwartet '{expected_entry.raw_target}' nach Datum/Version/ID absteigend"
            )


def validate_snapshot_index(repo_root: Path) -> list[str]:
    """Run all index validations and return a list of human-readable errors."""

    errors: list[str] = []
    snapshots_root = repo_root / "DOC" / "SNAPSHOTS"
    index_path = snapshots_root / "META" / "SNAPSHOT_INDEX.md"

    if not snapshots_root.exists():
        return [f"Snapshots-Verzeichnis fehlt: {snapshots_root}"]

    by_stem = collect_snapshot_files(snapshots_root)
    all_files = {path for paths in by_stem.values() for path in paths}

    meta_by_path: dict[Path, SnapshotMeta] = {}
    for path in sorted(all_files):
        meta = parse_snapshot_meta(path, snapshots_root, errors)
        if meta is not None:
            meta_by_path[path] = meta

    _, entries = parse_index(index_path, errors)
    attach_files_to_entries(entries, snapshots_root, by_stem, errors)

    verify_coverage_and_duplicates(entries, all_files, errors)
    verify_status_category_rules(entries, meta_by_path, errors)
    verify_sort_order(entries, meta_by_path, errors)

    return errors


def main() -> int:
    """Execute the validator and return process-style status code."""

    args = parse_args()
    repo_root = args.root.resolve()
    errors = validate_snapshot_index(repo_root)

    if errors:
        print("SNAPSHOT_INDEX validation FAILED")
        for error in errors:
            print(f"- {error}")
        return 1

    print("SNAPSHOT_INDEX validation OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
