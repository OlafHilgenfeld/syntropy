from dataclasses import dataclass

from core.legal_moves import _enumerate_legal_moves
from core.mechanics import apply_block_move
from core import rules
from core.state_model import GameState


@dataclass(frozen=True)
class FastPathMoveBasis:
    """Store one deterministic legal-move basis plus stable state-local move-id lookup."""

    moves: tuple[dict[str, int], ...]
    move_id_by_triplet: dict[tuple[int, int, int], int]


@dataclass(frozen=True)
class FastPathMoveMetadata:
    """Store policy-neutral metadata and reindexing rows for one move basis."""

    move_ids_in_order: tuple[int, ...]
    triplets_in_order: tuple[tuple[int, int, int], ...]
    raw_row_indices: tuple[int, ...]
    raw_reindex_rows: tuple[tuple[int, ...], ...]


@dataclass(frozen=True)
class FastPathNextStateMatrix:
    """Store one next-state matrix aligned 1:1 with move metadata ordering."""

    move_ids_in_order: tuple[int, ...]
    triplets_in_order: tuple[tuple[int, int, int], ...]
    next_states_in_order: tuple[tuple[tuple[int, int], ...], ...]


@dataclass(frozen=True)
class _NCardsKernel:
    """Store cached per-card-count lookup data for raw row references and reindex rows."""

    raw_index_by_triplet: dict[tuple[int, int, int], int]
    reindex_row_by_triplet: dict[tuple[int, int, int], tuple[int, ...]]


_N_CARDS_KERNELS: dict[int, _NCardsKernel] = {}


def _n_cards_kernel(n_cards: int) -> _NCardsKernel:
    """Return cached per-card-count raw-index and reindex-row mappings."""
    n = int(n_cards)
    cached = _N_CARDS_KERNELS.get(n)
    if cached is not None:
        return cached

    raw_index_by_triplet = _raw_triplet_index_by_n(n)
    reindex_row_by_triplet: dict[tuple[int, int, int], tuple[int, ...]] = {}
    for triplet in raw_index_by_triplet:
        reindex_row_by_triplet[triplet] = _reindex_row(n, triplet[0], triplet[1], triplet[2])

    built = _NCardsKernel(
        raw_index_by_triplet=raw_index_by_triplet,
        reindex_row_by_triplet=reindex_row_by_triplet,
    )
    _N_CARDS_KERNELS[n] = built
    return built


def _raw_triplet_index_by_n(n_cards: int) -> dict[tuple[int, int, int], int]:
    """Return deterministic raw-move row index keyed by (src_idx,dst_idx,length) for one card count."""
    dummy = GameState.from_hand([(0, idx) for idx in range(int(n_cards))], rules=rules.RULES_STD, seed=0)
    raw_moves = _enumerate_legal_moves(dummy)
    index_by_triplet: dict[tuple[int, int, int], int] = {}
    for idx, move in enumerate(raw_moves):
        triplet = (int(move["src_idx"]), int(move["dst_idx"]), int(move["length"]))
        if triplet in index_by_triplet:
            raise AssertionError("Raw move basis requires unique (src_idx,dst_idx,length) triplets.")
        index_by_triplet[triplet] = int(idx)
    return index_by_triplet


def _reindex_row(n_cards: int, src_idx: int, dst_idx: int, length: int) -> tuple[int, ...]:
    """Return one index row mapping state seq to next-state seq for one legal move triplet."""
    indices = list(range(int(n_cards)))
    block = indices[int(src_idx) : int(src_idx) + int(length)]
    rest = indices[: int(src_idx)] + indices[int(src_idx) + int(length) :]
    reordered = rest[: int(dst_idx)] + block + rest[int(dst_idx) :]
    return tuple(int(idx) for idx in reordered)


def build_fastpath_move_basis(state_canonical: GameState) -> FastPathMoveBasis:
    """Return deterministic legal moves and state-local move ids for one canonical state."""
    legal_moves = state_canonical.legal_moves()
    if not legal_moves:
        return FastPathMoveBasis(moves=(), move_id_by_triplet={})

    ordered_moves = tuple(dict(move) for move in legal_moves)

    move_id_by_triplet: dict[tuple[int, int, int], int] = {}
    for idx, move in enumerate(ordered_moves):
        triplet = (int(move["src_idx"]), int(move["dst_idx"]), int(move["length"]))
        if triplet in move_id_by_triplet:
            raise AssertionError("FastPathMoveBasis requires unique (src_idx,dst_idx,length) per legal move.")
        move_id_by_triplet[triplet] = int(idx)

    if len(move_id_by_triplet) != len(ordered_moves):
        raise AssertionError("FastPathMoveBasis move-id map size mismatch.")

    return FastPathMoveBasis(moves=ordered_moves, move_id_by_triplet=move_id_by_triplet)


def build_fastpath_move_metadata(state_canonical: GameState, basis: FastPathMoveBasis) -> FastPathMoveMetadata:
    """Return policy-neutral metadata/reindexing aligned 1:1 with one state-local move basis."""
    n_cards = int(len(state_canonical.seq))
    kernel = _n_cards_kernel(n_cards)

    move_ids_in_order: list[int] = []
    triplets_in_order: list[tuple[int, int, int]] = []
    raw_row_indices: list[int] = []
    raw_reindex_rows: list[tuple[int, ...]] = []

    for move in basis.moves:
        triplet = (int(move["src_idx"]), int(move["dst_idx"]), int(move["length"]))
        move_id = basis.move_id_by_triplet.get(triplet)
        if move_id is None:
            raise AssertionError("FastPathMoveMetadata requires triplet present in state-local move-id map.")
        if triplet not in kernel.raw_index_by_triplet:
            raise AssertionError("FastPathMoveMetadata triplet missing in raw move index basis.")

        move_ids_in_order.append(int(move_id))
        triplets_in_order.append(triplet)
        raw_row_indices.append(int(kernel.raw_index_by_triplet[triplet]))
        raw_reindex_rows.append(kernel.reindex_row_by_triplet[triplet])

    return FastPathMoveMetadata(
        move_ids_in_order=tuple(move_ids_in_order),
        triplets_in_order=tuple(triplets_in_order),
        raw_row_indices=tuple(raw_row_indices),
        raw_reindex_rows=tuple(raw_reindex_rows),
    )


def build_fastpath_next_state_matrix(
    state_canonical: GameState, metadata: FastPathMoveMetadata
) -> FastPathNextStateMatrix:
    """Return next states for all metadata-aligned moves via explicit reindexing only."""
    seq = tuple(state_canonical.seq)
    next_states: list[tuple[tuple[int, int], ...]] = []

    for row in metadata.raw_reindex_rows:
        next_states.append(tuple(seq[idx] for idx in row))

    return FastPathNextStateMatrix(
        move_ids_in_order=tuple(metadata.move_ids_in_order),
        triplets_in_order=tuple(metadata.triplets_in_order),
        next_states_in_order=tuple(next_states),
    )


def assert_next_state_matrix_matches_mechanics(
    state_canonical: GameState, basis: FastPathMoveBasis, matrix: FastPathNextStateMatrix
) -> None:
    """Assert matrix-derived next states match authoritative mechanics per move."""
    if len(basis.moves) != len(matrix.next_states_in_order):
        raise AssertionError("Next-state matrix length mismatch against move basis.")

    for idx, move in enumerate(basis.moves):
        move_triplet = (int(move["src_idx"]), int(move["dst_idx"]), int(move["length"]))
        if move_triplet != matrix.triplets_in_order[idx]:
            raise AssertionError("Next-state matrix triplet alignment mismatch.")
        expected, _effect = apply_block_move(tuple(state_canonical.seq), move["block"], int(move["shift"]))
        if tuple(expected) != tuple(matrix.next_states_in_order[idx]):
            raise AssertionError("Next-state matrix deviates from mechanics.")
