"""Build and render direct RealState role graphs without materializing raw edges.

For the small portfolio example, call build_direct_role_graph(4, backend="numpy").
Optional overlays require separate data and Polars. Set MPLCONFIGDIR externally
if Matplotlib needs a dedicated writable cache.
"""

import hashlib
import json
import math
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.cm import ScalarMappable
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import FancyArrowPatch
from matplotlib.ticker import FuncFormatter
from matplotlib.tri import Triangulation

from analysis.move_graph_worker import (
    STATE_DTYPE,
    configure_numba_threads,
    expand_state_array,
    factorial_weights,
    lehmer_rank_state,
    lehmer_rank_states,
    lehmer_unrank,
    validate_fastpath_rows,
    warmup_lehmer_backend,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "analysis_exports"
DEFAULT_N_VALUES = (7, 8, 9)
LEHMER_BACKEND = "numba_parallel"
NUMBA_THREADS = 10
BFS_CHUNK_SIZE = 2000
AGGREGATION_CHUNK_SIZE = 2000
ROLE_COLORS = (
    "#2a9d8f",
    "#7aa6c2",
    "#8ab17d",
    "#d1495b",
    "#9b7ede",
    "#f4a261",
    "#e9c46a",
    "#76b7b2",
    "#edc948",
    "#af7aa1",
    "#59a14f",
    "#ff9da7",
)
COORDINATE_HEATMAP_EXPORT = (
    PROJECT_ROOT
    / "analysis"
    / "exports"
    / "derived"
    / "p_feature_coordinate_local_resolution_n7_8_9_10_11_12_real.parquet"
)
COORDINATE_HEATMAP_METRICS = {
    "state_weighted_mean_mccf_at_coordinate",
    "mean_signature_mccf_at_coordinate",
    "state_weighted_mean_entropy_at_coordinate",
    "mean_signature_entropy_at_coordinate",
    "mean_manhattan_error_to_signature_mode",
}
COORDINATE_QUOTIENT_DIVIDEND_COLUMNS = (
    "mean_mccf_at_coordinate",
    "mean_signature_mccf_at_coordinate",
    "state_weighted_mean_mccf_at_coordinate",
)


def role_json_path(n):
    """Return the direct role graph JSON path for one n."""
    return OUTPUT_DIR / f"realstate_role_graph_direct_n{int(n)}.json"


def role_png_path(n):
    """Return the direct role graph PNG path for one n."""
    return OUTPUT_DIR / f"realstate_role_graph_n{int(n)}_direct.png"


def notebook_role_png_path(n):
    """Return the notebook-rendered direct role graph PNG path for one n."""
    return OUTPUT_DIR / f"realstate_role_graph_n{int(n)}_direct_notebook.png"


def notebook_role_png_v3_path(n):
    """Return the coordinate-faithful notebook-rendered direct role graph PNG path for one n."""
    return OUTPUT_DIR / f"realstate_role_graph_n{int(n)}_direct_notebook_v3.png"


def normalize_n_values(n_value):
    """Normalize one notebook N value into a tuple of integer n values."""
    if isinstance(n_value, bool):
        raise TypeError("N must be an int or tuple[int, ...], not bool.")
    if isinstance(n_value, int):
        return (int(n_value),)
    if isinstance(n_value, tuple):
        if not n_value:
            raise ValueError("N tuple must contain at least one integer.")
        values = []
        for item in n_value:
            if isinstance(item, bool) or not isinstance(item, int):
                raise TypeError("N must be an int or tuple[int, ...].")
            values.append(int(item))
        return tuple(values)
    raise TypeError("N must be an int or tuple[int, ...].")


def distance_histogram(distances):
    """Return a sorted histogram for one distance array."""
    values, counts = np.unique(np.asarray(distances, dtype=np.int16), return_counts=True)
    return {int(value): int(count) for value, count in zip(values.tolist(), counts.tolist())}


def states_for_ranks(ranks, n):
    """Return RealState rows for a sequence of Lehmer ranks."""
    return np.asarray([lehmer_unrank(int(rank), int(n)) for rank in np.asarray(ranks).tolist()], dtype=STATE_DTYPE)


def all_states_by_rank(n):
    """Return all RealState permutations ordered by Lehmer rank."""
    return states_for_ranks(np.arange(math.factorial(int(n)), dtype=np.uint32), int(n))


def bfs_distance_array(n, rows, weights, start_state, backend, verbose=True):
    """Return BFS distances from one start state as a Lehmer-rank indexed array."""
    started = time.perf_counter()
    expected_count = math.factorial(int(n))
    distances = np.full(expected_count, -1, dtype=np.int16)
    frontier = np.asarray([tuple(start_state)], dtype=STATE_DTYPE)
    start_rank = lehmer_rank_state(tuple(start_state), weights, backend)
    distances[int(start_rank)] = 0
    depth = 0
    while int(frontier.shape[0]) > 0 and int(np.count_nonzero(distances >= 0)) < expected_count:
        layer_started = time.perf_counter()
        previous_frontier_size = int(frontier.shape[0])
        next_parts = []
        for candidates in expand_state_array(frontier, rows, chunk_size=BFS_CHUNK_SIZE):
            candidate_ranks = lehmer_rank_states(candidates, weights, backend)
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
        depth += 1
        frontier = np.vstack(next_parts).astype(STATE_DTYPE, copy=False)
        frontier_ranks = lehmer_rank_states(frontier, weights, backend)
        unique_frontier_ranks, unique_frontier_indices = np.unique(frontier_ranks, return_index=True)
        frontier = frontier[unique_frontier_indices]
        distances[unique_frontier_ranks] = depth
        reached = int(np.count_nonzero(distances >= 0))
        if verbose:
            layer_seconds = time.perf_counter() - layer_started
            estimated_next_layer_seconds = 0.0
            if reached < expected_count:
                estimated_next_layer_seconds = (
                    layer_seconds * int(frontier.shape[0]) / max(previous_frontier_size, 1)
                )
            print(
                json.dumps(
                    {
                        "event": "bfs_progress",
                        "N": int(n),
                        "depth": int(depth),
                        "estimated_seconds_to_next_layer": round(estimated_next_layer_seconds, 2),
                        "reached_states": reached,
                        "expected_states": int(expected_count),
                        "elapsed_seconds": round(time.perf_counter() - started, 2),
                        "layer_seconds": round(layer_seconds, 2),
                    },
                    sort_keys=True,
                ),
                flush=True,
            )
    if int(np.count_nonzero(distances >= 0)) != expected_count:
        raise RuntimeError(f"BFS reached {int(np.count_nonzero(distances >= 0))}, expected {expected_count}.")
    return distances


def reverse_rank_array(states, weights, backend):
    """Return the reverse-state Lehmer rank for each state row."""
    reverse_states = states[:, ::-1].copy()
    return lehmer_rank_states(reverse_states, weights, backend).astype(np.uint32, copy=False)


def compute_edge_flags(n, states, rows, weights, distances_perfect, distances_reverse, backend):
    """Return outgoing layer-transition flags for all states without storing edges."""
    state_count = int(states.shape[0])
    flags = {
        "prev": np.zeros(state_count, dtype=bool),
        "same": np.zeros(state_count, dtype=bool),
        "next": np.zeros(state_count, dtype=bool),
        "prev_reverse": np.zeros(state_count, dtype=bool),
        "same_reverse": np.zeros(state_count, dtype=bool),
        "next_reverse": np.zeros(state_count, dtype=bool),
    }
    for start in range(0, state_count, AGGREGATION_CHUNK_SIZE):
        stop = min(start + AGGREGATION_CHUNK_SIZE, state_count)
        chunk = states[start:stop]
        candidates = chunk[:, rows].reshape(-1, int(n))
        target_ranks = lehmer_rank_states(candidates, weights, backend).reshape(stop - start, int(rows.shape[0]))
        source_ranks = np.arange(start, stop, dtype=np.uint32)
        perfect_delta = distances_perfect[target_ranks] - distances_perfect[source_ranks][:, None]
        reverse_delta = distances_reverse[target_ranks] - distances_reverse[source_ranks][:, None]
        flags["prev"][start:stop] = np.any(perfect_delta == -1, axis=1)
        flags["same"][start:stop] = np.any(perfect_delta == 0, axis=1)
        flags["next"][start:stop] = np.any(perfect_delta == 1, axis=1)
        flags["prev_reverse"][start:stop] = np.any(reverse_delta == -1, axis=1)
        flags["same_reverse"][start:stop] = np.any(reverse_delta == 0, axis=1)
        flags["next_reverse"][start:stop] = np.any(reverse_delta == 1, axis=1)
    return flags


def build_role_signature(rank, distances_perfect, distances_reverse, reverse_ranks, flags):
    """Return the deterministic role signature for one state rank."""
    rank = int(rank)
    reverse_rank = int(reverse_ranks[rank])
    return (
        int(distances_perfect[rank]),
        int(distances_reverse[rank]),
        int(distances_perfect[reverse_rank]),
        int(distances_reverse[reverse_rank]),
        bool(flags["prev"][rank]),
        bool(flags["same"][rank]),
        bool(flags["next"][rank]),
        bool(flags["prev_reverse"][rank]),
        bool(flags["same_reverse"][rank]),
        bool(flags["next_reverse"][rank]),
    )


def group_roles(distances_perfect, distances_reverse, reverse_ranks, flags):
    """Group all state ranks into deterministic role ids."""
    grouped = defaultdict(list)
    for rank in range(int(distances_perfect.shape[0])):
        grouped[build_role_signature(rank, distances_perfect, distances_reverse, reverse_ranks, flags)].append(rank)
    signatures = sorted(grouped)
    role_index_by_signature = {signature: idx for idx, signature in enumerate(signatures)}
    role_by_rank = np.empty(int(distances_perfect.shape[0]), dtype=np.int16)
    role_nodes = []
    for signature in signatures:
        role_index = int(role_index_by_signature[signature])
        role_id = f"role_{role_index:04d}"
        ranks = grouped[signature]
        for rank in ranks:
            role_by_rank[int(rank)] = role_index
        distance_pairs = sorted(
            {
                (int(distances_perfect[int(rank)]), int(distances_reverse[int(rank)]))
                for rank in ranks
            }
        )
        role_nodes.append(
            {
                "role_id": role_id,
                "role_signature": list(signature),
                "count": int(len(ranks)),
                "distance_pairs_present": [list(pair) for pair in distance_pairs],
                "contains_perfect": 0 in ranks,
                "contains_reverse_perfect": int(reverse_ranks[0]) in ranks,
                "is_bidirectional_middle_role": all(
                    int(distances_perfect[int(rank)]) == int(distances_reverse[int(rank)]) for rank in ranks
                ),
                "example_state_ids": [int(rank) for rank in ranks[:3]],
            }
        )
    return role_nodes, role_by_rank


def aggregate_role_edges(n, states, rows, weights, role_by_rank, backend, verbose=True):
    """Aggregate raw move multiedges directly into role-edge counts."""
    role_count = int(role_by_rank.max()) + 1
    counts = np.zeros((role_count, role_count), dtype=np.int64)
    state_count = int(states.shape[0])
    started = time.perf_counter()
    for start in range(0, state_count, AGGREGATION_CHUNK_SIZE):
        stop = min(start + AGGREGATION_CHUNK_SIZE, state_count)
        chunk = states[start:stop]
        candidates = chunk[:, rows].reshape(-1, int(n))
        target_ranks = lehmer_rank_states(candidates, weights, backend)
        source_roles = np.repeat(role_by_rank[start:stop].astype(np.int64), int(rows.shape[0]))
        target_roles = role_by_rank[target_ranks].astype(np.int64, copy=False)
        pair_codes = source_roles * role_count + target_roles
        counts += np.bincount(pair_codes, minlength=role_count * role_count).reshape(role_count, role_count)
        if verbose and (start == 0 or stop == state_count or (stop // AGGREGATION_CHUNK_SIZE) % 20 == 0):
            print(
                json.dumps(
                    {
                        "event": "edge_aggregation_progress",
                        "N": int(n),
                        "processed_states": int(stop),
                        "state_count": int(state_count),
                        "elapsed_seconds": round(time.perf_counter() - started, 2),
                    },
                    sort_keys=True,
                ),
                flush=True,
            )
    role_edges = []
    for source_idx in range(role_count):
        for target_idx in range(role_count):
            count = int(counts[source_idx, target_idx])
            if count <= 0:
                continue
            role_edges.append(
                {
                    "source_role_id": f"role_{source_idx:04d}",
                    "target_role_id": f"role_{target_idx:04d}",
                    "raw_edge_count": count,
                }
            )
    return role_edges


def build_reverse_links(role_by_rank, reverse_ranks):
    """Aggregate external reverse links between role ids."""
    role_count = int(role_by_rank.max()) + 1
    counts = np.zeros((role_count, role_count), dtype=np.int64)
    source_roles = role_by_rank.astype(np.int64, copy=False)
    target_roles = role_by_rank[reverse_ranks].astype(np.int64, copy=False)
    pair_codes = source_roles * role_count + target_roles
    counts += np.bincount(pair_codes, minlength=role_count * role_count).reshape(role_count, role_count)
    reverse_links = []
    for source_idx in range(role_count):
        for target_idx in range(role_count):
            count = int(counts[source_idx, target_idx])
            if count <= 0:
                continue
            reverse_links.append(
                {
                    "source_role_id": f"role_{source_idx:04d}",
                    "target_role_id": f"role_{target_idx:04d}",
                    "reverse_pair_count": count,
                    "is_self_reverse_role": source_idx == target_idx,
                }
            )
    return reverse_links


def reverse_color_groups(role_nodes, reverse_links):
    """Return deterministic reverse-color groups keyed by role id."""
    parent = {node["role_id"]: node["role_id"] for node in role_nodes}

    def find(role_id):
        while parent[role_id] != role_id:
            parent[role_id] = parent[parent[role_id]]
            role_id = parent[role_id]
        return role_id

    def union(left, right):
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parent[max(left_root, right_root)] = min(left_root, right_root)

    for link in reverse_links:
        union(link["source_role_id"], link["target_role_id"])
    roots = sorted({find(role_id) for role_id in parent})
    return {role_id: find(role_id) for role_id in sorted(parent)}


def build_direct_role_graph(n, backend=LEHMER_BACKEND, verbose=True):
    """Build one direct role graph payload without raw edge materialization."""
    started = time.perf_counter()
    n = int(n)
    configure_numba_threads(NUMBA_THREADS)
    warmup_lehmer_backend(backend, min(max(n, 1), 4))
    rows, _basis, _metadata, _matrix = validate_fastpath_rows(n)
    weights = factorial_weights(n)
    perfect_state = tuple(range(n))
    reverse_perfect_state = tuple(reversed(perfect_state))
    distances_perfect = bfs_distance_array(n, rows, weights, perfect_state, backend, verbose=verbose)
    distances_reverse = bfs_distance_array(n, rows, weights, reverse_perfect_state, backend, verbose=verbose)
    states = all_states_by_rank(n)
    reverse_ranks = reverse_rank_array(states, weights, backend)
    flags = compute_edge_flags(n, states, rows, weights, distances_perfect, distances_reverse, backend)
    role_nodes, role_by_rank = group_roles(distances_perfect, distances_reverse, reverse_ranks, flags)
    role_edges = aggregate_role_edges(n, states, rows, weights, role_by_rank, backend, verbose=verbose)
    reverse_links = build_reverse_links(role_by_rank, reverse_ranks)
    color_groups = reverse_color_groups(role_nodes, reverse_links)
    largest_role = max(role_nodes, key=lambda item: (int(item["count"]), item["role_id"]))
    payload = {
        "metadata": {
            "N": n,
            "state_count": int(states.shape[0]),
            "raw_move_count": int(rows.shape[0]),
            "raw_edge_count_counted": int(states.shape[0]) * int(rows.shape[0]),
            "role_node_count": int(len(role_nodes)),
            "role_edge_count": int(len(role_edges)),
            "largest_role_id": largest_role["role_id"],
            "largest_role_count": int(largest_role["count"]),
            "distance_histogram_from_perfect": distance_histogram(distances_perfect),
            "distance_histogram_from_reverseperfect": distance_histogram(distances_reverse),
            "reverse_relation": "external_involution_not_move_edge",
            "edge_export": "role_aggregated_counts_only_no_raw_edges",
            "runtime_is_excluded_for_determinism": True,
        },
        "role_nodes": role_nodes,
        "role_edges": role_edges,
        "reverse_links": reverse_links,
        "reverse_color_groups": color_groups,
    }
    return payload


def write_json(payload, path):
    """Write a deterministic JSON payload and return the serialized text."""
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    return text


def read_json(path):
    """Read one deterministic JSON payload from disk."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def role_distance_pair(node):
    """Return the single role distance pair as an integer tuple."""
    pairs = node["distance_pairs_present"]
    if len(pairs) != 1:
        raise RuntimeError(f"Expected one distance pair for {node['role_id']}.")
    return int(pairs[0][0]), int(pairs[0][1])


def graph_diameter(payload):
    """Return the pole-to-pole distance sum for the graph."""
    perfect = next(node for node in payload["role_nodes"] if node["contains_perfect"])
    return sum(role_distance_pair(perfect))


def base_position(pair, diameter):
    """Return the symmetric distance-line coordinate for one pair."""
    d_perfect, d_reverse = pair
    return float(d_perfect - d_reverse), float(d_perfect + d_reverse - diameter)


def scaled_base_position(pair, diameter, spacing):
    """Return the scaled symmetric distance-line coordinate for one pair."""
    x_value, y_value = base_position(pair, diameter)
    return x_value * spacing, y_value * spacing


def node_radius(count):
    """Return the count-scaled node radius used for layout and rendering."""
    return math.sqrt(math.log(int(count) + 1))


def max_node_radius(payload):
    """Return the largest node radius in one role graph payload."""
    return max(node_radius(node["count"]) for node in payload["role_nodes"])


def roles_by_distance_pair(payload):
    """Return role nodes grouped by their single distance pair."""
    grouped = defaultdict(list)
    for node in payload["role_nodes"]:
        grouped[role_distance_pair(node)].append(node)
    return {pair: sorted(nodes, key=lambda item: item["role_id"]) for pair, nodes in sorted(grouped.items())}


def max_roles_per_coordinate(payload):
    """Return the largest number of roles sharing one distance coordinate."""
    return max(len(nodes) for nodes in roles_by_distance_pair(payload).values())


def coordinate_spacing(payload):
    """Return the deterministic spacing between neighboring distance coordinates."""
    return 3.2 + (0.4 * max_node_radius(payload)) + (0.85 * max(0, max_roles_per_coordinate(payload) - 1))


def local_cluster_step(payload):
    """Return the deterministic local offset step within one distance coordinate."""
    spacing = coordinate_spacing(payload)
    return min(0.2 * spacing, 1.25)


def normalize_cluster_offset(cluster_offset, payload):
    """Return the local cluster offset vector as a float tuple."""
    if cluster_offset is None:
        return 0.0, local_cluster_step(payload)
    if not isinstance(cluster_offset, tuple) or len(cluster_offset) != 2:
        raise TypeError("cluster_offset must be None or a tuple[float, float].")
    return float(cluster_offset[0]), float(cluster_offset[1])


def is_offset_tuple(value):
    """Return whether a value is a two-number offset tuple."""
    return isinstance(value, tuple) and len(value) == 2


def config_lookup(config, key):
    """Return a config value using string and native key variants."""
    if not isinstance(config, dict):
        return None
    if key in config:
        return config[key]
    text_key = str(key)
    if text_key in config:
        return config[text_key]
    return None


def resolve_cluster_offset(render_config, payload, pair, node_count):
    """Resolve the local cluster offset for one n, coordinate, and node count."""
    if render_config is None or is_offset_tuple(render_config):
        return normalize_cluster_offset(render_config, payload)
    if not isinstance(render_config, dict):
        raise TypeError("render_config must be None, tuple[float, float], or dict.")
    n = int(payload["metadata"]["N"])
    offset = config_lookup(render_config, "default")
    n_value = config_lookup(render_config, n)
    if is_offset_tuple(n_value):
        offset = n_value
    elif isinstance(n_value, dict):
        if config_lookup(n_value, "default") is not None:
            offset = config_lookup(n_value, "default")
        coordinate_value = config_lookup(n_value, str(pair))
        if is_offset_tuple(coordinate_value):
            offset = coordinate_value
        elif isinstance(coordinate_value, dict):
            if config_lookup(coordinate_value, "default") is not None:
                offset = config_lookup(coordinate_value, "default")
            node_value = config_lookup(coordinate_value, int(node_count))
            if is_offset_tuple(node_value):
                offset = node_value
    return normalize_cluster_offset(offset, payload)


def normalize_canvas_size(canvas_size):
    """Return a canvas size tuple or None."""
    if canvas_size is None:
        return None
    if not is_offset_tuple(canvas_size):
        raise TypeError("canvas size must be None or tuple[float, float].")
    return float(canvas_size[0]), float(canvas_size[1])


def resolve_canvas_size(render_config, payload, canvas_size=None):
    """Resolve the canvas size for one n from explicit and per-n config."""
    resolved = canvas_size
    if isinstance(render_config, dict):
        if config_lookup(render_config, "canvas") is not None:
            resolved = config_lookup(render_config, "canvas")
        n_value = config_lookup(render_config, int(payload["metadata"]["N"]))
        if isinstance(n_value, dict) and config_lookup(n_value, "canvas") is not None:
            resolved = config_lookup(n_value, "canvas")
    return normalize_canvas_size(resolved)


def cluster_multiplier(index, count, role_item, ordered):
    """Return the local offset multiplier for one role in a coordinate cluster."""
    if count == 1:
        return 0.0
    if count == 2:
        largest = max(ordered, key=lambda item: (int(item[1]), item[0]))
        return 0.0 if role_item == largest else 1.0
    return index - ((count - 1) / 2.0)


def cluster_y_multiplier(multiplier):
    """Return a same-sign y-offset multiplier for one local cluster multiplier."""
    return abs(float(multiplier))


def deterministic_positions(payload, cluster_offset=None, render_config=None):
    """Return deterministic symmetric coordinates for the role graph."""
    diameter = graph_diameter(payload)
    spacing = coordinate_spacing(payload)
    active_config = render_config if render_config is not None else cluster_offset
    reverse_partner = {link["source_role_id"]: link["target_role_id"] for link in payload["reverse_links"]}
    self_reverse_roles = {
        link["source_role_id"] for link in payload["reverse_links"] if bool(link["is_self_reverse_role"])
    }
    grouped = defaultdict(list)
    for node in payload["role_nodes"]:
        grouped[role_distance_pair(node)].append((node["role_id"], int(node["count"])))
    positions = {}
    for pair, role_items in sorted(grouped.items()):
        base_x, base_y = scaled_base_position(pair, diameter, spacing)
        centered = sorted(
            [item for item in role_items if item[0] in self_reverse_roles],
            key=lambda item: (-item[1], item[0]),
        )
        side_roles = sorted(
            [item for item in role_items if item[0] not in self_reverse_roles],
            key=lambda item: (reverse_partner.get(item[0], item[0]), item[0]),
        )
        ordered = []
        if centered:
            ordered.extend(centered[:1])
            side_roles.extend(centered[1:])
        else:
            side_roles.sort(key=lambda item: (-item[1], item[0]))
            if side_roles:
                ordered.append(side_roles.pop(0))
        left = []
        right = []
        used = {role_id for role_id, _count in ordered}
        for role_id, count_value in side_roles:
            if role_id in used:
                continue
            partner = reverse_partner.get(role_id)
            if partner in used:
                continue
            partner_item = next((item for item in side_roles if item[0] == partner), None)
            if partner_item is not None:
                left.append((role_id, count_value))
                right.append(partner_item)
                used.add(role_id)
                used.add(partner)
            else:
                left.append((role_id, count_value))
                used.add(role_id)
        ordered = list(reversed(left)) + ordered + right
        count = len(ordered)
        for idx, role_item in enumerate(ordered):
            role_id, count_value = role_item
            offset_x, offset_y = resolve_cluster_offset(active_config, payload, pair, count_value)
            mirrored_offset_x = -offset_x if base_x > 0 else offset_x
            multiplier = cluster_multiplier(idx, count, role_item, ordered)
            y_multiplier = cluster_y_multiplier(multiplier)
            positions[role_id] = (base_x + (multiplier * mirrored_offset_x), base_y + (y_multiplier * offset_y))
    return positions


def color_by_role(payload):
    """Return render colors keyed by role id from reverse color groups."""
    roots = sorted(set(payload["reverse_color_groups"].values()))
    color_by_root = {root: ROLE_COLORS[idx % len(ROLE_COLORS)] for idx, root in enumerate(roots)}
    return {role_id: color_by_root[root] for role_id, root in sorted(payload["reverse_color_groups"].items())}


def collect_undirected_edges(payload):
    """Return one visible aggregate connection per unordered role pair."""
    grouped = defaultdict(int)
    for edge in payload["role_edges"]:
        source = edge["source_role_id"]
        target = edge["target_role_id"]
        key = tuple(sorted((source, target)))
        if source == target:
            key = (source, target)
        grouped[key] += int(edge["raw_edge_count"])
    return [
        {"source_role_id": key[0], "target_role_id": key[1], "raw_edge_count": int(count)}
        for key, count in sorted(grouped.items())
    ]


def draw_distance_lines(ax, payload, positions):
    """Draw dP and dR distance line systems."""
    diameter = graph_diameter(payload)
    spacing = coordinate_spacing(payload)
    max_distance = max(max(role_distance_pair(node)) for node in payload["role_nodes"])
    x_values = [pos[0] for pos in positions.values()]
    y_values = [pos[1] for pos in positions.values()]
    margin = 0.75 + (0.12 * max_node_radius(payload))
    min_x = min(x_values) - margin
    max_x = max(x_values) + margin
    min_y = min(y_values) - margin
    max_y = max(y_values) + margin
    for fixed_idx in (0, 1):
        color = "#cdd9e1" if fixed_idx == 0 else "#dce1c8"
        for fixed_value in range(max_distance + 1):
            points = []
            for free_value in range(max_distance + 1):
                pair = (fixed_value, free_value) if fixed_idx == 0 else (free_value, fixed_value)
                x_value, y_value = scaled_base_position(pair, diameter, spacing)
                if min_x <= x_value <= max_x and min_y <= y_value <= max_y:
                    points.append((x_value, y_value))
            if len(points) >= 2:
                points.sort(key=lambda item: item[0])
                ax.plot(
                    [point[0] for point in points],
                    [point[1] for point in points],
                    color=color,
                    linewidth=0.8,
                    alpha=0.58,
                    zorder=-2,
                )


def node_size(count):
    """Return a radius-derived marker area from a role count."""
    return (node_radius(count) * 17.5) ** 2


def label_font_size(count):
    """Return a dynamic label font size from a role count."""
    return 6.8 + (1.45 * node_radius(count))


def edge_width(count):
    """Return a logarithmic edge width from an aggregate raw edge count."""
    return 0.28 + (math.log10(max(1, int(count))) ** 0.86)


def edge_curve_radius(source_pos, target_pos):
    """Return a deterministic curve radius for one aggregate edge."""
    dx = round(float(target_pos[0] - source_pos[0]), 6)
    dy = round(float(target_pos[1] - source_pos[1]), 6)
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return 0.22
    if abs(dx) < 1e-9 or abs(dy) < 1e-9:
        return 0.08
    sign = 1 if (dx > 0) == (dy > 0) else -1
    return 0.055 * sign


def normalize_rgb_color(value, default="#667987"):
    """Return a matplotlib-compatible RGB color from config."""
    if value is None:
        return default
    if isinstance(value, str):
        return value
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError("edge_color_rgb must be a string or a 3-item RGB tuple/list.")
    components = [float(component) for component in value]
    if any(component < 0.0 for component in components):
        raise ValueError("edge_color_rgb components must be non-negative.")
    if any(component > 1.0 for component in components):
        if any(component > 255.0 for component in components):
            raise ValueError("edge_color_rgb components must be in 0..1 or 0..255.")
        components = [component / 255.0 for component in components]
    return tuple(components)


def resolve_edge_color(render_config):
    """Return the configured edge color or the renderer default."""
    if not isinstance(render_config, dict):
        return "#667987"
    return normalize_rgb_color(config_lookup(render_config, "edge_color_rgb"), default="#667987")


def draw_edges(ax, payload, positions, render_config=None):
    """Draw all aggregate connections without arrowheads or direction markers."""
    edge_color = resolve_edge_color(render_config)
    for edge in collect_undirected_edges(payload):
        source = edge["source_role_id"]
        target = edge["target_role_id"]
        source_pos = positions[source]
        target_pos = positions[target]
        arrow = FancyArrowPatch(
            source_pos,
            target_pos,
            arrowstyle="-",
            linewidth=edge_width(edge["raw_edge_count"]),
            color=edge_color,
            alpha=0.26,
            connectionstyle=f"arc3,rad={edge_curve_radius(source_pos, target_pos)}",
            shrinkA=22,
            shrinkB=22,
            zorder=0,
        )
        ax.add_patch(arrow)


def draw_nodes(ax, payload, positions):
    """Draw nodes with count-only labels and P/R pole markers."""
    colors = color_by_role(payload)
    for node in sorted(payload["role_nodes"], key=lambda item: item["role_id"]):
        role_id = node["role_id"]
        x_value, y_value = positions[role_id]
        ax.scatter(
            [x_value],
            [y_value],
            s=node_size(node["count"]),
            c=[colors[role_id]],
            edgecolors="#18212a",
            linewidths=1.15,
            zorder=5,
        )
        ax.text(
            x_value,
            y_value,
            str(int(node["count"])),
            ha="center",
            va="center",
            fontsize=label_font_size(node["count"]),
            weight="bold",
            color="#111820",
            zorder=6,
        )
        if node["contains_perfect"] or node["contains_reverse_perfect"]:
            marker = "P" if node["contains_perfect"] else "R"
            ax.text(
                x_value,
                y_value - 0.42,
                marker,
                ha="center",
                va="center",
                fontsize=10,
                weight="bold",
                color="#111820",
                zorder=7,
            )


def resolve_coordinate_heatmap_config(render_config):
    """Return normalized coordinate heatmap config or a disabled marker."""
    if not isinstance(render_config, dict):
        return {"enabled": False}
    config = config_lookup(render_config, "coordinate_heatmap")
    if not isinstance(config, dict) or not bool(config.get("enabled", False)):
        return {"enabled": False}
    metric = str(config.get("metric", "state_weighted_mean_mccf_at_coordinate"))
    if metric not in COORDINATE_HEATMAP_METRICS:
        raise ValueError(f"Unsupported coordinate heatmap metric: {metric}")
    return {
        "enabled": True,
        "metric": metric,
        "alpha": float(config.get("alpha", 0.35)),
        "size_factor": float(config.get("size_factor", 1.8)),
        "cmap": str(config.get("cmap", "viridis")),
        "draw_behind_nodes": bool(config.get("draw_behind_nodes", True)),
        "path": Path(config.get("path", COORDINATE_HEATMAP_EXPORT)),
        "transform": config.get("transform", lambda value: value),
    }


def resolve_coordinate_quotient_inset_config(render_config):
    """Return normalized config for the coordinate quotient inset."""
    if not isinstance(render_config, dict):
        return {"enabled": False}
    heatmap_config = resolve_coordinate_heatmap_config(render_config)
    config = config_lookup(render_config, "coordinate_quotient_inset")
    if config is None:
        config = {}
    if not isinstance(config, dict):
        raise TypeError("coordinate_quotient_inset must be a dict when provided.")
    enabled = bool(config.get("enabled", bool(heatmap_config.get("enabled", False))))
    if not enabled:
        return {"enabled": False}
    return {
        "enabled": True,
        "path": Path(config.get("path", heatmap_config.get("path", COORDINATE_HEATMAP_EXPORT))),
        "cmap": str(config.get("cmap", heatmap_config.get("cmap", "magma"))),
        "alpha": float(config.get("alpha", 0.92)),
        "position": tuple(config.get("position", (0.055, 0.68, 0.22, 0.25))),
        "point_size": float(config.get("point_size", 10.0)),
        "dividend": config.get("dividend", None),
        "divisor": str(config.get("divisor", "num_states_at_coordinate")),
        "transform": config.get("transform", heatmap_config.get("transform", lambda value: value)),
    }


def load_coordinate_heatmap_values(n, metric, path):
    """Load coordinate heatmap values for one n from the derived export."""
    import polars as pl

    export_path = Path(path)
    if not export_path.is_absolute():
        export_path = PROJECT_ROOT / export_path
    if not export_path.exists():
        raise FileNotFoundError(f"Coordinate heatmap export not found: {export_path}")
    frame = pl.read_parquet(export_path)
    required = {"n", "dP", "dR", str(metric)}
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"Coordinate heatmap export missing columns: {missing}")
    metric_name = str(metric)
    selected = frame.filter(pl.col("n") == int(n)).select(["dP", "dR", metric_name]).drop_nulls(metric_name)
    return {
        (int(row["dP"]), int(row["dR"])): float(row[str(metric)])
        for row in selected.iter_rows(named=True)
    }


def load_coordinate_quotient_values(n, config):
    """Load quotient values for the schematic coordinate inset."""
    import polars as pl

    export_path = Path(config["path"])
    if not export_path.is_absolute():
        export_path = PROJECT_ROOT / export_path
    if not export_path.exists():
        raise FileNotFoundError(f"Coordinate quotient inset export not found: {export_path}")
    frame = pl.read_parquet(export_path)
    dividend = config["dividend"]
    if dividend is None:
        dividend = next((column for column in COORDINATE_QUOTIENT_DIVIDEND_COLUMNS if column in frame.columns), None)
    if dividend is None:
        raise ValueError("Coordinate quotient inset needs a mean MCCF column.")
    required = {"n", "dP", "dR", str(dividend), config["divisor"]}
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"Coordinate quotient inset export missing columns: {missing}")
    selected = frame.filter(pl.col("n") == int(n)).select(["dP", "dR", str(dividend), config["divisor"]])
    values = {}
    for row in selected.iter_rows(named=True):
        divisor = float(row[config["divisor"]])
        dividend_value = float(row[str(dividend)])
        quotient = 0.0 if divisor <= 0.0 else dividend_value / divisor
        if math.isfinite(quotient):
            values[(int(row["dP"]), int(row["dR"]))] = quotient
    return values


def coordinate_heatmap_norm(metric, values):
    """Return a matplotlib normalization over observed metric values."""
    if not values:
        return Normalize(vmin=0.0, vmax=1.0)
    min_value = min(values)
    max_value = max(values)
    if math.isclose(min_value, max_value):
        max_value = min_value + 1.0
    return Normalize(vmin=min_value, vmax=max_value)


def bounded_transform_value(transform, value, fallback=0.0):
    """Return a finite transformed value clipped to 0..1."""
    bounded_value = min(1.0, max(0.0, float(value)))
    bounded_fallback = min(1.0, max(0.0, float(fallback)))
    try:
        transformed = float(transform(bounded_value))
    except (ArithmeticError, ValueError, OverflowError, FloatingPointError):
        transformed = bounded_fallback
    if not math.isfinite(transformed):
        transformed = bounded_fallback
    return min(1.0, max(0.0, transformed))


def transform_coordinate_heatmap_cmap(base_cmap, transform):
    """Return a colormap whose 0..1 domain is remapped by the transform."""
    samples = np.linspace(0.0, 1.0, 256)
    transformed = []
    for sample in samples:
        transformed.append(bounded_transform_value(transform, sample, fallback=sample))
    colors = [base_cmap(value) for value in transformed]
    return LinearSegmentedColormap.from_list(f"{base_cmap.name}_transformed", colors)


def coordinate_heatmap_triangulation(x_values, y_values, spacing):
    """Return a masked triangulation over neighboring coordinate points."""
    if len(x_values) < 3:
        return None
    triangulation = Triangulation(x_values, y_values)
    masks = []
    max_allowed_edge = float(spacing) * 2.05
    for triangle in triangulation.triangles:
        points = [(x_values[idx], y_values[idx]) for idx in triangle]
        edge_lengths = []
        for left, right in ((0, 1), (1, 2), (2, 0)):
            dx = points[left][0] - points[right][0]
            dy = points[left][1] - points[right][1]
            edge_lengths.append(math.hypot(dx, dy))
        masks.append(max(edge_lengths) > max_allowed_edge)
    if masks and all(masks):
        return None
    triangulation.set_mask(masks)
    return triangulation


def draw_coordinate_heatmap_tile_centers(drawable_pairs, diameter, spacing):
    """Return heatmap coordinate centers in render-space order."""
    x_values = []
    y_values = []
    for pair in drawable_pairs:
        x_value, y_value = scaled_base_position(pair, diameter, spacing)
        x_values.append(x_value)
        y_values.append(y_value)
    return x_values, y_values


def draw_coordinate_heatmap(ax, payload, render_config):
    """Draw optional coordinate heatmap markers behind existing graph layers."""
    config = resolve_coordinate_heatmap_config(render_config)
    if not bool(config["enabled"]):
        return None, []
    n = int(payload["metadata"]["N"])
    metric = config["metric"]
    values_by_pair = load_coordinate_heatmap_values(n, metric, config["path"])
    grouped = roles_by_distance_pair(payload)
    missing_pairs = sorted(pair for pair in grouped if pair not in values_by_pair)
    if missing_pairs:
        print(f"Coordinate heatmap missing values for n={n}: {missing_pairs}")
    drawable_pairs = [pair for pair in sorted(grouped) if pair in values_by_pair]
    if not drawable_pairs:
        return None, missing_pairs
    diameter = graph_diameter(payload)
    spacing = coordinate_spacing(payload)
    values = []
    for pair in drawable_pairs:
        values.append(values_by_pair[pair])
    transform = config["transform"]
    norm = coordinate_heatmap_norm(metric, values)
    cmap = transform_coordinate_heatmap_cmap(plt.get_cmap(config["cmap"]), transform)
    zorder = -1 if bool(config["draw_behind_nodes"]) else 1
    x_values, y_values = draw_coordinate_heatmap_tile_centers(drawable_pairs, diameter, spacing)
    triangulation = coordinate_heatmap_triangulation(x_values, y_values, spacing)
    if triangulation is not None:
        ax.tripcolor(
            triangulation,
            values,
            shading="gouraud",
            cmap=cmap,
            norm=norm,
            alpha=float(config["alpha"]),
            zorder=zorder,
        )
    mappable = ScalarMappable(norm=norm, cmap=cmap)
    mappable.set_array(values)
    return mappable, missing_pairs


def draw_coordinate_quotient_inset(fig, payload, render_config):
    """Draw a small schematic coordinate quotient heatmap inset."""
    config = resolve_coordinate_quotient_inset_config(render_config)
    if not bool(config["enabled"]):
        return
    n = int(payload["metadata"]["N"])
    values_by_pair = load_coordinate_quotient_values(n, config)
    if not values_by_pair:
        return
    pairs = sorted(values_by_pair)
    diameter = graph_diameter(payload)
    x_values, y_values = draw_coordinate_heatmap_tile_centers(pairs, diameter, 1.0)
    values = [values_by_pair[pair] for pair in pairs]
    norm = coordinate_heatmap_norm("coordinate_quotient_inset", values)
    cmap = transform_coordinate_heatmap_cmap(plt.get_cmap(config["cmap"]), config["transform"])
    inset_ax = fig.add_axes(config["position"])
    triangulation = coordinate_heatmap_triangulation(x_values, y_values, 1.0)
    if triangulation is not None:
        inset_ax.tripcolor(
            triangulation,
            values,
            shading="gouraud",
            cmap=cmap,
            norm=norm,
            alpha=float(config["alpha"]),
            zorder=1,
        )
    inset_ax.scatter(
        x_values,
        y_values,
        s=float(config["point_size"]),
        c="#111820",
        alpha=0.72,
        linewidths=0,
        zorder=2,
    )
    inset_ax.set_aspect("equal", adjustable="box")
    inset_ax.set_xlim(min(x_values) - 0.45, max(x_values) + 0.45)
    inset_ax.set_ylim(min(y_values) - 0.45, max(y_values) + 0.45)
    inset_ax.set_xticks([])
    inset_ax.set_yticks([])
    inset_ax.set_facecolor((1.0, 1.0, 1.0, 0.0))
    for spine in inset_ax.spines.values():
        spine.set_visible(False)


def colorbar_font_sizes(fig):
    """Return canvas-scaled colorbar label and tick font sizes."""
    width, _height = fig.get_size_inches()
    scale = max(0.75, min(3.0, float(width) / 19.0))
    return 8.0 * scale, 7.0 * scale


def format_colorbar_value(value):
    """Return a compact colorbar value label."""
    return f"{float(value):.6g}"


def transformed_colorbar_value(value, norm, transform):
    """Return the transformed display value for one colorbar tick."""
    min_value = float(norm.vmin)
    max_value = float(norm.vmax)
    value_range = max_value - min_value
    normalized = 0.0 if math.isclose(value_range, 0.0) else (float(value) - min_value) / value_range
    transformed_normalized = bounded_transform_value(transform, normalized, fallback=normalized)
    return min_value + (transformed_normalized * value_range)


def render_direct_graph(payload, output_path, cluster_offset=None, render_config=None, canvas_size=None):
    """Render one direct role graph with symmetric distance lines."""
    positions = deterministic_positions(payload, cluster_offset=cluster_offset, render_config=render_config)
    coordinate_warnings = validate_coordinate_positions(payload, positions)
    n = int(payload["metadata"]["N"])
    resolved_canvas_size = resolve_canvas_size(render_config, payload, canvas_size=canvas_size)
    fig, ax = plt.subplots(figsize=resolved_canvas_size or figure_size(payload, positions), dpi=160)
    fig.patch.set_facecolor("#f8fafb")
    ax.set_facecolor("#f8fafb")
    draw_distance_lines(ax, payload, positions)
    heatmap_mappable, _heatmap_missing_pairs = draw_coordinate_heatmap(ax, payload, render_config)
    draw_edges(ax, payload, positions, render_config=render_config)
    draw_nodes(ax, payload, positions)
    if heatmap_mappable is not None:
        heatmap_config = resolve_coordinate_heatmap_config(render_config)
        colorbar_label_size, colorbar_tick_size = colorbar_font_sizes(fig)
        cbar = fig.colorbar(heatmap_mappable, ax=ax, fraction=0.032, pad=0.018)
        cbar.set_alpha(float(heatmap_config["alpha"]))
        if cbar.solids is not None:
            cbar.solids.set_alpha(float(heatmap_config["alpha"]))
        cbar.set_label(heatmap_config["metric"], fontsize=colorbar_label_size)
        cbar.ax.tick_params(labelsize=colorbar_tick_size)
        cbar.ax.yaxis.set_major_formatter(
            FuncFormatter(
                lambda value, _pos: format_colorbar_value(
                    transformed_colorbar_value(value, heatmap_mappable.norm, heatmap_config["transform"])
                )
            )
        )
        cbar.ax.text(
            0.5,
            -0.035,
            format_colorbar_value(
                transformed_colorbar_value(
                    heatmap_mappable.norm.vmin,
                    heatmap_mappable.norm,
                    heatmap_config["transform"],
                )
            ),
            transform=cbar.ax.transAxes,
            ha="center",
            va="top",
            fontsize=colorbar_tick_size,
        )
    xs = [pos[0] for pos in positions.values()]
    ys = [pos[1] for pos in positions.values()]
    ax.text(0.0, max(ys) + 0.85, f"RealState direct role graph n={n}", ha="center", va="center", fontsize=13, weight="bold")
    ax.set_xlim(min(xs) - 0.85, max(xs) + 0.85)
    ax.set_ylim(min(ys) - 0.85, max(ys) + 1.05)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.tight_layout(pad=0.55)
    draw_coordinate_quotient_inset(fig, payload, render_config)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, format="png", metadata={"Software": "SYNTROPY deterministic matplotlib export"})
    plt.close(fig)
    return str(output), coordinate_warnings


def coordinate_summary(payload):
    """Return sorted coordinate summaries for all role-node distance pairs."""
    summaries = []
    for pair, nodes in roles_by_distance_pair(payload).items():
        summaries.append(
            {
                "distance_pair": [int(pair[0]), int(pair[1])],
                "role_count": int(len(nodes)),
                "count_sum": int(sum(int(node["count"]) for node in nodes)),
                "roles": [
                    {"role_id": node["role_id"], "count": int(node["count"])}
                    for node in nodes
                ],
            }
        )
    return summaries


def inspect_distance_coordinates(payload, pairs):
    """Return existence details for selected distance coordinates and their roles."""
    grouped = roles_by_distance_pair(payload)
    inspections = []
    for pair in sorted({(int(left), int(right)) for left, right in pairs}):
        nodes = grouped.get(pair, [])
        inspections.append(
            {
                "distance_pair": [int(pair[0]), int(pair[1])],
                "exists": bool(nodes),
                "role_count": int(len(nodes)),
                "count_sum": int(sum(int(node["count"]) for node in nodes)),
                "roles": [
                    {"role_id": node["role_id"], "count": int(node["count"])}
                    for node in nodes
                ],
            }
        )
    return inspections


def n10_probe_coordinate_pairs():
    """Return the explicitly requested n=10 probe coordinates and their mirrors."""
    base_pairs = ((2, 5), (3, 5), (4, 5), (6, 5))
    return tuple(sorted(set(base_pairs + tuple((right, left) for left, right in base_pairs))))


def validate_coordinate_positions(payload, positions):
    """Validate required render positions and return non-blocking coordinate warnings."""
    role_ids = {node["role_id"] for node in payload["role_nodes"]}
    if set(positions) != role_ids:
        raise RuntimeError("Rendered positions do not cover exactly all role nodes.")
    diameter = graph_diameter(payload)
    spacing = coordinate_spacing(payload)
    grouped = roles_by_distance_pair(payload)
    coordinate_points = {
        pair: scaled_base_position(pair, diameter, spacing)
        for pair in grouped
    }
    warnings = []
    for pair, nodes in grouped.items():
        base_x, base_y = coordinate_points[pair]
        if len(nodes) == 2:
            largest = max(nodes, key=lambda item: (int(item["count"]), item["role_id"]))
            if math.dist(positions[largest["role_id"]], (base_x, base_y)) > 1e-9:
                raise RuntimeError(f"Largest role in two-node cluster is not centered on coordinate {pair}.")
        for node in nodes:
            role_id = node["role_id"]
            own_distance = math.dist(positions[role_id], (base_x, base_y))
            for other_pair, other_point in coordinate_points.items():
                if other_pair == pair:
                    continue
                if own_distance >= math.dist(positions[role_id], other_point):
                    warnings.append(
                        {
                            "role_id": role_id,
                            "own_distance_pair": [int(pair[0]), int(pair[1])],
                            "closer_distance_pair": [int(other_pair[0]), int(other_pair[1])],
                        }
                    )
                    break
    return warnings


def figure_size(payload, positions):
    """Return an automatically scaled figure size for one role graph."""
    max_distance = max(max(role_distance_pair(node)) for node in payload["role_nodes"])
    role_count = len(payload["role_nodes"])
    radius = max_node_radius(payload)
    roles_per_coordinate = max_roles_per_coordinate(payload)
    xs = [pos[0] for pos in positions.values()]
    ys = [pos[1] for pos in positions.values()]
    x_span = max(xs) - min(xs)
    y_span = max(ys) - min(ys)
    width = 8.5 + (0.7 * max_distance) + (0.05 * role_count) + (0.28 * radius) + (0.19 * x_span)
    height = 6.5 + (0.4 * max_distance) + (0.07 * role_count) + (0.36 * radius) + (0.22 * y_span) + (0.18 * roles_per_coordinate)
    return width, height


def file_sha256(path):
    """Return SHA-256 for one file path."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_payload(payload):
    """Validate direct role graph invariants."""
    role_ids = {node["role_id"] for node in payload["role_nodes"]}
    if sum(int(node["count"]) for node in payload["role_nodes"]) != int(payload["metadata"]["state_count"]):
        raise RuntimeError("Role node counts do not cover all states.")
    for edge in payload["role_edges"]:
        if edge["source_role_id"] not in role_ids or edge["target_role_id"] not in role_ids:
            raise RuntimeError("Role edge references an unknown role.")
    for link in payload["reverse_links"]:
        if payload["reverse_color_groups"][link["source_role_id"]] != payload["reverse_color_groups"][link["target_role_id"]]:
            raise RuntimeError("Reverse partner roles do not share a color group.")


def load_or_build_direct_role_graph(n, reuse_existing_exports=True):
    """Load an existing direct role graph payload or build and persist a new one."""
    json_path = role_json_path(n)
    if bool(reuse_existing_exports) and json_path.exists():
        payload = read_json(json_path)
        validate_payload(payload)
        if int(payload["metadata"]["N"]) != int(n):
            raise RuntimeError(f"Direct JSON {json_path} has N={payload['metadata']['N']}, expected {int(n)}.")
        return payload, True, str(json_path)
    payload = build_direct_role_graph(int(n), verbose=False)
    validate_payload(payload)
    write_json(payload, json_path)
    return payload, False, str(json_path)


def build_render_direct_graph_n(n, output_path=None, cluster_offset=None, render_config=None, canvas_size=None):
    """Build, validate, and render one direct role graph without writing JSON."""
    payload = build_direct_role_graph(int(n), verbose=False)
    validate_payload(payload)
    output = Path(output_path) if output_path is not None else notebook_role_png_path(n)
    _path, coordinate_warnings = render_direct_graph(
        payload,
        output,
        cluster_offset=cluster_offset,
        render_config=render_config,
        canvas_size=canvas_size,
    )
    return {
        "N": int(n),
        "png_path": str(output),
        "state_count": int(payload["metadata"]["state_count"]),
        "role_nodes": int(payload["metadata"]["role_node_count"]),
        "role_edges": int(payload["metadata"]["role_edge_count"]),
        "coordinate_warnings": coordinate_warnings,
        "largest_role": {
            "role_id": payload["metadata"]["largest_role_id"],
            "count": int(payload["metadata"]["largest_role_count"]),
        },
        "render_sha256": file_sha256(output),
    }


def build_or_reuse_render_direct_graph_n(
    n,
    reuse_existing_exports=True,
    output_path=None,
    cluster_offset=None,
    render_config=None,
    canvas_size=None,
):
    """Load or build one direct role graph and render it without raw edge export."""
    payload, reused, json_path = load_or_build_direct_role_graph(int(n), reuse_existing_exports=reuse_existing_exports)
    output = Path(output_path) if output_path is not None else notebook_role_png_path(n)
    _path, coordinate_warnings = render_direct_graph(
        payload,
        output,
        cluster_offset=cluster_offset,
        render_config=render_config,
        canvas_size=canvas_size,
    )
    probe_pairs = n10_probe_coordinate_pairs() if int(n) == 10 else ()
    return {
        "N": int(n),
        "json_path": json_path,
        "png_path": str(output),
        "reused_existing_export": bool(reused),
        "coordinate_summary": coordinate_summary(payload),
        "inspected_coordinates": inspect_distance_coordinates(payload, probe_pairs),
        "coordinate_warnings": coordinate_warnings,
        "state_count": int(payload["metadata"]["state_count"]),
        "role_nodes": int(payload["metadata"]["role_node_count"]),
        "role_edges": int(payload["metadata"]["role_edge_count"]),
        "largest_role": {
            "role_id": payload["metadata"]["largest_role_id"],
            "count": int(payload["metadata"]["largest_role_count"]),
        },
        "render_sha256": file_sha256(output),
    }


def build_write_render_n(n):
    """Build, validate, write, and render one direct role graph."""
    started = time.perf_counter()
    payload = build_direct_role_graph(n)
    validate_payload(payload)
    text = write_json(payload, role_json_path(n))
    second_text = json.dumps(build_direct_role_graph(n), indent=2, sort_keys=True) + "\n"
    deterministic_json = text == second_text
    if not deterministic_json:
        raise RuntimeError(f"n={int(n)} direct JSON is not deterministic across repeated builds.")
    render_direct_graph(payload, role_png_path(n))
    first_hash = file_sha256(role_png_path(n))
    render_direct_graph(payload, role_png_path(n))
    second_hash = file_sha256(role_png_path(n))
    if first_hash != second_hash:
        raise RuntimeError(f"n={int(n)} PNG render is not deterministic.")
    return {
        "N": int(n),
        "json_path": str(role_json_path(n)),
        "png_path": str(role_png_path(n)),
        "state_count": int(payload["metadata"]["state_count"]),
        "role_nodes": int(payload["metadata"]["role_node_count"]),
        "role_edges": int(payload["metadata"]["role_edge_count"]),
        "largest_role": {
            "role_id": payload["metadata"]["largest_role_id"],
            "count": int(payload["metadata"]["largest_role_count"]),
        },
        "runtime_seconds_total": round(time.perf_counter() - started, 3),
        "render_sha256": first_hash,
        "deterministic_json_checked": bool(deterministic_json),
    }


def main(n_values=DEFAULT_N_VALUES):
    """Build and render direct role graphs for the requested n values."""
    summaries = []
    for n in n_values:
        summaries.append(build_write_render_n(int(n)))
        print(json.dumps({"event": "completed_n", **summaries[-1]}, indent=2, sort_keys=True), flush=True)
    print(json.dumps(summaries, indent=2, sort_keys=True))
    return summaries


if __name__ == "__main__":
    main()
