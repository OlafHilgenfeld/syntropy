from . import domain_types as T
from dataclasses import dataclass, field
import random

@dataclass
class Deck:
    """Represent a mutable card container used for deterministic hand generation."""
    cards: list[T.Token] = field(default_factory=list)

    @classmethod
    def standard(cls, rules: T.Ruleset) -> "Deck":
        """Build a full deck from ruleset color and value ranges."""
        return cls(cards=[(cid, val) for cid in range(rules.n_colors) for val in range(rules.n_values)])

    def shuffle(self, seed: int | None = None) -> "Deck":
        """Shuffle the deck in place using an optional deterministic seed."""
        random.Random(seed).shuffle(self.cards)
        return self

    def sort(self) -> "Deck":
        """Sort deck cards by color identifier and then value identifier."""
        # sortiert nach color_id, dann value
        self.cards.sort(key=lambda t: (t[0], t[1]))
        return self

    def draw(self, n: int = 6) -> T.Hand:
        """Draw the first n cards and remove them from the deck."""
        # zieht n von oben (wie Stack)
        hand = self.cards[:n]
        self.cards = self.cards[n:]
        return tuple(hand)


@dataclass(frozen=True)
class Move:
    """Capture one concrete move input and its realized state transition."""
    # --- INPUT (Spieler-Geste / Wrapper-Input)
    block: int | tuple[int, ...]   # z.B. 345 oder (3,4,5)
    shift: int                        # negativ = links, positiv = rechts

    # --- Nummer des Move – redundant aber praktisch für Logs/Debug/Replays
    n: int

    # --- EFFEKT (was tatsächlich passiert ist)
    src_idx: int                          # Startindex des Blocks in "before"
    dst_idx: int                          # Startindex des Blocks in "after"
    length: int                       # Blockgröße
    tokens: tuple[T.Token, ...]       # Tokens, die bewegt wurden

    before: T.Hand
    after: T.Hand

    @property
    def direction(self) -> int:
        """Return signed movement direction as -1, 0, or +1."""
        # -1 oder +1 (0 sollte praktisch nicht vorkommen; falls doch -> 0)
        d = self.dst_idx - self.src_idx
        return 0 if d == 0 else (1 if d > 0 else -1)

    @property
    def step(self) -> int:
        """Return the absolute move distance between source and destination."""
        return abs(self.dst_idx - self.src_idx)

    @property
    def effective_shift(self) -> int:
        """Return the effective signed displacement after boundary validation."""
        # falls du später clamping / randfälle sichtbar machen willst
        return self.dst_idx - self.src_idx


@dataclass
class GameState:
    """Hold the mutable session state and ordered move history."""
    seq: T.Hand
    rules: T.Ruleset
    cards: int
    seed: int | None

    moves: int = 0
    # revision: int = 0
    move_history: list["Move"] = field(default_factory=list)

    def commit(self, new_seq: T.Hand, move: "Move") -> None:
        """Apply a new sequence and append its move to history."""
        self.seq = new_seq
        self.moves += 1
        # self.revision += 1
        self.move_history.append(move)

    def undo(self) -> None:
        """Revert state to the previous move snapshot when available."""
        if not self.move_history:
            return
        last = self.move_history.pop()
        self.seq = last.before
        self.moves = max(0, self.moves - 1)
        # self.revision += 1

    def legal_moves(self) -> list[dict[str, int]]:
        """Return legal moves in mirror-consistent canonical order for policy selection."""
        from .legal_moves import canonical_ordered_moves

        return canonical_ordered_moves(self)

    @classmethod
    def from_hand(
        cls, hand: list[T.Token] | tuple[T.Token, ...], *, rules: T.Ruleset, seed: int | None = None
    ) -> "GameState":
        """Create a game state from an existing hand and explicit world parameters."""
        hand = tuple(hand)
        return cls(seq=hand, rules=rules, cards=len(hand), seed=seed)

    @classmethod
    def new_hand(cls, deck: "Deck", *, rules: T.Ruleset, cards: int = 10, seed: int | None = None) -> "GameState":
        """Create a new game state by shuffling and drawing from a deck."""
        deck.shuffle(seed=seed)
        hand = tuple(deck.draw(cards))
        return cls(seq=hand, rules=rules, cards=int(cards), seed=seed)

# @dataclass
# class GameState:
#     seq: T.Hand
#     rules: T.Ruleset
#     cards: int
#     seed: int | None

#     moves: int = 0
#     revision: int = 0
#     move_history: list["Move"] = field(default_factory=list)

#     def commit(self, new_seq: T.Hand, move: "Move") -> None:
#         self.seq = new_seq
#         self.moves += 1
#         self.revision += 1
#         self.move_history.append(move)

#     def undo(self) -> None:
#         if not self.move_history:
#             return
#         last = self.move_history.pop()
#         self.seq = last.before
#         self.moves = max(0, self.moves - 1)
#         self.revision += 1

#     @classmethod
#     def from_hand(cls, hand, *, rules: T.Ruleset, seed=None) -> "GameState":
#         hand = tuple(hand)
#         return cls(seq=hand, rules=rules, cards=len(hand), seed=seed)

#     @classmethod
#     def new_hand(cls, deck: "Deck", *, rules: T.Ruleset, cards: int = 10, seed=None) -> "GameState":
#         deck.shuffle(seed=seed)
#         hand = tuple(deck.draw(cards))
#         return cls(seq=hand, rules=rules, cards=int(cards), seed=seed)
