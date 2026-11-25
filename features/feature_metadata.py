from dataclasses import dataclass
from pathlib import Path

import yaml

ALLOWED_AXES = {"A", "M", "E", "P"}
ALLOWED_LAYERS = {"basis", "structure", "composite"}
ALLOWED_STATUSES = {"observing", "describing", "ui_relevant", "scorable", "excluded"}
ALLOWED_SYMMETRY_CLASSES = {
    "invariant",
    "antisymmetric",
    "equivariant_reverse",
    "equivariant_sign_reverse",
    "unclassified",
}
ALLOWED_INTERPRETABILITY_TYPES = {"stable", "conditional", "weak"}
PUBLIC_SYMMETRY_CLASSES = {
    "invariant",
    "antisymmetric",
    "equivariant_reverse",
    "equivariant_sign_reverse",
}


@dataclass(frozen=True)
class InterpretabilityMetadata:
    """Store optional interpretability metadata for one feature identifier."""

    type: str
    depends_on: tuple[str, ...] = ()
    stable_if: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class FeatureMetadata:
    """Store canonical metadata for one feature identifier."""

    feature_id: str
    axis: str
    layer: str
    status: str
    deps: tuple[str, ...]
    symmetry_class: str
    value_type: str
    description: str
    notes: str
    tags: tuple[str, ...]
    internal_only: bool = False
    interpretability: InterpretabilityMetadata | None = None


class FeatureMetadataError(ValueError):
    """Represent an invalid canonical feature metadata configuration."""


def default_feature_register_path() -> Path:
    """Return the canonical path to the YAML feature register."""
    return Path(__file__).resolve().parent / "feature_register.yaml"


def _require_string(value: object, field_name: str, feature_id: str) -> str:
    """Return a string field value or raise an explicit metadata error."""
    if not isinstance(value, str):
        raise FeatureMetadataError(f"{feature_id}: field '{field_name}' must be a string")
    return value


def _require_string_list(value: object, field_name: str, feature_id: str) -> tuple[str, ...]:
    """Return a tuple of string values or raise an explicit metadata error."""
    if not isinstance(value, list):
        raise FeatureMetadataError(f"{feature_id}: field '{field_name}' must be a list[str]")
    out: list[str] = []
    for idx, entry in enumerate(value):
        if not isinstance(entry, str) or not entry:
            raise FeatureMetadataError(
                f"{feature_id}: field '{field_name}' has invalid string at index {idx}: {entry!r}"
            )
        out.append(entry)
    return tuple(out)


def _parse_feature_metadata_entry(feature_id: str, payload: object) -> FeatureMetadata:
    """Parse one raw YAML entry into a validated FeatureMetadata object."""
    if not isinstance(payload, dict):
        raise FeatureMetadataError(f"{feature_id}: metadata entry must be a mapping")

    required = {
        "axis",
        "layer",
        "status",
        "deps",
        "symmetry_class",
        "value_type",
        "description",
        "notes",
        "tags",
    }
    missing = sorted(required.difference(payload.keys()))
    if missing:
        raise FeatureMetadataError(f"{feature_id}: missing required fields: {', '.join(missing)}")

    axis = _require_string(payload["axis"], "axis", feature_id)
    layer = _require_string(payload["layer"], "layer", feature_id)
    status = _require_string(payload["status"], "status", feature_id)
    symmetry_class = _require_string(payload["symmetry_class"], "symmetry_class", feature_id)
    value_type = _require_string(payload["value_type"], "value_type", feature_id)
    description = _require_string(payload["description"], "description", feature_id)
    notes = _require_string(payload["notes"], "notes", feature_id)
    deps = _require_string_list(payload["deps"], "deps", feature_id)
    tags = _require_string_list(payload["tags"], "tags", feature_id)
    internal_only_raw = payload.get("internal_only", False)
    if not isinstance(internal_only_raw, bool):
        raise FeatureMetadataError(f"{feature_id}: field 'internal_only' must be a bool when provided")
    internal_only = bool(internal_only_raw)

    if axis not in ALLOWED_AXES:
        raise FeatureMetadataError(f"{feature_id}: invalid axis {axis!r}")
    if layer not in ALLOWED_LAYERS:
        raise FeatureMetadataError(f"{feature_id}: invalid layer {layer!r}")
    if status not in ALLOWED_STATUSES:
        raise FeatureMetadataError(f"{feature_id}: invalid status {status!r}")
    if symmetry_class not in ALLOWED_SYMMETRY_CLASSES:
        raise FeatureMetadataError(f"{feature_id}: invalid symmetry_class {symmetry_class!r}")
    if not value_type.strip():
        raise FeatureMetadataError(f"{feature_id}: value_type must be non-empty")
    if internal_only and symmetry_class != "unclassified":
        raise FeatureMetadataError(
            f"{feature_id}: internal_only features must use symmetry_class='unclassified'"
        )
    if (not internal_only) and symmetry_class not in PUBLIC_SYMMETRY_CLASSES:
        raise FeatureMetadataError(
            f"{feature_id}: public features must use a classified symmetry_class"
        )

    interpretability: InterpretabilityMetadata | None = None
    interpretability_raw = payload.get("interpretability")
    if interpretability_raw is not None:
        if not isinstance(interpretability_raw, dict):
            raise FeatureMetadataError(f"{feature_id}: field 'interpretability' must be a mapping")
        interpretability_type = _require_string(interpretability_raw.get("type"), "interpretability.type", feature_id)
        if interpretability_type not in ALLOWED_INTERPRETABILITY_TYPES:
            raise FeatureMetadataError(
                f"{feature_id}: invalid interpretability.type {interpretability_type!r}"
            )
        depends_on_raw = interpretability_raw.get("depends_on", [])
        stable_if_raw = interpretability_raw.get("stable_if", [])
        note_raw = interpretability_raw.get("note", "")
        depends_on = _require_string_list(depends_on_raw, "interpretability.depends_on", feature_id)
        stable_if = _require_string_list(stable_if_raw, "interpretability.stable_if", feature_id)
        note = _require_string(note_raw, "interpretability.note", feature_id).strip()

        if interpretability_type == "conditional":
            if not depends_on:
                raise FeatureMetadataError(
                    f"{feature_id}: conditional interpretability requires non-empty depends_on"
                )
            if not stable_if:
                raise FeatureMetadataError(
                    f"{feature_id}: conditional interpretability requires non-empty stable_if"
                )
            if not note:
                raise FeatureMetadataError(
                    f"{feature_id}: conditional interpretability requires non-empty note"
                )

        if interpretability_type == "weak" and not note:
            raise FeatureMetadataError(f"{feature_id}: weak interpretability requires non-empty note")

        interpretability = InterpretabilityMetadata(
            type=interpretability_type,
            depends_on=depends_on,
            stable_if=stable_if,
            note=note,
        )

    return FeatureMetadata(
        feature_id=feature_id,
        axis=axis,
        layer=layer,
        status=status,
        deps=deps,
        symmetry_class=symmetry_class,
        value_type=value_type,
        description=description,
        notes=notes,
        tags=tags,
        internal_only=internal_only,
        interpretability=interpretability,
    )


def load_feature_metadata(path: str | Path | None = None) -> dict[str, FeatureMetadata]:
    """Load canonical feature metadata from the YAML feature register."""
    register_path = Path(path) if path is not None else default_feature_register_path()
    with register_path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle)

    if not isinstance(payload, dict):
        raise FeatureMetadataError("Top-level YAML payload must be a mapping")

    raw_features = payload.get("features")
    if not isinstance(raw_features, dict):
        raise FeatureMetadataError("Top-level key 'features' must be a mapping")

    ordered_ids = list(raw_features.keys())
    if ordered_ids != sorted(ordered_ids):
        raise FeatureMetadataError("Feature IDs in YAML must be sorted alphabetically")

    metadata_by_id: dict[str, FeatureMetadata] = {}
    for feature_id, entry in raw_features.items():
        if not isinstance(feature_id, str) or not feature_id:
            raise FeatureMetadataError(f"Invalid feature identifier key: {feature_id!r}")
        metadata_by_id[feature_id] = _parse_feature_metadata_entry(feature_id, entry)

    for feature_id, metadata in metadata_by_id.items():
        interpretability = metadata.interpretability
        if interpretability is None:
            continue
        for dep_id in interpretability.depends_on:
            if dep_id in metadata_by_id:
                continue
            raise FeatureMetadataError(
                f"{feature_id}: interpretability.depends_on references unknown id {dep_id!r}"
            )

    return metadata_by_id
