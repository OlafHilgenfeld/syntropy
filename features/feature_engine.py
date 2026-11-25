from dataclasses import dataclass

from .feature_metadata import (
    ALLOWED_AXES,
    ALLOWED_LAYERS,
    ALLOWED_STATUSES,
    ALLOWED_SYMMETRY_CLASSES,
    FeatureMetadata,
    PUBLIC_SYMMETRY_CLASSES,
    load_feature_metadata,
)


@dataclass(frozen=True)
class FeatureSpec:
    """Represent one runtime feature specification used by the DAG engine."""

    id: str
    deps: tuple[str, ...]
    compute: object
    doc: str = ""
    version: str = "1.0"
    axis: str = ""
    layer: str = ""
    status: str = ""
    symmetry_class: str = ""
    value_type: str = ""
    notes: str = ""
    tags: tuple[str, ...] = ()
    internal_only: bool = False


class FeatureRegistry:
    """Store and validate feature specs as one directed acyclic graph."""

    def __init__(self) -> None:
        """Initialize an empty in-memory feature specification registry."""
        self._specs: dict[str, FeatureSpec] = {}

    def register(self, spec: FeatureSpec) -> None:
        """Register one feature spec and normalize dependency metadata."""
        if spec.id in self._specs:
            raise KeyError(f"Feature already registered: {spec.id}")

        deps_obj = spec.deps or ()
        if isinstance(deps_obj, str):
            deps = (deps_obj,)
        elif isinstance(deps_obj, tuple):
            deps = deps_obj
        else:
            deps = tuple(deps_obj)

        tags_obj = spec.tags or ()
        tags = tags_obj if isinstance(tags_obj, tuple) else tuple(tags_obj)

        normalized = FeatureSpec(
            id=spec.id,
            deps=deps,
            compute=spec.compute,
            doc=spec.doc or "",
            version=spec.version or "1.0",
            axis=spec.axis or "",
            layer=spec.layer or "",
            status=spec.status or "",
            symmetry_class=spec.symmetry_class or "",
            value_type=spec.value_type or "",
            notes=spec.notes or "",
            tags=tags,
            internal_only=bool(spec.internal_only),
        )
        self._specs[normalized.id] = normalized

    def has(self, fid: str) -> bool:
        """Return whether one feature identifier exists in the registry."""
        return fid in self._specs

    def get(self, fid: str) -> FeatureSpec:
        """Return one registered feature specification by identifier."""
        return self._specs[fid]

    def all_specs(self) -> dict[str, FeatureSpec]:
        """Return a shallow copy of all registered feature specs."""
        return dict(self._specs)

    def ids(self) -> tuple[str, ...]:
        """Return all feature identifiers sorted alphabetically."""
        return tuple(sorted(self._specs.keys()))

    def by_axis(self, axis: str) -> tuple[str, ...]:
        """Return feature identifiers filtered by one axis value."""
        canonical_axis = (axis or "").upper()
        return tuple(sorted(fid for fid, s in self._specs.items() if (s.axis or "").upper() == canonical_axis))

    def by_layer(self, layer: str) -> tuple[str, ...]:
        """Return feature identifiers filtered by one layer value."""
        canonical_layer = (layer or "").lower()
        return tuple(sorted(fid for fid, s in self._specs.items() if (s.layer or "").lower() == canonical_layer))

    def composites(self) -> tuple[str, ...]:
        """Return the sorted list of composite-layer feature identifiers."""
        return self.by_layer("composite")

    def graph(self) -> dict[str, tuple[str, ...]]:
        """Return the dependency graph as a mapping feature->dependency tuple."""
        return {fid: tuple(spec.deps) for fid, spec in self._specs.items()}

    def validate(self, *, check_layers: bool = True) -> bool:
        """Validate metadata invariants, dependency existence, DAG shape, and layer rules."""
        specs = self._specs

        for fid, spec in specs.items():
            if spec.axis not in ALLOWED_AXES:
                raise AssertionError(f"{fid}: invalid axis {spec.axis!r}")
            if spec.layer not in ALLOWED_LAYERS:
                raise AssertionError(f"{fid}: invalid layer {spec.layer!r}")
            if spec.status not in ALLOWED_STATUSES:
                raise AssertionError(f"{fid}: invalid status {spec.status!r}")
            if spec.symmetry_class not in ALLOWED_SYMMETRY_CLASSES:
                raise AssertionError(f"{fid}: invalid symmetry_class {spec.symmetry_class!r}")
            if not str(spec.value_type).strip():
                raise AssertionError(f"{fid}: value_type must be non-empty")
            if spec.internal_only and spec.symmetry_class != "unclassified":
                raise AssertionError(
                    f"{fid}: internal_only features must use symmetry_class='unclassified'"
                )
            if (not spec.internal_only) and spec.symmetry_class not in PUBLIC_SYMMETRY_CLASSES:
                raise AssertionError(
                    f"{fid}: public features must use a classified symmetry_class, got {spec.symmetry_class!r}"
                )

        missing: list[tuple[str, str]] = []
        for fid, spec in specs.items():
            for dep in spec.deps:
                if dep not in specs:
                    missing.append((fid, dep))
        if missing:
            preview = [f"{fid} depends on missing feature: {dep}" for fid, dep in missing[:25]]
            more = "" if len(missing) <= 25 else f" (+{len(missing) - 25} more)"
            raise AssertionError("Missing feature deps:\n- " + "\n- ".join(preview) + more)

        visiting: set[str] = set()
        visited: set[str] = set()
        stack: list[str] = []

        def dfs(node_id: str) -> None:
            """Visit one node recursively and fail fast on cycle detection."""
            if node_id in visited:
                return
            if node_id in visiting:
                if node_id in stack:
                    idx = stack.index(node_id)
                    cycle = stack[idx:] + [node_id]
                else:
                    cycle = [node_id, node_id]
                raise AssertionError("Feature dependency cycle detected: " + " -> ".join(cycle))

            visiting.add(node_id)
            stack.append(node_id)
            for dep_id in specs[node_id].deps:
                dfs(dep_id)
            stack.pop()
            visiting.remove(node_id)
            visited.add(node_id)

        for fid in sorted(specs.keys()):
            if fid not in visited:
                dfs(fid)

        if check_layers:
            bad: list[str] = []

            for fid, spec in specs.items():
                if spec.layer == "basis" and spec.deps:
                    bad.append(f"{fid}: layer=basis but deps={spec.deps}")

            for fid, spec in specs.items():
                if spec.layer == "structure":
                    for dep in spec.deps:
                        if specs[dep].layer == "composite":
                            bad.append(f"{fid}: structure depends on composite {dep}")

            for fid, spec in specs.items():
                if spec.layer == "composite":
                    for dep in spec.deps:
                        if specs[dep].layer not in ("basis", "structure"):
                            bad.append(
                                f"{fid}: composite depends on {dep} with disallowed layer={specs[dep].layer!r}"
                            )

            if bad:
                raise AssertionError("Layer rule violations:\n- " + "\n- ".join(bad))

        return True

    def toposort(self, fids: list[str] | tuple[str, ...] | None = None) -> tuple[str, ...]:
        """Return deterministic topological order for all or selected subgraph nodes."""
        specs = self._specs
        if fids is None:
            nodes = set(specs.keys())
        else:
            nodes = set(fids)
            stack = list(nodes)
            while stack:
                fid = stack.pop()
                if fid not in specs:
                    raise KeyError(f"Unknown feature: {fid}")
                for dep in specs[fid].deps:
                    if dep not in nodes:
                        nodes.add(dep)
                        stack.append(dep)

        indeg: dict[str, int] = {node: 0 for node in nodes}
        out_edges: dict[str, list[str]] = {node: [] for node in nodes}
        for node in nodes:
            for dep in specs[node].deps:
                if dep in nodes:
                    indeg[node] += 1
                    out_edges[dep].append(node)

        ready = sorted([node for node, degree in indeg.items() if degree == 0])
        order: list[str] = []
        while ready:
            node = ready.pop(0)
            order.append(node)
            for nxt in sorted(out_edges[node]):
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    ready.append(nxt)
                    ready.sort()

        if len(order) != len(nodes):
            raise AssertionError("Topo-sort failed: cycle or inconsistent deps exist in selected subgraph")

        return tuple(order)


class FeatureContext:
    """Provide per-evaluation cache and dependency resolution stack guards."""

    def __init__(self, registry: FeatureRegistry) -> None:
        """Initialize an empty feature-resolution context for one registry."""
        self.registry = registry
        self.cache: dict[str, object] = {}
        self._stack: list[str] = []

    def resolve(self, state: object, fid: str) -> object:
        """Resolve one feature value with caching and runtime cycle protection."""
        if fid in self.cache:
            return self.cache[fid]

        if fid in self._stack:
            cycle = " -> ".join(self._stack + [fid])
            raise RuntimeError(f"Feature dependency cycle detected: {cycle}")

        if not self.registry.has(fid):
            raise KeyError(f"Unknown feature: {fid}")

        spec = self.registry.get(fid)
        self._stack.append(fid)

        for dep in spec.deps:
            self.resolve(state, dep)

        value = spec.compute(state, self)
        self.cache[fid] = value
        self._stack.pop()
        return value


class FeatureEngine:
    """Evaluate registered features using a fresh context per request."""

    def __init__(self, registry: FeatureRegistry, *, validate_registry: bool = True) -> None:
        """Initialize one feature engine bound to a validated registry."""
        self.registry = registry
        if validate_registry:
            self.registry.validate(check_layers=True)

    def eval(self, state: object, fid: str) -> object:
        """Evaluate exactly one feature for one state deterministically."""
        ctx = FeatureContext(self.registry)
        for node_id in self.registry.toposort([fid]):
            ctx.resolve(state, node_id)
        return ctx.cache[fid]

    def eval_many(self, state: object, fids: list[str] | tuple[str, ...]) -> dict[str, object]:
        """Evaluate multiple features and return results by requested identifier."""
        ctx = FeatureContext(self.registry)
        for fid in self.registry.toposort(fids):
            ctx.resolve(state, fid)
        return {fid: ctx.cache[fid] for fid in fids}


def _call_value(feature: object, state: object, ctx: FeatureContext) -> object:
    """Call one feature object value method with ctx fallback compatibility."""
    try:
        return feature.value(state, ctx)
    except TypeError:
        return feature.value(state)


def _compute_from_feature(feature: object) -> object:
    """Wrap one feature object into a compute callable for runtime specs."""

    def compute(state: object, ctx: FeatureContext) -> object:
        """Compute one runtime feature value using wrapped feature object logic."""
        return _call_value(feature, state, ctx)

    return compute


def spec_from_feature_obj(feature: object, metadata: FeatureMetadata) -> FeatureSpec:
    """Build one FeatureSpec from a feature implementation and canonical YAML metadata."""
    fid = getattr(feature, "name", None)
    if not fid:
        raise ValueError(f"Feature object without .name: {feature}")

    deps = tuple(metadata.deps)
    description = metadata.description
    axis = metadata.axis
    layer = metadata.layer
    status = metadata.status
    symmetry_class = metadata.symmetry_class
    value_type = metadata.value_type
    notes = metadata.notes
    tags = tuple(metadata.tags)
    internal_only = bool(metadata.internal_only)

    return FeatureSpec(
        id=fid,
        deps=deps,
        compute=_compute_from_feature(feature),
        doc=description,
        version="1.0",
        axis=axis,
        layer=layer,
        status=status,
        symmetry_class=symmetry_class,
        value_type=value_type,
        notes=notes,
        tags=tags,
        internal_only=internal_only,
    )


def build_specs_from_metadata(
    feature_list: list[object] | tuple[object, ...],
    metadata_by_id: dict[str, FeatureMetadata],
) -> tuple[FeatureSpec, ...]:
    """Build runtime specs by matching YAML metadata to Python implementations by ID."""
    features_by_id: dict[str, object] = {}
    for feature in feature_list:
        fid = getattr(feature, "name", None)
        if not isinstance(fid, str) or not fid:
            raise AssertionError(f"Feature object without valid .name: {feature!r}")
        if fid in features_by_id:
            raise AssertionError(f"Duplicate Python feature implementation found: {fid}")
        features_by_id[fid] = feature

    metadata_ids = set(metadata_by_id.keys())
    implementation_ids = set(features_by_id.keys())

    missing_metadata = sorted(implementation_ids.difference(metadata_ids))
    if missing_metadata:
        raise AssertionError(
            "Missing YAML register entries for Python features: " + ", ".join(missing_metadata)
        )

    missing_implementation = sorted(metadata_ids.difference(implementation_ids))
    if missing_implementation:
        raise AssertionError(
            "YAML register entries without Python implementation: " + ", ".join(missing_implementation)
        )

    specs: list[FeatureSpec] = []
    for fid in sorted(metadata_by_id.keys()):
        specs.append(spec_from_feature_obj(features_by_id[fid], metadata_by_id[fid]))
    return tuple(specs)


def build_specs_for_feature_subset(
    feature_list: list[object] | tuple[object, ...],
    metadata_by_id: dict[str, FeatureMetadata],
) -> tuple[FeatureSpec, ...]:
    """Build runtime specs for one feature subset with mandatory metadata presence."""
    features_by_id: dict[str, object] = {}
    for feature in feature_list:
        fid = getattr(feature, "name", None)
        if not isinstance(fid, str) or not fid:
            raise AssertionError(f"Feature object without valid .name: {feature!r}")
        if fid in features_by_id:
            raise AssertionError(f"Duplicate Python feature implementation found: {fid}")
        features_by_id[fid] = feature

    missing_metadata = sorted(set(features_by_id.keys()).difference(metadata_by_id.keys()))
    if missing_metadata:
        raise AssertionError(
            "Missing YAML register entries for Python features: " + ", ".join(missing_metadata)
        )

    specs: list[FeatureSpec] = []
    for fid in sorted(features_by_id.keys()):
        specs.append(spec_from_feature_obj(features_by_id[fid], metadata_by_id[fid]))
    return tuple(specs)


def register_feature_list(
    registry: FeatureRegistry,
    feature_list: list[object] | tuple[object, ...],
    *,
    validate: bool = True,
    check_layers: bool = True,
    metadata_by_id: dict[str, FeatureMetadata] | None = None,
) -> None:
    """Register features by merging canonical YAML metadata with Python compute logic."""
    metadata = load_feature_metadata() if metadata_by_id is None else metadata_by_id
    implementation_ids = {str(getattr(feature, "name", "")) for feature in feature_list}
    if implementation_ids == set(metadata.keys()):
        specs = build_specs_from_metadata(feature_list, metadata)
    else:
        specs = build_specs_for_feature_subset(feature_list, metadata)

    for spec in specs:
        registry.register(spec)
    if validate:
        registry.validate(check_layers=check_layers)


def feature_ids(feature_list: list[object] | tuple[object, ...]) -> tuple[str, ...]:
    """Return feature identifiers from one ordered list of feature objects."""
    return tuple(str(feature.name) for feature in feature_list)
