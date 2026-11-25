from dataclasses import dataclass


@dataclass
class EMoveWorkUnits:
    name: str = "e_move_work_units"

    def value(self, state: object, ctx: object) -> object:
        """Return per-move canonical work units as distance times moved block length."""
        dists = ctx.resolve(state, "m_move_distances")
        lens = ctx.resolve(state, "m_blocksizes")
        return [int(dist) * int(length) for dist, length in zip(dists, lens, strict=True)]

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_e(state, self.name)}


# ─────────────────────────────
# ABGELEITET (Non-Leaf) – deine bisherigen E-Features
# ─────────────────────────────

@dataclass
class ENumMoves:
    name: str = "e_num_moves"

    def value(self, state: object, ctx: object) -> object:
        """Return number of canonical moves from move-history length sequence."""
        lens = ctx.resolve(state, "m_blocksizes")
        return int(len(lens))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_e(state, self.name)}


@dataclass
class ETotalDistance:
    name: str = "e_total_distance"

    def value(self, state: object, ctx: object) -> object:
        """Return total absolute canonical move distance."""
        dists = ctx.resolve(state, "m_move_distances")
        return int(sum(dists))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_e(state, self.name)}


@dataclass
class ETotalDeadheadDistance:
    name: str = "e_total_deadhead_distance"

    def value(self, state: object, ctx: object) -> object:
        """Return summed deadhead distance from one move destination to the next move source."""
        destinations = [int(value) for value in ctx.resolve(state, "m_destinations")]
        sources = [int(value) for value in ctx.resolve(state, "m_sources")]
        n = min(len(destinations), len(sources))
        if n <= 1:
            return 0
        return int(sum(abs(int(sources[i]) - int(destinations[i - 1])) for i in range(1, n)))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_e(state, self.name)}


@dataclass
class EMaxSingleDistance:
    name: str = "e_max_single_distance"

    def value(self, state: object, ctx: object) -> object:
        """Return maximum absolute canonical single-move distance."""
        dists = ctx.resolve(state, "m_move_distances")
        return int(max(dists)) if dists else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_e(state, self.name)}


@dataclass
class ETotalTokensMoved:
    name: str = "e_total_tokens_moved"

    def value(self, state: object, ctx: object) -> object:
        """Return total number of tokens moved across canonical move history."""
        lens = ctx.resolve(state, "m_blocksizes")
        return int(sum(lens))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_e(state, self.name)}


@dataclass
class EMaxBlockSize:
    name: str = "e_max_block_size"

    def value(self, state: object, ctx: object) -> object:
        """Return largest moved block size in canonical move history."""
        lens = ctx.resolve(state, "m_blocksizes")
        return int(max(lens)) if lens else 0

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_e(state, self.name)}


@dataclass
class ENumBlockMoves:
    name: str = "e_num_block_moves"

    def value(self, state: object, ctx: object) -> object:
        """Return number of canonical moves with block length greater than one."""
        lens = ctx.resolve(state, "m_blocksizes")
        return int(sum(1 for ln in lens if ln > 1))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_e(state, self.name)}


@dataclass
class ENumSingleMoves:
    name: str = "e_num_single_moves"

    def value(self, state: object, ctx: object) -> object:
        """Return number of canonical moves with block length equal to one."""
        lens = ctx.resolve(state, "m_blocksizes")
        return int(sum(1 for ln in lens if ln == 1))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_e(state, self.name)}


@dataclass
class ETotalWork:
    name: str = "e_total_work"

    def value(self, state: object, ctx: object) -> object:
        """Return total canonical work as sum of per-move work units."""
        work = ctx.resolve(state, "e_move_work_units")
        return int(sum(work))

    def extract(self, state: object) -> object:
        """Return the computed result for `extract`."""
        return {self.name: _eval_e(state, self.name)}


# ─────────────────────────────
# Registry-Liste (für Notebook/Registrierung)
# ─────────────────────────────

E_FEATURES = [
    # Basis
    EMoveWorkUnits(),

    # Abgeleitet (ehemals Leaf)
    ENumMoves(),
    ETotalDistance(),
    ETotalDeadheadDistance(),
    EMaxSingleDistance(),
    ETotalTokensMoved(),
    EMaxBlockSize(),
    ENumBlockMoves(),
    ENumSingleMoves(),
    ETotalWork(),
]


# ─────────────────────────────
# Optional: extract()-Support für Non-Leaf-Features via Engine (lazy singleton)
# ─────────────────────────────


_E_ENGINE = None

def _get_e_engine() -> object:
    """Return the computed result for `_get_e_engine`."""
    global _E_ENGINE
    if _E_ENGINE is None:
        # Lazy import: vermeidet Import-Zyklen beim Laden des Moduls
        from .feature_engine import FeatureEngine, FeatureRegistry, register_feature_list
        from .m_features import MBlocksizes, MDestinations, MMoveDistances, MSources

        reg = FeatureRegistry()
        register_feature_list(reg, E_FEATURES + [MBlocksizes(), MMoveDistances(), MDestinations(), MSources()])
        _E_ENGINE = FeatureEngine(reg)
    return _E_ENGINE


def _eval_e(state: object, fid: object) -> object:
    """Return the computed result for `_eval_e`."""
    return _get_e_engine().eval(state, fid)
