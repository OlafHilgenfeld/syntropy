"""Tests for snapshot index validator CLI behavior."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def run_validator(repo_root: Path) -> subprocess.CompletedProcess[str]:
    """Run the snapshot index validator against a temporary repository."""

    script = Path(__file__).resolve().parents[1] / "tools" / "validate_snapshot_index.py"
    return subprocess.run(
        [sys.executable, str(script), "--root", str(repo_root)],
        capture_output=True,
        text=True,
        check=False,
    )


def write_snapshot(path: Path, snapshot_id: str, version: str, status: str, datum: str, title: str | None = "X") -> None:
    """Write a minimal snapshot file with required headers and optional title."""

    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"ID: {snapshot_id}",
        f"Version: {version}",
        f"Status: {status}",
        f"Datum: {datum}",
    ]
    if title is not None:
        lines.append(f"Titel: {title}")
    lines.extend(["", "Body"])
    path.write_text("\n".join(lines), encoding="utf-8")


def write_index(repo_root: Path, content: str) -> None:
    """Write SNAPSHOT_INDEX.md content into the temporary repository."""

    index_path = repo_root / "DOC" / "SNAPSHOTS" / "META" / "SNAPSHOT_INDEX.md"
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(content.strip() + "\n", encoding="utf-8")


def build_base_repo(tmp_path: Path) -> Path:
    """Create a minimal repository fixture with three snapshots."""

    repo_root = tmp_path / "repo"
    write_snapshot(
        repo_root / "DOC" / "SNAPSHOTS" / "SYSTEM" / "10_architecture" / "SNAPSHOT-NEW-002.md",
        "SNAPSHOT-NEW-002",
        "v1.1",
        "aktiv",
        "2026-04-28",
    )
    write_snapshot(
        repo_root / "DOC" / "SNAPSHOTS" / "SYSTEM" / "10_architecture" / "SNAPSHOT-OLD-001.md",
        "SNAPSHOT-OLD-001",
        "v1.0",
        "aktiv",
        "2026-04-27",
    )
    write_snapshot(
        repo_root / "DOC" / "SNAPSHOTS" / "SYSTEM" / "90_archive" / "SNAPSHOT-ARCH-001.md",
        "SNAPSHOT-ARCH-001",
        "v1.0",
        "archiviert",
        "2026-04-20",
    )
    return repo_root


def test_validator_accepts_correct_index(tmp_path: Path) -> None:
    """Accept an index that is complete and correctly sorted."""

    repo_root = build_base_repo(tmp_path)
    write_index(
        repo_root,
        """
# Architecture

- [[SNAPSHOT-NEW-002]]
- [[SNAPSHOT-OLD-001]]

# Archive

- [[SNAPSHOT-ARCH-001]]
""",
    )

    result = run_validator(repo_root)
    assert result.returncode == 0
    assert "validation OK" in result.stdout


def test_validator_rejects_ascending_sort_order(tmp_path: Path) -> None:
    """Reject an index where category order is ascending instead of descending."""

    repo_root = build_base_repo(tmp_path)
    write_index(
        repo_root,
        """
# Architecture

- [[SNAPSHOT-OLD-001]]
- [[SNAPSHOT-NEW-002]]

# Archive

- [[SNAPSHOT-ARCH-001]]
""",
    )

    result = run_validator(repo_root)
    assert result.returncode == 1
    assert "Sortierung verletzt" in result.stdout


def test_validator_rejects_missing_index_entry(tmp_path: Path) -> None:
    """Reject an index that omits an existing snapshot file."""

    repo_root = build_base_repo(tmp_path)
    write_index(
        repo_root,
        """
# Architecture

- [[SNAPSHOT-NEW-002]]

# Archive

- [[SNAPSHOT-ARCH-001]]
""",
    )

    result = run_validator(repo_root)
    assert result.returncode == 1
    assert "Fehlt im Index" in result.stdout
    assert "SNAPSHOT-OLD-001.md" in result.stdout


def test_validator_rejects_duplicate_index_entry(tmp_path: Path) -> None:
    """Reject an index that references the same snapshot more than once."""

    repo_root = build_base_repo(tmp_path)
    write_index(
        repo_root,
        """
# Architecture

- [[SNAPSHOT-NEW-002]]
- [[SNAPSHOT-NEW-002]]
- [[SNAPSHOT-OLD-001]]

# Archive

- [[SNAPSHOT-ARCH-001]]
""",
    )

    result = run_validator(repo_root)
    assert result.returncode == 1
    assert "Duplikat im Index" in result.stdout


def test_validator_rejects_archived_snapshot_outside_archive(tmp_path: Path) -> None:
    """Reject an index where archived snapshots appear outside Archive."""

    repo_root = build_base_repo(tmp_path)
    write_index(
        repo_root,
        """
# Architecture

- [[SNAPSHOT-NEW-002]]
- [[SNAPSHOT-OLD-001]]
- [[SNAPSHOT-ARCH-001]]

# Archive
""",
    )

    result = run_validator(repo_root)
    assert result.returncode == 1
    assert "muss in Kategorie 'Archive'" in result.stdout


def test_validator_rejects_invalid_header(tmp_path: Path) -> None:
    """Reject snapshots that miss required non-optional header fields."""

    repo_root = build_base_repo(tmp_path)
    broken = repo_root / "DOC" / "SNAPSHOTS" / "SYSTEM" / "10_architecture" / "SNAPSHOT-OLD-001.md"
    broken.write_text(
        "\n".join(
            [
                "ID: SNAPSHOT-OLD-001",
                "Version: v1.0",
                "Status: nicht-erlaubt",
                "Datum: 2026-04-27",
                "Body",
            ]
        ),
        encoding="utf-8",
    )

    write_index(
        repo_root,
        """
# Architecture

- [[SNAPSHOT-NEW-002]]
- [[SNAPSHOT-OLD-001]]

# Archive

- [[SNAPSHOT-ARCH-001]]
""",
    )

    result = run_validator(repo_root)
    assert result.returncode == 1
    assert "Ungueltiger Status" in result.stdout


def test_validator_accepts_snapshot_without_title(tmp_path: Path) -> None:
    """Accept snapshots that omit optional title field."""

    repo_root = build_base_repo(tmp_path)
    write_snapshot(
        repo_root / "DOC" / "SNAPSHOTS" / "SYSTEM" / "10_architecture" / "SNAPSHOT-OLD-001.md",
        "SNAPSHOT-OLD-001",
        "v1.0",
        "aktiv",
        "2026-04-27",
        title=None,
    )
    write_index(
        repo_root,
        """
# Architecture

- [[SNAPSHOT-NEW-002]]
- [[SNAPSHOT-OLD-001]]

# Archive

- [[SNAPSHOT-ARCH-001]]
""",
    )

    result = run_validator(repo_root)
    assert result.returncode == 0
    assert "validation OK" in result.stdout


def test_validator_accepts_snapshot_with_optional_title(tmp_path: Path) -> None:
    """Accept snapshots that include the optional title field."""

    repo_root = build_base_repo(tmp_path)
    write_snapshot(
        repo_root / "DOC" / "SNAPSHOTS" / "SYSTEM" / "10_architecture" / "SNAPSHOT-OLD-001.md",
        "SNAPSHOT-OLD-001",
        "v1.0",
        "aktiv",
        "2026-04-27",
        title="Optionaler Titel",
    )
    write_index(
        repo_root,
        """
# Architecture

- [[SNAPSHOT-NEW-002]]
- [[SNAPSHOT-OLD-001]]

# Archive

- [[SNAPSHOT-ARCH-001]]
""",
    )

    result = run_validator(repo_root)
    assert result.returncode == 0
    assert "validation OK" in result.stdout
