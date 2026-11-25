# tests/test_dag_invariants.py

def test_deps_exist(registry: object) -> object:
    # specs = registry._specs  # ok im Test (white-box), sonst fehlt dir eine "all_specs()" API
    """Validate expected behavior for this test helper or test case."""
    specs = registry.all_specs()

    for fid, spec in specs.items():
        for dep in spec.deps:
            assert dep in specs, f"{fid} depends on missing feature: {dep}"


def test_dag_has_no_cycles(registry: object) -> object:
    # specs = registry._specs
    """Validate expected behavior for this test helper or test case."""
    specs = registry.all_specs()

    visiting = set()
    visited = set()

    def dfs(fid: object) -> object:
        """Return the computed result for `dfs`."""
        if fid in visited:
            return
        if fid in visiting:
            raise AssertionError(f"Cycle detected at feature: {fid}")
        visiting.add(fid)
        for dep in specs[fid].deps:
            dfs(dep)
        visiting.remove(fid)
        visited.add(fid)

    for fid in specs:
        dfs(fid)
