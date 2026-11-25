"""Run RealState move-graph measurements with spawn-safe multiprocessing workers."""

from dataclasses import dataclass
import json
import math
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from itertools import permutations
from multiprocessing import Manager
from pathlib import Path
from queue import Empty

import numpy as np

try:
    import numba
except Exception:
    numba = None

from core import rules
from core.mechanics import apply_block_move
from core.state_model import GameState
from policies.fast_numpy.move_basis import (
    build_fastpath_move_basis,
    build_fastpath_move_metadata,
    build_fastpath_next_state_matrix,
)


STATE_DTYPE = np.uint8
RANK_DTYPE = np.uint32
DISTANCE_DTYPE = np.int8
SUPPORTED_MAX_N = 12
GRAPH_MODE_REAL = "real"
GRAPH_MODE_CANONICAL = "canonical"
GRAPH_MODE = GRAPH_MODE_CANONICAL
N_VALUES = list(range(1, 13))
USE_UNIQUE_NEXT_STATE_MATRIX = True
VALIDATE_RAW_VS_DEDUPED_EXHAUSTIVE_UP_TO_N = 8
VALIDATE_RAW_VS_DEDUPED_RANDOM_SAMPLES = 10000
VALIDATE_RAW_VS_DEDUPED = False
LEHMER_BACKEND = "numba_simple"
RUN_MULTIPROCESSING = True
MAX_WORKERS = 2
PROGRESS_UPDATE_INTERVAL_SECONDS = 5.0
EXPORT_FARTHEST_STATES_JSON = False
FARTHEST_STATES_OUTPUT_DIR = "analysis/output/farthest_states"


@dataclass(frozen=True)
class FastPathUniqueNextStateMatrix:
    """Store measurement-only successor rows deduplicated by resulting transformation."""

    raw_row_indices_in_order: tuple[int, ...]
    raw_reindex_rows: tuple[tuple[int, ...], ...]
    next_states_in_order: tuple[tuple[tuple[int, int], ...], ...]


def expected_raw_legal_move_count(n: int) -> int:
    """Return the closed-form count of raw legal block moves for n cards."""
    n = int(n)
    if n <= 1:
        return 0
    return int(n * (n - 1) * (n + 1) // 3)


def expected_canonical_state_count(n: int) -> int:
    """Return the reverse-quotient state count for n cards."""
    n = int(n)
    if n == 1:
        return 1
    return int(math.factorial(n) // 2)


def canonical_state(state: tuple[int, ...]) -> tuple[int, ...]:
    """Return the reverse-canonical representative for one permutation tuple."""
    raw = tuple(state)
    reversed_raw = tuple(reversed(raw))
    return min(raw, reversed_raw)


def canonical_state_array(states: np.ndarray) -> np.ndarray:
    """Return reverse-canonical representatives for a state array."""
    states = np.asarray(states, dtype=STATE_DTYPE)
    reversed_states = states[:, ::-1]
    choose_reversed = np.zeros(int(states.shape[0]), dtype=bool)
    undecided = np.ones(int(states.shape[0]), dtype=bool)
    for idx in range(int(states.shape[1])):
        reverse_smaller = reversed_states[:, idx] < states[:, idx]
        raw_smaller = states[:, idx] < reversed_states[:, idx]
        choose_reversed |= undecided & reverse_smaller
        undecided &= ~(reverse_smaller | raw_smaller)
    result = states.copy()
    result[choose_reversed] = reversed_states[choose_reversed]
    return result.astype(STATE_DTYPE, copy=False)


def normalize_graph_mode(graph_mode: str) -> str:
    """Normalize and validate the requested graph mode."""
    value = str(graph_mode).lower()
    if value not in (GRAPH_MODE_REAL, GRAPH_MODE_CANONICAL):
        raise RuntimeError(f"Unknown GRAPH_MODE={graph_mode!r}.")
    return value


def ensure_rank_dtype_supported(n: int) -> None:
    """Abort when the configured N cannot fit into uint32 Lehmer ranks."""
    if int(n) > SUPPORTED_MAX_N:
        raise RuntimeError(f"uint32 Lehmer ranks are only supported through N={SUPPORTED_MAX_N}.")
    if math.factorial(int(n)) - 1 > int(np.iinfo(RANK_DTYPE).max):
        raise RuntimeError(f"uint32 Lehmer ranks are too small for N={n}.")


def fastpath_rows_for_n(n: int) -> tuple[np.ndarray, object, object, object]:
    """Build FastPath metadata and return the shared raw reindex rows for n cards."""
    n = int(n)
    ensure_rank_dtype_supported(n)
    dummy = GameState.from_hand([(0, idx) for idx in range(n)], rules=rules.RULES_STD, seed=0)
    basis = build_fastpath_move_basis(dummy)
    metadata = build_fastpath_move_metadata(dummy, basis)
    matrix = build_fastpath_next_state_matrix(dummy, metadata)
    rows = np.asarray(metadata.raw_reindex_rows, dtype=STATE_DTYPE).reshape(-1, n)
    return rows, basis, metadata, matrix


def validate_fastpath_rows(n: int) -> tuple[np.ndarray, object, object, object]:
    """Validate that FastPath rows cover all raw legal moves without mirror reduction."""
    rows, basis, metadata, matrix = fastpath_rows_for_n(n)
    legal_move_count = int(len(matrix.next_states_in_order))
    expected = expected_raw_legal_move_count(n)
    if legal_move_count != expected:
        raise RuntimeError(f"FastPath legal_move_count={legal_move_count}, expected={expected} for N={n}.")
    if rows.shape != (expected, int(n)):
        raise RuntimeError(f"FastPath row shape={rows.shape}, expected={(expected, int(n))}.")
    if len(set(metadata.triplets_in_order)) != expected:
        raise RuntimeError("FastPath triplets are not unique per raw move.")
    return rows, basis, metadata, matrix


def build_fastpath_unique_next_state_matrix(metadata: object, matrix: object) -> FastPathUniqueNextStateMatrix:
    """Build a measurement-only successor matrix deduplicated by next-state transformation."""
    seen: set[tuple[tuple[int, int], ...]] = set()
    raw_row_indices: list[int] = []
    raw_reindex_rows: list[tuple[int, ...]] = []
    next_states: list[tuple[tuple[int, int], ...]] = []
    for raw_row_index, row, next_state in zip(
        metadata.raw_row_indices,
        metadata.raw_reindex_rows,
        matrix.next_states_in_order,
    ):
        next_state_key = tuple(tuple(card) for card in next_state)
        if next_state_key in seen:
            continue
        seen.add(next_state_key)
        raw_row_indices.append(int(raw_row_index))
        raw_reindex_rows.append(tuple(int(idx) for idx in row))
        next_states.append(next_state_key)
    return FastPathUniqueNextStateMatrix(
        raw_row_indices_in_order=tuple(raw_row_indices),
        raw_reindex_rows=tuple(raw_reindex_rows),
        next_states_in_order=tuple(next_states),
    )


def unique_fastpath_rows_for_n(n: int) -> tuple[np.ndarray, FastPathUniqueNextStateMatrix]:
    """Return measurement-only unique successor rows for one card count."""
    _rows, _basis, metadata, matrix = validate_fastpath_rows(int(n))
    unique_matrix = build_fastpath_unique_next_state_matrix(metadata, matrix)
    rows = np.asarray(unique_matrix.raw_reindex_rows, dtype=STATE_DTYPE).reshape(-1, int(n))
    return rows, unique_matrix


def choose_measurement_rows(
    raw_rows: np.ndarray,
    metadata: object,
    matrix: object,
    use_unique_next_state_matrix: bool,
) -> tuple[np.ndarray, int, str]:
    """Return raw or measurement-only unique rows for graph expansion."""
    if not bool(use_unique_next_state_matrix):
        return raw_rows, int(raw_rows.shape[0]), "FastPathNextStateMatrix"
    unique_matrix = build_fastpath_unique_next_state_matrix(metadata, matrix)
    rows = np.asarray(unique_matrix.raw_reindex_rows, dtype=STATE_DTYPE).reshape(-1, int(raw_rows.shape[1]))
    return rows, int(rows.shape[0]), "FastPathUniqueNextStateMatrix"


def validate_fastpath_against_legacy_sample(n: int, basis: object, matrix: object, sample_count: int = 12) -> None:
    """Validate sampled FastPath successors against apply_block_move as a legacy oracle."""
    dummy = GameState.from_hand([(0, idx) for idx in range(int(n))], rules=rules.RULES_STD, seed=0)
    limit = min(int(sample_count), len(basis.moves))
    for idx in range(limit):
        move = basis.moves[idx]
        expected, _effect = apply_block_move(tuple(dummy.seq), move["block"], int(move["shift"]))
        if tuple(expected) != tuple(matrix.next_states_in_order[idx]):
            raise RuntimeError("FastPath successor sample deviates from apply_block_move legacy oracle.")


def expand_state_tuple(state: tuple[int, ...], rows: np.ndarray) -> list[tuple[int, ...]]:
    """Expand one RealState tuple with the shared FastPath reindex rows."""
    if int(rows.shape[0]) == 0:
        return []
    return [tuple(state[int(idx)] for idx in row) for row in rows]


def expand_state_array(states: np.ndarray, rows: np.ndarray, chunk_size: int = 1000):
    """Yield chunked RealState successor arrays using the shared FastPath reindex rows."""
    if int(rows.shape[0]) == 0:
        return
    n = int(rows.shape[1])
    for start in range(0, int(states.shape[0]), int(chunk_size)):
        stop = min(start + int(chunk_size), int(states.shape[0]))
        yield states[start:stop][:, rows].reshape(-1, n)


def successor_set_for_state(state: tuple[int, ...], rows: np.ndarray) -> set[tuple[int, ...]]:
    """Return the successor set produced by rows for one state."""
    return set(expand_state_tuple(tuple(state), rows))


def validate_raw_vs_deduped_successors_for_states(
    n: int,
    raw_rows: np.ndarray,
    deduped_rows: np.ndarray,
    states: np.ndarray,
) -> dict[str, object]:
    """Validate raw and deduplicated successor sets for a provided state array."""
    checked = 0
    for state_values in np.asarray(states, dtype=STATE_DTYPE):
        state = tuple(int(value) for value in state_values.tolist())
        raw_successors = successor_set_for_state(state, raw_rows)
        deduped_successors = successor_set_for_state(state, deduped_rows)
        if raw_successors != deduped_successors:
            raw_only = sorted(raw_successors - deduped_successors)
            deduped_only = sorted(deduped_successors - raw_successors)
            raise RuntimeError(
                {
                    "validation": "raw_successor_set != deduped_successor_set",
                    "N": int(n),
                    "state": state,
                    "raw_only": raw_only[:10],
                    "deduped_only": deduped_only[:10],
                    "raw_only_count": len(raw_only),
                    "deduped_only_count": len(deduped_only),
                }
            )
        checked += 1
    return {"N": int(n), "checked_states": int(checked), "valid": True}


def validate_raw_vs_deduped_successors(
    n: int,
    exhaustive_up_to_n: int = VALIDATE_RAW_VS_DEDUPED_EXHAUSTIVE_UP_TO_N,
    random_samples: int = VALIDATE_RAW_VS_DEDUPED_RANDOM_SAMPLES,
) -> dict[str, object]:
    """Validate raw and measurement-only unique successor sets for one N."""
    n = int(n)
    raw_rows, _basis, metadata, matrix = validate_fastpath_rows(n)
    deduped_rows, unique_count, _matrix_used = choose_measurement_rows(raw_rows, metadata, matrix, True)
    if n <= int(exhaustive_up_to_n):
        states = all_permutation_states(n)
        mode = "exhaustive"
    else:
        states = random_permutation_states(n, int(random_samples), seed=3000 + n)
        mode = "random"
    result = validate_raw_vs_deduped_successors_for_states(n, raw_rows, deduped_rows, states)
    result.update(
        {
            "mode": mode,
            "raw_row_count": int(raw_rows.shape[0]),
            "unique_successor_row_count": int(unique_count),
            "exhaustive_up_to_n": int(exhaustive_up_to_n),
            "random_samples_requested": int(random_samples),
        }
    )
    return result


def validate_raw_vs_deduped_successors_by_n(
    n_values: list[int],
    exhaustive_up_to_n: int = VALIDATE_RAW_VS_DEDUPED_EXHAUSTIVE_UP_TO_N,
    random_samples: int = VALIDATE_RAW_VS_DEDUPED_RANDOM_SAMPLES,
) -> dict[int, dict[str, object]]:
    """Validate raw and measurement-only unique successor sets for multiple N values."""
    return {
        int(n): validate_raw_vs_deduped_successors(int(n), exhaustive_up_to_n, random_samples)
        for n in n_values
    }


def sampled_farthest_states(farthest_states: list[tuple[int, ...]]) -> list[tuple[int, ...]]:
    """Return deterministic farthest-state examples using edge and middle sampling."""
    ordered = sorted(tuple(state) for state in farthest_states)
    count = len(ordered)
    if count < 10:
        return ordered
    middle_start = max(0, (count // 2) - 1)
    sample = ordered[:3] + ordered[middle_start : middle_start + 3] + ordered[-3:]
    deduped = []
    for state in sample:
        if state not in deduped:
            deduped.append(state)
    return deduped


def factorial_weights(n: int) -> np.ndarray:
    """Return uint32 Lehmer-rank factorial weights for n positions."""
    ensure_rank_dtype_supported(n)
    return np.asarray([math.factorial(int(n) - 1 - idx) for idx in range(int(n))], dtype=RANK_DTYPE)


def lehmer_rank_states_numpy(states: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Return uint32 Lehmer ranks with the NumPy reference backend."""
    states = np.asarray(states, dtype=STATE_DTYPE)
    ranks = np.zeros(int(states.shape[0]), dtype=RANK_DTYPE)
    n = int(states.shape[1])
    for idx in range(n - 1):
        smaller_right = np.sum(states[:, idx + 1 :] < states[:, idx : idx + 1], axis=1, dtype=RANK_DTYPE)
        ranks += smaller_right.astype(RANK_DTYPE, copy=False) * RANK_DTYPE(weights[idx])
    return ranks


if numba is not None:

    @numba.njit(cache=True)
    def _lehmer_rank_states_numba_simple(states: np.ndarray, weights: np.ndarray) -> np.ndarray:
        """Return uint32 Lehmer ranks with a temporary-free Numba loop."""
        ranks = np.empty(states.shape[0], dtype=np.uint32)
        n = states.shape[1]
        for row_idx in range(states.shape[0]):
            rank = np.uint32(0)
            for idx in range(n - 1):
                smaller = np.uint32(0)
                value = states[row_idx, idx]
                for right_idx in range(idx + 1, n):
                    if states[row_idx, right_idx] < value:
                        smaller += np.uint32(1)
                rank += smaller * weights[idx]
            ranks[row_idx] = rank
        return ranks

    @numba.njit(cache=True, parallel=True)
    def _lehmer_rank_states_numba_parallel(states: np.ndarray, weights: np.ndarray) -> np.ndarray:
        """Return uint32 Lehmer ranks with Numba prange row parallelism."""
        ranks = np.empty(states.shape[0], dtype=np.uint32)
        n = states.shape[1]
        for row_idx in numba.prange(states.shape[0]):
            rank = np.uint32(0)
            for idx in range(n - 1):
                smaller = np.uint32(0)
                value = states[row_idx, idx]
                for right_idx in range(idx + 1, n):
                    if states[row_idx, right_idx] < value:
                        smaller += np.uint32(1)
                rank += smaller * weights[idx]
            ranks[row_idx] = rank
        return ranks

    @numba.njit(cache=True)
    def _canonical_lehmer_rank_states_numba_simple(states: np.ndarray, weights: np.ndarray) -> np.ndarray:
        """Return uint32 Lehmer ranks for reverse-canonical representatives."""
        ranks = np.empty(states.shape[0], dtype=np.uint32)
        n = states.shape[1]
        for row_idx in range(states.shape[0]):
            use_reversed = False
            for idx in range(n):
                raw_value = states[row_idx, idx]
                reverse_value = states[row_idx, n - 1 - idx]
                if reverse_value < raw_value:
                    use_reversed = True
                    break
                if raw_value < reverse_value:
                    break

            rank = np.uint32(0)
            for idx in range(n - 1):
                smaller = np.uint32(0)
                value = states[row_idx, n - 1 - idx] if use_reversed else states[row_idx, idx]
                for right_idx in range(idx + 1, n):
                    other = states[row_idx, n - 1 - right_idx] if use_reversed else states[row_idx, right_idx]
                    if other < value:
                        smaller += np.uint32(1)
                rank += smaller * weights[idx]
            ranks[row_idx] = rank
        return ranks

    @numba.njit(cache=True, parallel=True)
    def _canonical_lehmer_rank_states_numba_parallel(states: np.ndarray, weights: np.ndarray) -> np.ndarray:
        """Return uint32 canonical Lehmer ranks with Numba prange row parallelism."""
        ranks = np.empty(states.shape[0], dtype=np.uint32)
        n = states.shape[1]
        for row_idx in numba.prange(states.shape[0]):
            use_reversed = False
            for idx in range(n):
                raw_value = states[row_idx, idx]
                reverse_value = states[row_idx, n - 1 - idx]
                if reverse_value < raw_value:
                    use_reversed = True
                    break
                if raw_value < reverse_value:
                    break

            rank = np.uint32(0)
            for idx in range(n - 1):
                smaller = np.uint32(0)
                value = states[row_idx, n - 1 - idx] if use_reversed else states[row_idx, idx]
                for right_idx in range(idx + 1, n):
                    other = states[row_idx, n - 1 - right_idx] if use_reversed else states[row_idx, right_idx]
                    if other < value:
                        smaller += np.uint32(1)
                rank += smaller * weights[idx]
            ranks[row_idx] = rank
        return ranks

else:
    _lehmer_rank_states_numba_simple = None
    _lehmer_rank_states_numba_parallel = None
    _canonical_lehmer_rank_states_numba_simple = None
    _canonical_lehmer_rank_states_numba_parallel = None


def configure_numba_threads(numba_num_threads: int | None = None) -> int | None:
    """Set and return the active Numba thread count when Numba is available."""
    if numba is None:
        return None
    if numba_num_threads is not None:
        threads = max(1, int(numba_num_threads))
        numba.set_num_threads(threads)
    return int(numba.get_num_threads())


def resolve_lehmer_backend(backend: str) -> tuple[str, bool]:
    """Resolve a requested Lehmer backend and report whether fallback was needed."""
    requested = str(backend)
    if requested in ("numba_simple", "numba_parallel") and _lehmer_rank_states_numba_simple is None:
        return "numpy", True
    if requested not in ("numpy", "numba_simple", "numba_parallel"):
        raise RuntimeError(f"Unknown LEHMER_BACKEND={backend!r}.")
    return requested, False


def lehmer_rank_states(states: np.ndarray, weights: np.ndarray, backend: str = "numpy") -> np.ndarray:
    """Return uint32 Lehmer ranks using the selected backend."""
    resolved_backend, _fallback_active = resolve_lehmer_backend(backend)
    states = np.asarray(states, dtype=STATE_DTYPE)
    weights = np.asarray(weights, dtype=RANK_DTYPE)
    if resolved_backend == "numba_simple":
        return _lehmer_rank_states_numba_simple(states, weights)
    if resolved_backend == "numba_parallel":
        return _lehmer_rank_states_numba_parallel(states, weights)
    return lehmer_rank_states_numpy(states, weights)


def canonical_lehmer_rank_states(states: np.ndarray, weights: np.ndarray, backend: str = "numpy") -> np.ndarray:
    """Return uint32 Lehmer ranks of reverse-canonical representatives."""
    resolved_backend, _fallback_active = resolve_lehmer_backend(backend)
    states = np.asarray(states, dtype=STATE_DTYPE)
    weights = np.asarray(weights, dtype=RANK_DTYPE)
    if resolved_backend == "numba_simple":
        return _canonical_lehmer_rank_states_numba_simple(states, weights)
    if resolved_backend == "numba_parallel":
        return _canonical_lehmer_rank_states_numba_parallel(states, weights)
    return lehmer_rank_states_numpy(canonical_state_array(states), weights)


def warmup_lehmer_backend(backend: str, n: int = 4) -> None:
    """Compile or initialize the selected Lehmer backend with a small sample."""
    weights = factorial_weights(int(n))
    sample = np.asarray([tuple(range(int(n)))], dtype=STATE_DTYPE)
    _ = lehmer_rank_states(sample, weights, backend)
    _ = canonical_lehmer_rank_states(sample, weights, backend)


def canonical_lehmer_rank_state(state: tuple[int, ...], weights: np.ndarray, backend: str = "numpy") -> int:
    """Return the Lehmer rank for one reverse-canonical permutation."""
    array = np.asarray([state], dtype=STATE_DTYPE)
    return int(canonical_lehmer_rank_states(array, weights, backend)[0])


def canonicalize_states_by_indices(states: np.ndarray, indices: np.ndarray) -> np.ndarray:
    """Return reverse-canonical states for selected row indices."""
    if int(indices.shape[0]) == 0:
        return np.empty((0, int(states.shape[1])), dtype=STATE_DTYPE)
    return canonical_state_array(states[indices])


def lehmer_rank_state(state: tuple[int, ...], weights: np.ndarray, backend: str = "numpy") -> int:
    """Return the Lehmer rank for one RealState permutation."""
    array = np.asarray([state], dtype=STATE_DTYPE)
    return int(lehmer_rank_states(array, weights, backend)[0])


def lehmer_unrank(rank: int, n: int) -> tuple[int, ...]:
    """Return the RealState permutation for one Lehmer rank."""
    remaining = list(range(int(n)))
    value = int(rank)
    result = []
    for position in range(int(n) - 1, -1, -1):
        factor = math.factorial(position)
        index = value // factor if factor else 0
        value = value % factor if factor else 0
        result.append(remaining.pop(index))
    return tuple(result)


def sampled_farthest_states_from_ranks(farthest_ranks: np.ndarray, n: int) -> list[tuple[int, ...]]:
    """Return deterministic farthest-state examples from sorted Lehmer ranks."""
    farthest_ranks = np.asarray(farthest_ranks, dtype=RANK_DTYPE)
    count = int(farthest_ranks.shape[0])
    if count < 10:
        selected = [int(rank) for rank in farthest_ranks.tolist()]
    else:
        middle_start = max(0, (count // 2) - 1)
        selected = (
            [int(rank) for rank in farthest_ranks[:3].tolist()]
            + [int(rank) for rank in farthest_ranks[middle_start : middle_start + 3].tolist()]
            + [int(rank) for rank in farthest_ranks[-3:].tolist()]
        )
    deduped = []
    for rank in selected:
        if rank not in deduped:
            deduped.append(rank)
    return [lehmer_unrank(rank, n) for rank in deduped]


def default_farthest_states_json_path(output_dir: str | Path, graph_mode: str, n: int) -> Path:
    """Return the per-N farthest-state JSON output path."""
    return Path(output_dir) / f"farthest_states_{str(graph_mode)}_N{int(n)}.json"


def write_farthest_states_json(
    output_path: str | Path,
    metadata: dict[str, object],
    states: object,
) -> str:
    """Write farthest states as a streaming JSON object and return the path."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("{\n")
        handle.write('  "metadata": ')
        handle.write(json.dumps(metadata, sort_keys=True))
        handle.write(',\n  "farthest_states": [\n')
        first = True
        count = 0
        for state in states:
            if not first:
                handle.write(",\n")
            handle.write("    ")
            handle.write(json.dumps([int(value) for value in state]))
            first = False
            count += 1
        handle.write("\n  ],\n")
        handle.write(f'  "written_state_count": {int(count)}\n')
        handle.write("}\n")
    return str(path)


def states_from_ranks(ranks: np.ndarray, n: int):
    """Yield RealState tuples from Lehmer ranks."""
    for rank in np.asarray(ranks, dtype=RANK_DTYPE).tolist():
        yield lehmer_unrank(int(rank), int(n))


def build_progress_event(
    n: int,
    depth: int,
    reached: int,
    expected: int,
    started: float,
    implementation: str,
) -> dict[str, object]:
    """Build one progress event with an ETA estimate."""
    elapsed = time.perf_counter() - started
    reached_percent = 100.0 * float(reached) / float(expected) if expected else 100.0
    remaining = (elapsed / float(reached)) * float(expected - reached) if reached > 0 else None
    return {
        "event": "progress",
        "N": int(n),
        "implementation": implementation,
        "distance_layer": int(depth),
        "reached_states": int(reached),
        "expected_permutations": int(expected),
        "expected_states": int(expected),
        "reached_percent": round(reached_percent, 6),
        "elapsed_seconds": round(float(elapsed), 2),
        "estimated_remaining_seconds": None if remaining is None else round(float(remaining), 2),
        "eta_is_estimate": True,
    }


def emit_progress(
    progress_queue: object,
    n: int,
    depth: int,
    reached: int,
    expected: int,
    started: float,
    implementation: str,
) -> None:
    """Send or print one distinguishable progress event."""
    event = build_progress_event(n, depth, reached, expected, started, implementation)
    if progress_queue is not None:
        progress_queue.put(event)
    else:
        print(event, flush=True)


def run_set_bfs(
    n: int,
    rows: np.ndarray,
    progress_interval_seconds: float = 5.0,
    progress_queue: object = None,
    export_farthest_states_json: bool = EXPORT_FARTHEST_STATES_JSON,
    farthest_states_output_dir: str | Path = FARTHEST_STATES_OUTPUT_DIR,
) -> dict[str, object]:
    """Measure the RealState graph with layered Python-set BFS for small-N comparison."""
    started = time.perf_counter()
    n = int(n)
    perfect_state = tuple(range(n))
    reverse_state = tuple(reversed(perfect_state))
    expected_permutations = math.factorial(n)
    visited = {perfect_state}
    frontier_current = {perfect_state}
    distance_histogram = {0: 1}
    reverse_distance = 0 if reverse_state == perfect_state else None
    depth = 0
    farthest_states = [perfect_state]
    last_progress = started
    emit_progress(progress_queue, n, depth, len(visited), expected_permutations, started, "set_bfs")

    while frontier_current and len(visited) < expected_permutations:
        frontier_next = set()
        for state in frontier_current:
            for successor in expand_state_tuple(state, rows):
                if successor not in visited:
                    frontier_next.add(successor)
        frontier_next.difference_update(visited)
        if not frontier_next:
            break
        depth += 1
        visited.update(frontier_next)
        distance_histogram[depth] = len(frontier_next)
        farthest_states = sorted(frontier_next)
        if reverse_distance is None and reverse_state in frontier_next:
            reverse_distance = depth
        now = time.perf_counter()
        if now - last_progress >= float(progress_interval_seconds):
            emit_progress(progress_queue, n, depth, len(visited), expected_permutations, started, "set_bfs")
            last_progress = now
        frontier_current = frontier_next

    runtime_seconds = time.perf_counter() - started
    reached_states = len(visited)
    max_distance = max(distance_histogram)
    farthest_states_json_path = None
    if bool(export_farthest_states_json):
        farthest_states_json_path = write_farthest_states_json(
            default_farthest_states_json_path(farthest_states_output_dir, GRAPH_MODE_REAL, n),
            {
                "N": n,
                "graph_mode": GRAPH_MODE_REAL,
                "max_distance": max_distance,
                "count_farthest_states": int(distance_histogram[max_distance]),
                "state_format": "list[int]",
            },
            farthest_states,
        )
    emit_progress(progress_queue, n, max_distance, reached_states, expected_permutations, started, "set_bfs")
    return {
        "N": n,
        "graph_mode": GRAPH_MODE_REAL,
        "legal_move_count": int(rows.shape[0]),
        "legal_move_count_raw": int(rows.shape[0]),
        "unique_successor_row_count": int(rows.shape[0]),
        "expected_legal_move_count": expected_raw_legal_move_count(n),
        "expected_raw_legal_move_count": expected_raw_legal_move_count(n),
        "expected_permutations": expected_permutations,
        "expected_real_permutations": expected_permutations,
        "expected_canonical_states": expected_canonical_state_count(n),
        "reached_states": reached_states,
        "all_reached": reached_states == expected_permutations,
        "max_distance": max_distance,
        "distance_histogram": distance_histogram,
        "count_farthest_states": distance_histogram[max_distance],
        "farthest_states_examples": sampled_farthest_states(farthest_states),
        "farthest_states_json_path": farthest_states_json_path,
        "perfect_state": perfect_state,
        "reverse_state": reverse_state,
        "reverse_perfect_state": reverse_state,
        "canonical_perfect_state": canonical_state(perfect_state),
        "reverse_distance_raw_optional": reverse_distance,
        "reverse_distance": reverse_distance,
        "reverse_distance_canonical": 0 if canonical_state(reverse_state) == canonical_state(perfect_state) else None,
        "runtime_seconds": runtime_seconds,
        "matrix_used": "FastPathNextStateMatrix",
        "validation_raw_vs_deduped": None,
        "implementation_used": "set_bfs",
        "progress_update_interval_seconds": float(progress_interval_seconds),
        "completed": reached_states == expected_permutations,
    }


def run_lehmer_rank_bfs(
    n: int,
    rows: np.ndarray,
    progress_interval_seconds: float = 5.0,
    chunk_size: int = 1000,
    progress_queue: object = None,
    lehmer_backend: str = "numba_simple",
    numba_num_threads: int | None = None,
    export_farthest_states_json: bool = EXPORT_FARTHEST_STATES_JSON,
    farthest_states_output_dir: str | Path = FARTHEST_STATES_OUTPUT_DIR,
) -> dict[str, object]:
    """Measure the RealState graph with layered Lehmer-rank BFS and NumPy arrays."""
    started = time.perf_counter()
    n = int(n)
    ensure_rank_dtype_supported(n)
    resolved_backend, fallback_active = resolve_lehmer_backend(lehmer_backend)
    active_numba_threads = configure_numba_threads(numba_num_threads) if resolved_backend == "numba_parallel" else None
    warmup_lehmer_backend(resolved_backend, min(max(n, 1), 4))
    perfect_state = tuple(range(n))
    reverse_state = tuple(reversed(perfect_state))
    expected_permutations = math.factorial(n)
    weights = factorial_weights(n)
    distances = np.full(expected_permutations, -1, dtype=DISTANCE_DTYPE)
    frontier_current = np.asarray([perfect_state], dtype=STATE_DTYPE)
    distances[0] = 0
    distance_histogram = {0: 1}
    reverse_rank = lehmer_rank_state(reverse_state, weights, resolved_backend)
    reverse_distance = 0 if reverse_rank == 0 else None
    depth = 0
    last_progress = started
    emit_progress(progress_queue, n, depth, 1, expected_permutations, started, "lehmer_rank_bfs")

    while int(frontier_current.shape[0]) > 0 and int(np.count_nonzero(distances >= 0)) < expected_permutations:
        next_parts = []
        for candidates in expand_state_array(frontier_current, rows, chunk_size=chunk_size):
            candidate_ranks = lehmer_rank_states(candidates, weights, resolved_backend)
            unseen_mask = distances[candidate_ranks] < 0
            if not bool(np.any(unseen_mask)):
                continue
            unseen_ranks = candidate_ranks[unseen_mask]
            unseen_states = candidates[unseen_mask]
            unique_ranks, unique_indices = np.unique(unseen_ranks, return_index=True)
            distances[unique_ranks] = depth + 1
            next_parts.append(unseen_states[unique_indices])
        if not next_parts:
            break
        if depth + 1 > int(np.iinfo(DISTANCE_DTYPE).max):
            raise RuntimeError(f"distance dtype {DISTANCE_DTYPE} would overflow at layer {depth + 1}.")
        depth += 1
        frontier_current = np.vstack(next_parts).astype(STATE_DTYPE, copy=False)
        frontier_ranks = lehmer_rank_states(frontier_current, weights, resolved_backend)
        unique_frontier_ranks, unique_frontier_indices = np.unique(frontier_ranks, return_index=True)
        frontier_current = frontier_current[unique_frontier_indices]
        distances[unique_frontier_ranks] = depth
        distance_histogram[depth] = int(unique_frontier_ranks.shape[0])
        if reverse_distance is None and int(distances[reverse_rank]) >= 0:
            reverse_distance = int(distances[reverse_rank])
        now = time.perf_counter()
        reached_so_far = int(np.count_nonzero(distances >= 0))
        if now - last_progress >= float(progress_interval_seconds):
            emit_progress(progress_queue, n, depth, reached_so_far, expected_permutations, started, "lehmer_rank_bfs")
            last_progress = now

    runtime_seconds = time.perf_counter() - started
    reached_states = int(np.count_nonzero(distances >= 0))
    max_distance = int(distances.max())
    farthest_ranks = np.flatnonzero(distances == max_distance)
    farthest_states_examples = sampled_farthest_states_from_ranks(farthest_ranks, n)
    farthest_states_json_path = None
    if bool(export_farthest_states_json):
        farthest_states_json_path = write_farthest_states_json(
            default_farthest_states_json_path(farthest_states_output_dir, GRAPH_MODE_REAL, n),
            {
                "N": n,
                "graph_mode": GRAPH_MODE_REAL,
                "max_distance": max_distance,
                "count_farthest_states": int(farthest_ranks.shape[0]),
                "state_format": "list[int]",
            },
            states_from_ranks(farthest_ranks, n),
        )
    emit_progress(progress_queue, n, max_distance, reached_states, expected_permutations, started, "lehmer_rank_bfs")
    return {
        "N": n,
        "graph_mode": GRAPH_MODE_REAL,
        "legal_move_count": int(rows.shape[0]),
        "legal_move_count_raw": int(rows.shape[0]),
        "unique_successor_row_count": int(rows.shape[0]),
        "expected_legal_move_count": expected_raw_legal_move_count(n),
        "expected_raw_legal_move_count": expected_raw_legal_move_count(n),
        "expected_permutations": expected_permutations,
        "expected_real_permutations": expected_permutations,
        "expected_canonical_states": expected_canonical_state_count(n),
        "reached_states": reached_states,
        "all_reached": reached_states == expected_permutations,
        "max_distance": max_distance,
        "distance_histogram": distance_histogram,
        "count_farthest_states": int(farthest_ranks.shape[0]),
        "farthest_states_examples": farthest_states_examples,
        "farthest_states_json_path": farthest_states_json_path,
        "perfect_state": perfect_state,
        "reverse_state": reverse_state,
        "reverse_perfect_state": reverse_state,
        "canonical_perfect_state": canonical_state(perfect_state),
        "reverse_distance_raw_optional": None if reverse_distance is None else int(reverse_distance),
        "reverse_distance": None if reverse_distance is None else int(reverse_distance),
        "reverse_distance_canonical": 0 if canonical_state(reverse_state) == canonical_state(perfect_state) else None,
        "runtime_seconds": runtime_seconds,
        "matrix_used": "FastPathNextStateMatrix",
        "validation_raw_vs_deduped": None,
        "implementation_used": "lehmer_rank_bfs",
        "progress_update_interval_seconds": float(progress_interval_seconds),
        "completed": reached_states == expected_permutations,
        "lehmer_backend": resolved_backend,
        "lehmer_backend_requested": str(lehmer_backend),
        "lehmer_backend_fallback_active": bool(fallback_active),
        "rank_dtype": str(np.dtype(RANK_DTYPE)),
        "state_dtype": str(np.dtype(STATE_DTYPE)),
        "distances_dtype": str(np.dtype(DISTANCE_DTYPE)),
        "numba_num_threads": active_numba_threads,
    }


def run_canonical_lehmer_rank_bfs(
    n: int,
    raw_rows: np.ndarray,
    rows: np.ndarray,
    unique_successor_row_count: int,
    matrix_used: str,
    validation_raw_vs_deduped: dict[str, object] | None = None,
    progress_interval_seconds: float = 5.0,
    chunk_size: int = 1000,
    progress_queue: object = None,
    lehmer_backend: str = "numba_simple",
    numba_num_threads: int | None = None,
    export_farthest_states_json: bool = EXPORT_FARTHEST_STATES_JSON,
    farthest_states_output_dir: str | Path = FARTHEST_STATES_OUTPUT_DIR,
) -> dict[str, object]:
    """Measure the reverse-canonical quotient graph with layered Lehmer-rank BFS."""
    started = time.perf_counter()
    n = int(n)
    ensure_rank_dtype_supported(n)
    resolved_backend, fallback_active = resolve_lehmer_backend(lehmer_backend)
    active_numba_threads = configure_numba_threads(numba_num_threads) if resolved_backend == "numba_parallel" else None
    warmup_lehmer_backend(resolved_backend, min(max(n, 1), 4))
    perfect_state = tuple(range(n))
    reverse_state = tuple(reversed(perfect_state))
    canonical_perfect = canonical_state(perfect_state)
    expected_real_permutations = math.factorial(n)
    expected_canonical_states = expected_canonical_state_count(n)
    weights = factorial_weights(n)
    distances = np.full(expected_real_permutations, -1, dtype=DISTANCE_DTYPE)
    frontier_current = np.asarray([canonical_perfect], dtype=STATE_DTYPE)
    perfect_rank = canonical_lehmer_rank_state(canonical_perfect, weights, resolved_backend)
    distances[perfect_rank] = 0
    distance_histogram = {0: 1}
    depth = 0
    reached_states = 1
    last_progress = started
    emit_progress(
        progress_queue,
        n,
        depth,
        reached_states,
        expected_canonical_states,
        started,
        "canonical_lehmer_rank_bfs",
    )

    while int(frontier_current.shape[0]) > 0 and reached_states < expected_canonical_states:
        if depth + 1 > int(np.iinfo(DISTANCE_DTYPE).max):
            raise RuntimeError(f"distance dtype {DISTANCE_DTYPE} would overflow at layer {depth + 1}.")
        next_parts = []
        for candidates in expand_state_array(frontier_current, rows, chunk_size=chunk_size):
            candidate_ranks = canonical_lehmer_rank_states(candidates, weights, resolved_backend)
            unseen_mask = distances[candidate_ranks] < 0
            if not bool(np.any(unseen_mask)):
                continue
            unseen_ranks = candidate_ranks[unseen_mask]
            unseen_indices = np.flatnonzero(unseen_mask)
            unique_ranks, unique_indices = np.unique(unseen_ranks, return_index=True)
            distances[unique_ranks] = depth + 1
            next_parts.append(canonicalize_states_by_indices(candidates, unseen_indices[unique_indices]))
        if not next_parts:
            break
        depth += 1
        frontier_current = np.vstack(next_parts).astype(STATE_DTYPE, copy=False)
        frontier_ranks = canonical_lehmer_rank_states(frontier_current, weights, resolved_backend)
        unique_frontier_ranks, unique_frontier_indices = np.unique(frontier_ranks, return_index=True)
        frontier_current = frontier_current[unique_frontier_indices]
        distances[unique_frontier_ranks] = depth
        reached_states = int(np.count_nonzero(distances >= 0))
        distance_histogram[depth] = int(unique_frontier_ranks.shape[0])
        now = time.perf_counter()
        if now - last_progress >= float(progress_interval_seconds):
            emit_progress(
                progress_queue,
                n,
                depth,
                reached_states,
                expected_canonical_states,
                started,
                "canonical_lehmer_rank_bfs",
            )
            last_progress = now

    runtime_seconds = time.perf_counter() - started
    reached_states = int(np.count_nonzero(distances >= 0))
    max_distance = int(distances.max())
    farthest_ranks = np.flatnonzero(distances == max_distance)
    farthest_states_examples = sampled_farthest_states_from_ranks(farthest_ranks, n)
    farthest_states_json_path = None
    if bool(export_farthest_states_json):
        farthest_states_json_path = write_farthest_states_json(
            default_farthest_states_json_path(farthest_states_output_dir, GRAPH_MODE_CANONICAL, n),
            {
                "N": n,
                "graph_mode": GRAPH_MODE_CANONICAL,
                "max_distance": max_distance,
                "count_farthest_states": int(farthest_ranks.shape[0]),
                "state_format": "list[int]",
            },
            states_from_ranks(farthest_ranks, n),
        )
    reverse_distance_canonical = 0 if canonical_state(reverse_state) == canonical_perfect else None
    emit_progress(
        progress_queue,
        n,
        max_distance,
        reached_states,
        expected_canonical_states,
        started,
        "canonical_lehmer_rank_bfs",
    )
    if reached_states != expected_canonical_states:
        raise RuntimeError(
            f"Canonical BFS reached {reached_states} states, expected {expected_canonical_states} for N={n}."
        )
    if reverse_distance_canonical != 0:
        raise RuntimeError(f"reverse_distance_canonical={reverse_distance_canonical}, expected 0 for N={n}.")
    return {
        "N": n,
        "graph_mode": GRAPH_MODE_CANONICAL,
        "legal_move_count": int(raw_rows.shape[0]),
        "legal_move_count_raw": int(raw_rows.shape[0]),
        "unique_successor_row_count": int(unique_successor_row_count),
        "expected_legal_move_count": expected_raw_legal_move_count(n),
        "expected_raw_legal_move_count": expected_raw_legal_move_count(n),
        "expected_permutations": expected_real_permutations,
        "expected_real_permutations": expected_real_permutations,
        "expected_canonical_states": expected_canonical_states,
        "reached_states": reached_states,
        "all_reached": reached_states == expected_canonical_states,
        "max_distance": max_distance,
        "distance_histogram": distance_histogram,
        "count_farthest_states": int(farthest_ranks.shape[0]),
        "farthest_states_examples": farthest_states_examples,
        "farthest_states_json_path": farthest_states_json_path,
        "perfect_state": perfect_state,
        "reverse_state": reverse_state,
        "reverse_perfect_state": reverse_state,
        "canonical_perfect_state": canonical_perfect,
        "reverse_distance_raw_optional": None,
        "reverse_distance": reverse_distance_canonical,
        "reverse_distance_canonical": reverse_distance_canonical,
        "runtime_seconds": runtime_seconds,
        "matrix_used": matrix_used,
        "validation_raw_vs_deduped": validation_raw_vs_deduped,
        "implementation_used": "canonical_lehmer_rank_bfs",
        "progress_update_interval_seconds": float(progress_interval_seconds),
        "completed": reached_states == expected_canonical_states,
        "lehmer_backend": resolved_backend,
        "lehmer_backend_requested": str(lehmer_backend),
        "lehmer_backend_fallback_active": bool(fallback_active),
        "rank_dtype": str(np.dtype(RANK_DTYPE)),
        "state_dtype": str(np.dtype(STATE_DTYPE)),
        "distances_dtype": str(np.dtype(DISTANCE_DTYPE)),
        "numba_num_threads": active_numba_threads,
    }


def compare_bfs_results(set_result: dict[str, object], rank_result: dict[str, object]) -> dict[str, bool]:
    """Compare core BFS outputs for equality between Set-BFS and Rank-BFS."""
    keys = (
        "reached_states",
        "all_reached",
        "max_distance",
        "distance_histogram",
        "reverse_distance",
        "count_farthest_states",
    )
    comparison = {key: set_result[key] == rank_result[key] for key in keys}
    if not all(comparison.values()):
        raise RuntimeError({"comparison_failed": comparison, "set": set_result, "rank": rank_result})
    return comparison


def all_permutation_states(n: int) -> np.ndarray:
    """Return all RealState permutations for small exhaustive rank validation."""
    return np.asarray(list(permutations(range(int(n)))), dtype=STATE_DTYPE)


def random_permutation_states(n: int, sample_size: int, seed: int = 0) -> np.ndarray:
    """Return deterministic unique random permutations plus min/max-rank endpoints."""
    n = int(n)
    target = max(2, int(sample_size))
    rng = np.random.default_rng(int(seed))
    states = {tuple(range(n)), tuple(reversed(range(n)))}
    attempts = 0
    max_attempts = target * 20
    while len(states) < target and attempts < max_attempts:
        states.add(tuple(int(value) for value in rng.permutation(n).tolist()))
        attempts += 1
    return np.asarray(sorted(states), dtype=STATE_DTYPE)


def validate_rank_array(ranks: np.ndarray, expected_count: int | None = None) -> None:
    """Validate rank dtype, uniqueness, and optional count."""
    if ranks.dtype != np.dtype(RANK_DTYPE):
        raise RuntimeError(f"Rank dtype {ranks.dtype} != {np.dtype(RANK_DTYPE)}.")
    if expected_count is not None and int(ranks.shape[0]) != int(expected_count):
        raise RuntimeError(f"Rank count {ranks.shape[0]} != {expected_count}.")
    if len(set(int(rank) for rank in ranks.tolist())) != int(ranks.shape[0]):
        raise RuntimeError("Lehmer ranks are not unique for unique permutations.")


def validate_lehmer_backends(
    exhaustive_max_n: int = 8,
    random_min_n: int = 9,
    random_max_n: int = 12,
    random_sample_size: int = 5000,
) -> dict[str, object]:
    """Validate NumPy and optional Numba Lehmer backends against each other."""
    backend_status = {
        "numba_available": _lehmer_rank_states_numba_simple is not None,
        "exhaustive": {},
        "random": {},
    }
    if _lehmer_rank_states_numba_simple is not None:
        warmup_lehmer_backend("numba_simple", min(4, exhaustive_max_n))

    for n in range(1, int(exhaustive_max_n) + 1):
        states = all_permutation_states(n)
        weights = factorial_weights(n)
        numpy_ranks = lehmer_rank_states(states, weights, "numpy")
        validate_rank_array(numpy_ranks, math.factorial(n))
        if int(numpy_ranks.min()) != 0 or int(numpy_ranks.max()) != math.factorial(n) - 1:
            raise RuntimeError(f"NumPy rank range invalid for N={n}.")
        entry = {
            "count": int(states.shape[0]),
            "numpy_dtype": str(numpy_ranks.dtype),
            "min_rank": int(numpy_ranks.min()),
            "max_rank": int(numpy_ranks.max()),
        }
        if _lehmer_rank_states_numba_simple is not None:
            numba_ranks = lehmer_rank_states(states, weights, "numba_simple")
            validate_rank_array(numba_ranks, math.factorial(n))
            if not bool(np.array_equal(numpy_ranks, numba_ranks)):
                raise RuntimeError(f"NumPy and numba_simple ranks differ for N={n}.")
            entry["numba_dtype"] = str(numba_ranks.dtype)
            entry["numba_matches_numpy"] = True
            parallel_ranks = lehmer_rank_states(states, weights, "numba_parallel")
            validate_rank_array(parallel_ranks, math.factorial(n))
            if not bool(np.array_equal(numpy_ranks, parallel_ranks)):
                raise RuntimeError(f"NumPy and numba_parallel ranks differ for N={n}.")
            entry["numba_parallel_dtype"] = str(parallel_ranks.dtype)
            entry["numba_parallel_matches_numpy"] = True
        backend_status["exhaustive"][n] = entry

    for n in range(int(random_min_n), int(random_max_n) + 1):
        states = random_permutation_states(n, int(random_sample_size), seed=1000 + n)
        weights = factorial_weights(n)
        numpy_ranks = lehmer_rank_states(states, weights, "numpy")
        validate_rank_array(numpy_ranks, int(states.shape[0]))
        if int(numpy_ranks.min()) != 0 or int(numpy_ranks.max()) != math.factorial(n) - 1:
            raise RuntimeError(f"Random validation rank endpoints missing for N={n}.")
        entry = {
            "count": int(states.shape[0]),
            "numpy_dtype": str(numpy_ranks.dtype),
            "min_rank": int(numpy_ranks.min()),
            "max_rank": int(numpy_ranks.max()),
        }
        if _lehmer_rank_states_numba_simple is not None:
            numba_ranks = lehmer_rank_states(states, weights, "numba_simple")
            validate_rank_array(numba_ranks, int(states.shape[0]))
            if not bool(np.array_equal(numpy_ranks, numba_ranks)):
                raise RuntimeError(f"NumPy and numba_simple random ranks differ for N={n}.")
            entry["numba_dtype"] = str(numba_ranks.dtype)
            entry["numba_matches_numpy"] = True
            parallel_ranks = lehmer_rank_states(states, weights, "numba_parallel")
            validate_rank_array(parallel_ranks, int(states.shape[0]))
            if not bool(np.array_equal(numpy_ranks, parallel_ranks)):
                raise RuntimeError(f"NumPy and numba_parallel random ranks differ for N={n}.")
            entry["numba_parallel_dtype"] = str(parallel_ranks.dtype)
            entry["numba_parallel_matches_numpy"] = True
        backend_status["random"][n] = entry
    return backend_status


def benchmark_lehmer_backends(
    n_values: tuple[int, ...] = (8, 9, 10),
    sample_size: int = 50000,
    numba_num_threads: int | None = None,
) -> dict[int, dict[str, object]]:
    """Benchmark NumPy and optional Numba Lehmer ranking on deterministic samples."""
    results = {}
    if _lehmer_rank_states_numba_simple is not None:
        active_threads = configure_numba_threads(numba_num_threads)
        warmup_lehmer_backend("numba_simple", 4)
        warmup_lehmer_backend("numba_parallel", 4)
    else:
        active_threads = None
    for n in n_values:
        states = random_permutation_states(int(n), int(sample_size), seed=2000 + int(n))
        weights = factorial_weights(int(n))
        entry = {
            "sample_count": int(states.shape[0]),
            "state_dtype": str(states.dtype),
            "rank_dtype": str(np.dtype(RANK_DTYPE)),
            "estimated_input_ram_bytes": int(states.nbytes),
            "numba_num_threads": active_threads,
        }

        started = time.perf_counter()
        numpy_ranks = lehmer_rank_states(states, weights, "numpy")
        numpy_runtime = time.perf_counter() - started
        entry["numpy_runtime_seconds"] = float(numpy_runtime)
        entry["numpy_rank_ram_bytes"] = int(numpy_ranks.nbytes)

        if _lehmer_rank_states_numba_simple is not None:
            started = time.perf_counter()
            numba_ranks = lehmer_rank_states(states, weights, "numba_simple")
            numba_runtime = time.perf_counter() - started
            if not bool(np.array_equal(numpy_ranks, numba_ranks)):
                raise RuntimeError(f"Benchmark rank mismatch for N={n}.")
            entry["numba_simple_runtime_seconds"] = float(numba_runtime)
            entry["numba_simple_rank_ram_bytes"] = int(numba_ranks.nbytes)
            entry["numba_simple_speedup"] = float(numpy_runtime / numba_runtime) if numba_runtime > 0 else None

            started = time.perf_counter()
            parallel_ranks = lehmer_rank_states(states, weights, "numba_parallel")
            parallel_runtime = time.perf_counter() - started
            if not bool(np.array_equal(numpy_ranks, parallel_ranks)):
                raise RuntimeError(f"Benchmark parallel rank mismatch for N={n}.")
            entry["numba_parallel_runtime_seconds"] = float(parallel_runtime)
            entry["numba_parallel_rank_ram_bytes"] = int(parallel_ranks.nbytes)
            entry["numba_parallel_speedup"] = float(numpy_runtime / parallel_runtime) if parallel_runtime > 0 else None
        else:
            entry["numba_simple_runtime_seconds"] = None
            entry["numba_simple_speedup"] = None
            entry["numba_parallel_runtime_seconds"] = None
            entry["numba_parallel_speedup"] = None
        results[int(n)] = entry
    return results


def run_measurement_for_n(
    n: int,
    graph_mode: str = GRAPH_MODE_REAL,
    use_unique_next_state_matrix: bool = False,
    validate_raw_vs_deduped: bool = VALIDATE_RAW_VS_DEDUPED,
    validate_raw_vs_deduped_exhaustive_up_to_n: int = VALIDATE_RAW_VS_DEDUPED_EXHAUSTIVE_UP_TO_N,
    validate_raw_vs_deduped_random_samples: int = VALIDATE_RAW_VS_DEDUPED_RANDOM_SAMPLES,
    progress_interval_seconds: float = PROGRESS_UPDATE_INTERVAL_SECONDS,
    run_set_bfs_enabled: bool = True,
    run_rank_bfs_enabled: bool = True,
    set_bfs_compare_max_n: int = 6,
    progress_queue: object = None,
    lehmer_backend: str = LEHMER_BACKEND,
    chunk_size: int = 1000,
    numba_num_threads: int | None = None,
    export_farthest_states_json: bool = EXPORT_FARTHEST_STATES_JSON,
    farthest_states_output_dir: str | Path = FARTHEST_STATES_OUTPUT_DIR,
) -> dict[str, object]:
    """Run one complete isolated graph measurement for exactly one N."""
    n = int(n)
    graph_mode = normalize_graph_mode(graph_mode)
    try:
        raw_rows, basis, metadata, matrix = validate_fastpath_rows(n)
        validate_fastpath_against_legacy_sample(n, basis, matrix)
        validation_raw_vs_deduped = None
        rows, unique_successor_row_count, matrix_used = choose_measurement_rows(
            raw_rows,
            metadata,
            matrix,
            bool(use_unique_next_state_matrix) and graph_mode == GRAPH_MODE_CANONICAL,
        )
        if graph_mode == GRAPH_MODE_CANONICAL:
            if bool(validate_raw_vs_deduped):
                validation_raw_vs_deduped = validate_raw_vs_deduped_successors(
                    n,
                    validate_raw_vs_deduped_exhaustive_up_to_n,
                    validate_raw_vs_deduped_random_samples,
                )
            if not bool(run_rank_bfs_enabled):
                raise RuntimeError("RUN_RANK_BFS=False leaves no default full BFS implementation active.")
            return run_canonical_lehmer_rank_bfs(
                n,
                raw_rows,
                rows,
                unique_successor_row_count,
                matrix_used,
                validation_raw_vs_deduped,
                progress_interval_seconds,
                chunk_size=chunk_size,
                progress_queue=progress_queue,
                lehmer_backend=lehmer_backend,
                numba_num_threads=numba_num_threads,
                export_farthest_states_json=export_farthest_states_json,
                farthest_states_output_dir=farthest_states_output_dir,
            )
        if not bool(run_rank_bfs_enabled):
            raise RuntimeError("RUN_RANK_BFS=False leaves no default full BFS implementation active.")
        rank_result = run_lehmer_rank_bfs(
            n,
            raw_rows,
            progress_interval_seconds,
            chunk_size=chunk_size,
            progress_queue=progress_queue,
            lehmer_backend=lehmer_backend,
            numba_num_threads=numba_num_threads,
            export_farthest_states_json=export_farthest_states_json,
            farthest_states_output_dir=farthest_states_output_dir,
        )
        result = dict(rank_result)
        result["rank_bfs"] = rank_result
        result["set_bfs"] = None
        result["comparison"] = None
        if bool(run_set_bfs_enabled) and n <= int(set_bfs_compare_max_n):
            set_result = run_set_bfs(
                n,
                raw_rows,
                progress_interval_seconds,
                progress_queue=progress_queue,
                export_farthest_states_json=False,
                farthest_states_output_dir=farthest_states_output_dir,
            )
            result["set_bfs"] = set_result
            result["comparison"] = compare_bfs_results(set_result, rank_result)
            result["set_runtime_seconds"] = set_result["runtime_seconds"]
            result["rank_runtime_seconds"] = rank_result["runtime_seconds"]
            result["speedup_set_over_rank"] = set_result["runtime_seconds"] / rank_result["runtime_seconds"]
        return result
    except Exception as exc:
        return {
            "N": n,
            "graph_mode": graph_mode,
            "completed": False,
            "error_message": repr(exc),
            "implementation_used": "measurement_failed",
            "progress_update_interval_seconds": float(progress_interval_seconds),
        }


def drain_progress_queue(progress_queue: object) -> list[dict[str, object]]:
    """Drain all currently available progress events from a multiprocessing queue."""
    events = []
    while True:
        try:
            events.append(progress_queue.get_nowait())
        except Empty:
            break
    return events


def run_measurements_by_n(
    n_values: list[int],
    graph_mode: str = GRAPH_MODE_REAL,
    use_unique_next_state_matrix: bool = False,
    validate_raw_vs_deduped: bool = VALIDATE_RAW_VS_DEDUPED,
    validate_raw_vs_deduped_exhaustive_up_to_n: int = VALIDATE_RAW_VS_DEDUPED_EXHAUSTIVE_UP_TO_N,
    validate_raw_vs_deduped_random_samples: int = VALIDATE_RAW_VS_DEDUPED_RANDOM_SAMPLES,
    run_multiprocessing: bool = RUN_MULTIPROCESSING,
    max_workers: int = MAX_WORKERS,
    progress_interval_seconds: float = PROGRESS_UPDATE_INTERVAL_SECONDS,
    run_set_bfs_enabled: bool = True,
    run_rank_bfs_enabled: bool = True,
    set_bfs_compare_max_n: int = 6,
    lehmer_backend: str = LEHMER_BACKEND,
    chunk_size: int = 1000,
    numba_num_threads: int | None = None,
    export_farthest_states_json: bool = EXPORT_FARTHEST_STATES_JSON,
    farthest_states_output_dir: str | Path = FARTHEST_STATES_OUTPUT_DIR,
) -> tuple[dict[int, dict[str, object]], dict[str, object], list[dict[str, object]]]:
    """Run complete N-level measurements sequentially or with process-level parallelism."""
    values = [int(value) for value in n_values]
    graph_mode = normalize_graph_mode(graph_mode)
    results: dict[int, dict[str, object]] = {}
    progress_events: list[dict[str, object]] = []
    meta = {
        "requested_multiprocessing": bool(run_multiprocessing),
        "multiprocessing_used": False,
        "fallback_reason": None,
        "max_workers": int(max_workers),
        "graph_mode": graph_mode,
        "use_unique_next_state_matrix": bool(use_unique_next_state_matrix),
        "validate_raw_vs_deduped": bool(validate_raw_vs_deduped),
        "validate_raw_vs_deduped_exhaustive_up_to_n": int(validate_raw_vs_deduped_exhaustive_up_to_n),
        "validate_raw_vs_deduped_random_samples": int(validate_raw_vs_deduped_random_samples),
        "lehmer_backend_requested": str(lehmer_backend),
        "numba_num_threads_requested": None if numba_num_threads is None else int(numba_num_threads),
        "export_farthest_states_json": bool(export_farthest_states_json),
        "farthest_states_output_dir": str(farthest_states_output_dir),
    }
    if bool(run_multiprocessing) and str(lehmer_backend) == "numba_parallel":
        meta["fallback_reason"] = "Multiprocessing disabled when LEHMER_BACKEND='numba_parallel' to avoid nested parallelism."
        print({"multiprocessing_fallback": meta}, flush=True)
        run_multiprocessing = False
    if bool(run_multiprocessing) and len(values) > 1:
        try:
            with Manager() as manager:
                progress_queue = manager.Queue()
                with ProcessPoolExecutor(max_workers=max(1, int(max_workers))) as executor:
                    futures = {
                        executor.submit(
                            run_measurement_for_n,
                            value,
                            graph_mode,
                            use_unique_next_state_matrix,
                            validate_raw_vs_deduped,
                            validate_raw_vs_deduped_exhaustive_up_to_n,
                            validate_raw_vs_deduped_random_samples,
                            progress_interval_seconds,
                            run_set_bfs_enabled,
                            run_rank_bfs_enabled,
                            set_bfs_compare_max_n,
                            progress_queue,
                            lehmer_backend,
                            chunk_size,
                            numba_num_threads,
                            export_farthest_states_json,
                            farthest_states_output_dir,
                        ): value
                        for value in values
                    }
                    pending = set(futures)
                    while pending:
                        done, pending = wait(pending, timeout=0.5, return_when=FIRST_COMPLETED)
                        for event in drain_progress_queue(progress_queue):
                            progress_events.append(event)
                            print(event, flush=True)
                        for future in done:
                            value = futures[future]
                            try:
                                results[value] = future.result()
                            except Exception as exc:
                                results[value] = {"N": value, "completed": False, "error_message": repr(exc)}
                    for event in drain_progress_queue(progress_queue):
                        progress_events.append(event)
                        print(event, flush=True)
            meta["multiprocessing_used"] = True
            return {value: results[value] for value in sorted(results)}, meta, progress_events
        except Exception as exc:
            meta["fallback_reason"] = repr(exc)
            print({"multiprocessing_fallback": meta}, flush=True)
    for value in values:
        results[value] = run_measurement_for_n(
            value,
            graph_mode,
            use_unique_next_state_matrix,
            validate_raw_vs_deduped,
            validate_raw_vs_deduped_exhaustive_up_to_n,
            validate_raw_vs_deduped_random_samples,
            progress_interval_seconds,
            run_set_bfs_enabled,
            run_rank_bfs_enabled,
            set_bfs_compare_max_n,
            None,
            lehmer_backend,
            chunk_size,
            numba_num_threads,
            export_farthest_states_json,
            farthest_states_output_dir,
        )
    return {value: results[value] for value in sorted(results)}, meta, progress_events
