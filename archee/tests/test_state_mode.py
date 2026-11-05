from backend.arche import MODE_CALL_POLICY, MODE_SEED_POLICY, CallPolicy, SeedPolicy


def test_mode_call_policy():
    assert MODE_CALL_POLICY['611'] == CallPolicy.OPTIONAL_MULTI
    assert MODE_CALL_POLICY['711'] == CallPolicy.OPTIONAL_MULTI
    assert MODE_CALL_POLICY['811'] == CallPolicy.OPTIONAL_MULTI
    assert MODE_CALL_POLICY['911'] == CallPolicy.SINGLE


def test_mode_seed_policy():
    assert MODE_SEED_POLICY['611'] == SeedPolicy.OPTIONAL_MULTI
    assert MODE_SEED_POLICY['711'] == SeedPolicy.OPTIONAL_MULTI
    assert MODE_SEED_POLICY['811'] == SeedPolicy.SINGLE
    assert MODE_SEED_POLICY['911'] == SeedPolicy.SINGLE
