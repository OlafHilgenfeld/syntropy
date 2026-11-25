# tests/test_determinism.py

def test_resolve_is_deterministic(ctx: object, state: object, smoke_feature_ids: object) -> object:
    """Validate expected behavior for this test helper or test case."""
    out1 = {fid: ctx.resolve(state, fid) for fid in smoke_feature_ids}
    out2 = {fid: ctx.resolve(state, fid) for fid in smoke_feature_ids}

    assert out1 == out2
