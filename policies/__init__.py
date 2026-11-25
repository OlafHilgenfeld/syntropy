from .canonical_wrapper import CanonicalPolicyWrapper
from .feature_push import (
    DiagnosticFeaturePushPolicy,
    FeaturePushPolicy,
    diagnostic_feature_push_policies,
    make_feature_push_a_dist_to_solved_policy,
    make_feature_push_e_total_deadhead_distance_policy,
    make_feature_push_m_repetition_rate_blocksize_policy,
    make_feature_push_m_repetition_rate_direction_policy,
    make_feature_push_m_repetition_rate_token_use_policy,
    make_feature_push_m_unique_tokens_touched_policy,
    make_maximizer_policy,
    make_minimizer_policy,
)
from .greedy_disorder import GreedyDisorderPolicy
from .greedy_effort import GreedyEffortPolicy
from .policy import Policy, PolicyContext, get_policy_moves
from .random_policy import RandomPolicy
from .two_phase import TwoPhaseParams, TwoPhasePolicy

try:
    from .fast_numpy import GreedyDisorderNumpyPolicy, GreedyEffortNumpyPolicy, RandomFastNumpyPolicy
except Exception:
    GreedyEffortNumpyPolicy = None
    RandomFastNumpyPolicy = None
    GreedyDisorderNumpyPolicy = None


def default_policies() -> list[Policy]:
    """Return the default deterministic policy set used for Phase 1 policy comparisons."""
    return [
        RandomPolicy(),
        GreedyDisorderPolicy(),
        GreedyEffortPolicy(),
        # TwoPhasePolicy(),
    ]


def policy_catalog() -> list[Policy]:
    """Return the policy catalog including optional explicit-only experimental policies."""
    catalog = list(default_policies())
    if GreedyEffortNumpyPolicy is not None:
        catalog.append(GreedyEffortNumpyPolicy())
    if RandomFastNumpyPolicy is not None:
        catalog.append(RandomFastNumpyPolicy())
    if GreedyDisorderNumpyPolicy is not None:
        catalog.append(GreedyDisorderNumpyPolicy())
    catalog.extend(diagnostic_feature_push_policies())
    return catalog


__all__ = [
    "Policy",
    "PolicyContext",
    "get_policy_moves",
    "CanonicalPolicyWrapper",
    "FeaturePushPolicy",
    "DiagnosticFeaturePushPolicy",
    "make_minimizer_policy",
    "make_maximizer_policy",
    "make_feature_push_a_dist_to_solved_policy",
    "make_feature_push_e_total_deadhead_distance_policy",
    "make_feature_push_m_unique_tokens_touched_policy",
    "make_feature_push_m_repetition_rate_direction_policy",
    "make_feature_push_m_repetition_rate_blocksize_policy",
    "make_feature_push_m_repetition_rate_token_use_policy",
    "diagnostic_feature_push_policies",
    "RandomPolicy",
    "GreedyDisorderPolicy",
    "GreedyEffortPolicy",
    "GreedyEffortNumpyPolicy",
    "RandomFastNumpyPolicy",
    "GreedyDisorderNumpyPolicy",
    "TwoPhaseParams",
    "TwoPhasePolicy",
    "default_policies",
    "policy_catalog",
]
