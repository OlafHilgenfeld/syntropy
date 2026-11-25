from dataclasses import dataclass

Token = tuple[int, int]   # (color_id, value_id)
Hand  = tuple[Token, ...]

@dataclass(frozen=True)
class Ruleset:
    """Store immutable rules that define colors, classes, and value range."""
    n_values: int                    # z.B. 8
    color_to_class: tuple[int, ...]  # Länge = n_colors; z.B. (0,0,1,1)

    @property
    def n_colors(self) -> int:
        """Return the number of colors derived from class assignments."""
        return len(self.color_to_class)

    @property
    def n_classes(self) -> int:
        """Return the number of distinct class identifiers in this ruleset."""
        return len(set(self.color_to_class))

    def class_of_color(self, color_id: int) -> int:
        """Return the class identifier for a given color identifier."""
        return self.color_to_class[color_id]
