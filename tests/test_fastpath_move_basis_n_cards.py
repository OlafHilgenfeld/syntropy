from core import rules
from core.mechanics import apply_block_move
from core.state_model import Deck, GameState
from policies.fast_numpy.move_basis import (
    build_fastpath_move_basis,
    build_fastpath_move_metadata,
    build_fastpath_next_state_matrix,
)


def _triplet(move: dict[str, int]) -> tuple[int, int, int]:
    return (int(move["src_idx"]), int(move["dst_idx"]), int(move["length"]))


def _state(seed: int, cards: int) -> GameState:
    deck = Deck.standard(rules.RULES_STD)
    return GameState.new_hand(deck, rules=rules.RULES_STD, cards=int(cards), seed=int(seed))


def test_fastpath_move_basis_and_next_state_matrix_for_multiple_card_counts() -> None:
    """Core regression: validate fastpath basis/matrix against legacy oracles, not policy semantics."""
    for cards in (3, 10, 32):
        state = _state(seed=17 + cards, cards=cards)
        legal = state.legal_moves()
        basis = build_fastpath_move_basis(state)
        metadata = build_fastpath_move_metadata(state, basis)
        matrix = build_fastpath_next_state_matrix(state, metadata)

        legal_triplets = [_triplet(move) for move in legal]
        basis_triplets = [_triplet(move) for move in basis.moves]
        assert basis_triplets == legal_triplets
        assert len(set(basis_triplets)) == len(basis_triplets)

        basis_again = build_fastpath_move_basis(state)
        assert [_triplet(move) for move in basis_again.moves] == basis_triplets

        assert metadata.triplets_in_order == tuple(basis_triplets)
        assert metadata.move_ids_in_order == tuple(range(len(basis_triplets)))
        assert all(isinstance(idx, int) and idx >= 0 for idx in metadata.raw_row_indices)

        for idx, move in enumerate(basis.moves):
            expected, _effect = apply_block_move(tuple(state.seq), move["block"], int(move["shift"]))
            assert tuple(expected) == tuple(matrix.next_states_in_order[idx])
