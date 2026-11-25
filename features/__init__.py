from .feature_engine import (
    FeatureContext,
    FeatureEngine,
    FeatureRegistry,
    FeatureSpec,
    build_specs_from_metadata,
    feature_ids,
    register_feature_list,
    spec_from_feature_obj,
)
from .feature_metadata import FeatureMetadata, FeatureMetadataError, load_feature_metadata
from .e_features import E_FEATURES
from .a_features import A_FEATURES
from .m_features import M_FEATURES
from .p_features import P_FEATURES, evaluate_p_features_batch

ALL_FEATURES = E_FEATURES + A_FEATURES + M_FEATURES + P_FEATURES


def active_feature_ids(
    feature_list: list[object] | tuple[object, ...] | None = None,
    excluded_statuses: tuple[str, ...] = ("excluded",),
) -> list[str]:
    """Return feature IDs that are present in Python and not marked with excluded status."""
    features = ALL_FEATURES if feature_list is None else feature_list
    metadata = load_feature_metadata()
    excluded = {str(status) for status in excluded_statuses}
    out: list[str] = []
    for fid in feature_ids(features):
        if str(metadata[fid].status) in excluded:
            continue
        out.append(str(fid))
    return out
