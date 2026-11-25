from dataclasses import dataclass

import numpy as np


P_FEATURE_NAMES = (
    "p_breakpoints_to_P",
    "p_breakpoints_to_R",
    "p_adjacency_preservation_to_P",
    "p_adjacency_preservation_to_R",
    "p_block_count_to_P",
    "p_block_count_to_R",
    "p_longest_increasing_block",
    "p_longest_decreasing_block",
    "p_num_increasing_runs",
    "p_num_decreasing_runs",
    "p_longest_increasing_run",
    "p_longest_decreasing_run",
)


def _validate_permutation_batch(states: np.ndarray) -> np.ndarray:
    """Return a signed integer view after validating RealState permutations row-wise."""
    if not isinstance(states, np.ndarray) or states.ndim != 2:
        raise ValueError("P-Features require a two-dimensional NumPy array.")
    if states.shape[1] == 0:
        raise ValueError("P-Features require non-empty permutations of 1..n.")
    if np.issubdtype(states.dtype, np.bool_) or not np.issubdtype(states.dtype, np.integer):
        raise ValueError("P-Features require permutations of integer tokens 1..n.")

    values = states.astype(np.int64, copy=False)
    expected = np.arange(1, values.shape[1] + 1, dtype=np.int64)
    if values.shape[0] and not bool(np.all(np.sort(values, axis=1) == expected)):
        raise ValueError("P-Features require valid permutations of 1..n.")
    return values


def _longest_true_edge_run(mask: np.ndarray) -> np.ndarray:
    """Return row-wise longest True edge runs converted to segment lengths."""
    current = np.zeros(mask.shape[0], dtype=np.int64)
    longest = np.zeros(mask.shape[0], dtype=np.int64)
    for column in range(mask.shape[1]):
        current = np.where(mask[:, column], current + 1, 0)
        longest = np.maximum(longest, current)
    return longest + 1


def evaluate_p_features_batch(states: np.ndarray) -> dict[str, np.ndarray]:
    """Evaluate all canonical P-features for concrete RealState permutations."""
    values = _validate_permutation_batch(states)
    diffs = values[:, 1:] - values[:, :-1]

    p_adjacencies = diffs == 1
    r_adjacencies = diffs == -1
    increasing_edges = diffs > 0
    decreasing_edges = diffs < 0

    p_adjacency_count = p_adjacencies.sum(axis=1, dtype=np.int64)
    r_adjacency_count = r_adjacencies.sum(axis=1, dtype=np.int64)
    p_breakpoint_count = (~p_adjacencies).sum(axis=1, dtype=np.int64)
    r_breakpoint_count = (~r_adjacencies).sum(axis=1, dtype=np.int64)

    return {
        "p_breakpoints_to_P": p_breakpoint_count,
        "p_breakpoints_to_R": r_breakpoint_count,
        "p_adjacency_preservation_to_P": p_adjacency_count,
        "p_adjacency_preservation_to_R": r_adjacency_count,
        "p_block_count_to_P": p_breakpoint_count + 1,
        "p_block_count_to_R": r_breakpoint_count + 1,
        "p_longest_increasing_block": _longest_true_edge_run(p_adjacencies),
        "p_longest_decreasing_block": _longest_true_edge_run(r_adjacencies),
        "p_num_increasing_runs": (~increasing_edges).sum(axis=1, dtype=np.int64) + 1,
        "p_num_decreasing_runs": (~decreasing_edges).sum(axis=1, dtype=np.int64) + 1,
        "p_longest_increasing_run": _longest_true_edge_run(increasing_edges),
        "p_longest_decreasing_run": _longest_true_edge_run(decreasing_edges),
    }


def _permutation_from_state(state: object) -> list[int]:
    """Return a strict 1..n permutation from a direct sequence or state.seq."""
    if hasattr(state, "seq"):
        raw = list(getattr(state, "seq"))
        if all(isinstance(token, int) and not isinstance(token, bool) for token in raw):
            values = [int(token) for token in raw]
        else:
            if len(set(raw)) != len(raw):
                raise ValueError("P-Features require unique token identities on state.seq.")
            rank_by_token = {token: idx + 1 for idx, token in enumerate(sorted(raw))}
            values = [int(rank_by_token[token]) for token in raw]
    else:
        raw = list(state)
        if not all(isinstance(token, int) and not isinstance(token, bool) for token in raw):
            raise ValueError("P-Features require a permutation of integer tokens 1..n.")
        values = [int(token) for token in raw]

    n = len(values)
    if n == 0 or set(values) != set(range(1, n + 1)):
        raise ValueError("P-Features require a valid permutation of 1..n.")
    return values


def _adjacency_count(values: list[int], step: int) -> int:
    """Return count of adjacent pairs that follow the given dense step."""
    return int(sum(1 for idx in range(len(values) - 1) if values[idx + 1] == values[idx] + int(step)))


def _breakpoint_count(values: list[int], step: int) -> int:
    """Return count of adjacent pairs that do not follow the given dense step."""
    return int((len(values) - 1) - _adjacency_count(values, step))


def _strict_segment_lengths(values: list[int], predicate: object) -> list[int]:
    """Return lengths of maximal contiguous segments accepted by a pair predicate."""
    lengths: list[int] = []
    current = 1
    for idx in range(len(values) - 1):
        if predicate(values[idx], values[idx + 1]):
            current += 1
        else:
            lengths.append(int(current))
            current = 1
    lengths.append(int(current))
    return lengths


def _dense_block_lengths(values: list[int], step: int) -> list[int]:
    """Return maximal dense block lengths for one signed adjacency step."""
    return _strict_segment_lengths(values, lambda left, right: right == left + int(step))


def _increasing_run_lengths(values: list[int]) -> list[int]:
    """Return maximal strict increasing contiguous run lengths."""
    return _strict_segment_lengths(values, lambda left, right: right > left)


def _decreasing_run_lengths(values: list[int]) -> list[int]:
    """Return maximal strict decreasing contiguous run lengths."""
    return _strict_segment_lengths(values, lambda left, right: right < left)


@dataclass
class PBreakpointsToP:
    name: str = "p_breakpoints_to_P"

    def value(self, state: object) -> object:
        """Return dense increasing adjacency violations against P=1..n."""
        return _breakpoint_count(_permutation_from_state(state), 1)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class PBreakpointsToR:
    name: str = "p_breakpoints_to_R"

    def value(self, state: object) -> object:
        """Return dense decreasing adjacency violations against R=n..1."""
        return _breakpoint_count(_permutation_from_state(state), -1)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class PAdjacencyPreservationToP:
    name: str = "p_adjacency_preservation_to_P"

    def value(self, state: object) -> object:
        """Return count of dense increasing adjacencies preserved toward P=1..n."""
        return _adjacency_count(_permutation_from_state(state), 1)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class PAdjacencyPreservationToR:
    name: str = "p_adjacency_preservation_to_R"

    def value(self, state: object) -> object:
        """Return count of dense decreasing adjacencies preserved toward R=n..1."""
        return _adjacency_count(_permutation_from_state(state), -1)

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class PBlockCountToP:
    name: str = "p_block_count_to_P"

    def value(self, state: object) -> object:
        """Return count of maximal dense increasing P-blocks."""
        return int(len(_dense_block_lengths(_permutation_from_state(state), 1)))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class PBlockCountToR:
    name: str = "p_block_count_to_R"

    def value(self, state: object) -> object:
        """Return count of maximal dense decreasing R-blocks."""
        return int(len(_dense_block_lengths(_permutation_from_state(state), -1)))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class PLongestIncreasingBlock:
    name: str = "p_longest_increasing_block"

    def value(self, state: object) -> object:
        """Return length of the longest dense increasing block."""
        return int(max(_dense_block_lengths(_permutation_from_state(state), 1)))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class PLongestDecreasingBlock:
    name: str = "p_longest_decreasing_block"

    def value(self, state: object) -> object:
        """Return length of the longest dense decreasing block."""
        return int(max(_dense_block_lengths(_permutation_from_state(state), -1)))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class PNumIncreasingRuns:
    name: str = "p_num_increasing_runs"

    def value(self, state: object) -> object:
        """Return count of maximal strict increasing contiguous runs."""
        return int(len(_increasing_run_lengths(_permutation_from_state(state))))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class PNumDecreasingRuns:
    name: str = "p_num_decreasing_runs"

    def value(self, state: object) -> object:
        """Return count of maximal strict decreasing contiguous runs."""
        return int(len(_decreasing_run_lengths(_permutation_from_state(state))))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class PLongestIncreasingRun:
    name: str = "p_longest_increasing_run"

    def value(self, state: object) -> object:
        """Return length of the longest strict increasing contiguous run."""
        return int(max(_increasing_run_lengths(_permutation_from_state(state))))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


@dataclass
class PLongestDecreasingRun:
    name: str = "p_longest_decreasing_run"

    def value(self, state: object) -> object:
        """Return length of the longest strict decreasing contiguous run."""
        return int(max(_decreasing_run_lengths(_permutation_from_state(state))))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: self.value(state)}


P_FEATURES = [
    PAdjacencyPreservationToP(),
    PAdjacencyPreservationToR(),
    PBlockCountToP(),
    PBlockCountToR(),
    PBreakpointsToP(),
    PBreakpointsToR(),
    PLongestDecreasingBlock(),
    PLongestDecreasingRun(),
    PLongestIncreasingBlock(),
    PLongestIncreasingRun(),
    PNumDecreasingRuns(),
    PNumIncreasingRuns(),
]
