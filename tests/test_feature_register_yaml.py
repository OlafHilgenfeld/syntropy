from dataclasses import replace
import json
from pathlib import Path

import pytest
import yaml

from features import (
    ALL_FEATURES,
    FeatureMetadata,
    FeatureMetadataError,
    FeatureRegistry,
    build_specs_from_metadata,
    feature_ids,
    load_feature_metadata,
    register_feature_list,
)
from features.feature_metadata import default_feature_register_path
from policies import diagnostic_feature_push_policies, policy_catalog


def _metadata_map() -> dict[str, FeatureMetadata]:
    """Return one fresh copy of canonical metadata keyed by feature ID."""
    return dict(load_feature_metadata())


def _replace_meta(
    metadata: dict[str, FeatureMetadata],
    feature_id: str,
    **changes: object,
) -> dict[str, FeatureMetadata]:
    """Return one copied metadata map with one feature entry replaced."""
    out = dict(metadata)
    out[feature_id] = replace(out[feature_id], **changes)
    return out


def test_yaml_register_loads_and_is_complete() -> None:
    """Validate YAML metadata loads and matches the registered Python feature set exactly."""
    metadata = load_feature_metadata()
    registered = set(feature_ids(ALL_FEATURES))
    assert set(metadata.keys()) == registered


def test_register_supports_published_histograms_and_diagnostic_policies() -> None:
    root = Path(__file__).resolve().parents[1]
    histogram_path = root / "DOC/portfolio/C-featureanalyse/histogramm-bins.json"
    histograms = json.loads(histogram_path.read_text(encoding="utf-8"))
    metadata = load_feature_metadata()

    assert histograms["features"].keys() <= metadata.keys()
    assert set(histograms["policies"]) <= {policy.policy_id for policy in policy_catalog()}
    assert {policy.target_feature for policy in diagnostic_feature_push_policies()} <= metadata.keys()


def test_yaml_register_is_alphabetically_sorted() -> None:
    """Validate the YAML file stores feature IDs in stable alphabetical order."""
    register_path = default_feature_register_path()
    with register_path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle)
    feature_keys = list(payload["features"].keys())
    assert feature_keys == sorted(feature_keys)


def test_registry_build_from_yaml_and_python_implementations() -> None:
    """Validate runtime FeatureSpec build succeeds from YAML metadata plus Python implementations."""
    metadata = load_feature_metadata()
    specs = build_specs_from_metadata(ALL_FEATURES, metadata)
    assert len(specs) == len(ALL_FEATURES)

    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES, metadata_by_id=metadata)
    assert len(registry.all_specs()) == len(ALL_FEATURES)


def test_registry_specs_take_declarative_metadata_from_yaml_only() -> None:
    """Validate registered FeatureSpec metadata fields equal canonical YAML values for all features."""
    metadata = load_feature_metadata()
    registry = FeatureRegistry()
    register_feature_list(registry, ALL_FEATURES, metadata_by_id=metadata)
    specs = registry.all_specs()

    for fid, spec in specs.items():
        meta = metadata[fid]
        assert spec.axis == meta.axis
        assert spec.layer == meta.layer
        assert spec.status == meta.status
        assert spec.deps == meta.deps
        assert spec.symmetry_class == meta.symmetry_class
        assert spec.value_type == meta.value_type
        assert spec.doc == meta.description


def test_error_on_missing_yaml_entry_for_python_feature() -> None:
    """Validate missing YAML metadata for an implementation fails the build."""
    metadata = _metadata_map()
    metadata.pop("a_seq_colors")
    with pytest.raises(AssertionError, match="Missing YAML register entries"):
        build_specs_from_metadata(ALL_FEATURES, metadata)


def test_error_on_yaml_entry_without_python_implementation() -> None:
    """Validate orphan YAML metadata entries without implementation fail the build."""
    metadata = _metadata_map()
    metadata["z_fake_feature"] = FeatureMetadata(
        feature_id="z_fake_feature",
        axis="A",
        layer="basis",
        status="observing",
        deps=(),
        symmetry_class="invariant",
        value_type="int",
        description="",
        notes="",
        tags=(),
    )
    with pytest.raises(AssertionError, match="without Python implementation"):
        build_specs_from_metadata(ALL_FEATURES, metadata)


def test_error_on_missing_dependency() -> None:
    """Validate registry validation fails when one YAML dependency is missing."""
    metadata = _replace_meta(
        _metadata_map(),
        "a_num_colors",
        deps=("a_seq_colors", "does_not_exist"),
    )
    registry = FeatureRegistry()
    with pytest.raises(AssertionError, match="Missing feature deps"):
        register_feature_list(registry, ALL_FEATURES, metadata_by_id=metadata)


def test_error_on_invalid_layer() -> None:
    """Validate registry validation fails for invalid layer metadata."""
    metadata = _replace_meta(_metadata_map(), "a_num_colors", layer="invalid")
    registry = FeatureRegistry()
    with pytest.raises(AssertionError, match="invalid layer"):
        register_feature_list(registry, ALL_FEATURES, metadata_by_id=metadata)


def test_error_on_invalid_status() -> None:
    """Validate registry validation fails for invalid status metadata."""
    metadata = _replace_meta(_metadata_map(), "a_num_colors", status="invalid")
    registry = FeatureRegistry()
    with pytest.raises(AssertionError, match="invalid status"):
        register_feature_list(registry, ALL_FEATURES, metadata_by_id=metadata)


def test_error_on_invalid_symmetry_class() -> None:
    """Validate registry validation fails for invalid symmetry class metadata."""
    metadata = _replace_meta(_metadata_map(), "a_num_colors", symmetry_class="sign_reverse")
    registry = FeatureRegistry()
    with pytest.raises(AssertionError, match="invalid symmetry_class"):
        register_feature_list(registry, ALL_FEATURES, metadata_by_id=metadata)


def test_error_on_missing_or_empty_value_type() -> None:
    """Validate registry validation fails for missing or empty value_type metadata."""
    metadata = _replace_meta(_metadata_map(), "a_num_colors", value_type="")
    registry = FeatureRegistry()
    with pytest.raises(AssertionError, match="value_type must be non-empty"):
        register_feature_list(registry, ALL_FEATURES, metadata_by_id=metadata)


def test_loader_rejects_unsorted_yaml_feature_ids(tmp_path: object) -> None:
    """Validate metadata loader rejects YAML files with unsorted feature IDs."""
    path = tmp_path / "feature_register.yaml"
    path.write_text(
        "features:\n"
        "  z_feat:\n"
        "    axis: A\n"
        "    layer: basis\n"
        "    status: observing\n"
        "    deps: []\n"
        "    symmetry_class: invariant\n"
        "    value_type: int\n"
        "    description: ''\n"
        "    notes: ''\n"
        "    tags: []\n"
        "  a_feat:\n"
        "    axis: A\n"
        "    layer: basis\n"
        "    status: observing\n"
        "    deps: []\n"
        "    symmetry_class: invariant\n"
        "    value_type: int\n"
        "    description: ''\n"
        "    notes: ''\n"
        "    tags: []\n",
        encoding="utf-8",
    )

    with pytest.raises(FeatureMetadataError, match="sorted alphabetically"):
        load_feature_metadata(path)


def test_loader_accepts_interpretability_types_stable_conditional_and_weak(tmp_path: object) -> None:
    """Validate the loader accepts all declared interpretability.type values."""
    path = tmp_path / "feature_register.yaml"
    path.write_text(
        "features:\n"
        "  a_feat:\n"
        "    axis: A\n"
        "    layer: basis\n"
        "    status: observing\n"
        "    deps: []\n"
        "    symmetry_class: invariant\n"
        "    value_type: int\n"
        "    description: ''\n"
        "    notes: ''\n"
        "    tags: []\n"
        "    interpretability:\n"
        "      type: stable\n"
        "  b_feat:\n"
        "    axis: A\n"
        "    layer: basis\n"
        "    status: observing\n"
        "    deps: []\n"
        "    symmetry_class: invariant\n"
        "    value_type: int\n"
        "    description: ''\n"
        "    notes: ''\n"
        "    tags: []\n"
        "    interpretability:\n"
        "      type: conditional\n"
        "      depends_on: [a_feat]\n"
        "      stable_if: ['a_feat == 0']\n"
        "      note: ok\n"
        "  c_feat:\n"
        "    axis: A\n"
        "    layer: basis\n"
        "    status: observing\n"
        "    deps: []\n"
        "    symmetry_class: invariant\n"
        "    value_type: int\n"
        "    description: ''\n"
        "    notes: ''\n"
        "    tags: []\n"
        "    interpretability:\n"
        "      type: weak\n"
        "      note: weak hint\n",
        encoding="utf-8",
    )
    metadata = load_feature_metadata(path)
    assert metadata["a_feat"].interpretability is not None
    assert metadata["b_feat"].interpretability is not None
    assert metadata["c_feat"].interpretability is not None


def test_loader_rejects_conditional_interpretability_without_required_fields(tmp_path: object) -> None:
    """Validate conditional interpretability requires depends_on, stable_if, and note."""
    path = tmp_path / "feature_register.yaml"
    path.write_text(
        "features:\n"
        "  a_feat:\n"
        "    axis: A\n"
        "    layer: basis\n"
        "    status: observing\n"
        "    deps: []\n"
        "    symmetry_class: invariant\n"
        "    value_type: int\n"
        "    description: ''\n"
        "    notes: ''\n"
        "    tags: []\n"
        "    interpretability:\n"
        "      type: conditional\n"
        "      depends_on: []\n"
        "      stable_if: []\n"
        "      note: ''\n",
        encoding="utf-8",
    )
    with pytest.raises(FeatureMetadataError, match="conditional interpretability requires non-empty depends_on"):
        load_feature_metadata(path)


def test_loader_rejects_interpretability_depends_on_unknown_feature_id(tmp_path: object) -> None:
    """Validate interpretability.depends_on references only existing feature IDs."""
    path = tmp_path / "feature_register.yaml"
    path.write_text(
        "features:\n"
        "  a_feat:\n"
        "    axis: A\n"
        "    layer: basis\n"
        "    status: observing\n"
        "    deps: []\n"
        "    symmetry_class: invariant\n"
        "    value_type: int\n"
        "    description: ''\n"
        "    notes: ''\n"
        "    tags: []\n"
        "    interpretability:\n"
        "      type: conditional\n"
        "      depends_on: [missing_feature]\n"
        "      stable_if: ['missing_feature == 0']\n"
        "      note: x\n",
        encoding="utf-8",
    )
    with pytest.raises(FeatureMetadataError, match="references unknown id"):
        load_feature_metadata(path)


def test_loader_rejects_unprefixed_orientation_helper_dependencies(tmp_path: object) -> None:
    """Validate unprefixed orientation helper names are rejected as non-feature dependencies."""
    path = tmp_path / "feature_register.yaml"
    path.write_text(
        "features:\n"
        "  a_feat:\n"
        "    axis: A\n"
        "    layer: basis\n"
        "    status: observing\n"
        "    deps: []\n"
        "    symmetry_class: invariant\n"
        "    value_type: int\n"
        "    description: ''\n"
        "    notes: ''\n"
        "    tags: []\n"
        "    interpretability:\n"
        "      type: conditional\n"
        "      depends_on: [color_orientation_score, direction_orientation_score]\n"
        "      stable_if: ['abs(color_orientation_score) > 0']\n"
        "      note: ok\n",
        encoding="utf-8",
    )
    with pytest.raises(FeatureMetadataError, match="references unknown id"):
        load_feature_metadata(path)
