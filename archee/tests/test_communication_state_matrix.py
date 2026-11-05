from backend.arche.communication_state import (
    CommunicationStateDefinition,
    communication_state_index,
    communication_state_slot_index,
    default_communication_states,
    get_communication_state,
    get_communication_state_by_slot,
)


CANONICAL_IDS = (
    "grounded_anchor",
    "warm_host",
    "collaborative_spark",
    "playful_provocateur",
    "gentle_coach",
    "compassionate_challenger",
    "clinical_strategist",
    "vigilant_guardian",
    "tactical_commander",
    "reverent_witness",
)

CANONICAL_SLOTS = tuple(f"St{index}" for index in range(10))


def test_default_communication_states_are_exactly_ten_and_ordered():
    states = default_communication_states()

    assert len(states) == 10
    assert tuple(state.state_id for state in states) == CANONICAL_IDS
    assert tuple(state.canonical_slot for state in states) == CANONICAL_SLOTS
    assert all(isinstance(state, CommunicationStateDefinition) for state in states)


def test_communication_states_are_relational_postures_not_flat_tasks():
    states = default_communication_states()

    for state in states:
        assert state.name
        assert state.core_function
        assert state.closeness
        assert state.pressure
        assert state.risk_posture
        assert state.expressive_temperature
        assert state.relationship_contract
        assert state.enter_when
        assert state.avoid_when
        assert state.forbid


def test_communication_state_index_and_lookup():
    index = communication_state_index()

    assert tuple(index) == CANONICAL_IDS
    assert get_communication_state("tactical_commander") is index["tactical_commander"]
    assert index["tactical_commander"].pressure == "high"
    assert index["reverent_witness"].pressure == "very_low"
    assert index["vigilant_guardian"].relationship_contract == "protector"


def test_communication_state_slot_index_and_future_st_identity_lookup():
    slot_index = communication_state_slot_index()

    assert tuple(slot_index) == CANONICAL_SLOTS
    assert get_communication_state_by_slot("St0").state_id == "grounded_anchor"
    assert get_communication_state_by_slot("St7").state_id == "vigilant_guardian"
    assert get_communication_state_by_slot("St8").state_id == "tactical_commander"
    assert get_communication_state_by_slot("St9").state_id == "reverent_witness"


def test_engine_owned_state_cartridge_flavor_boundary_is_explicit():
    state = get_communication_state("collaborative_spark")
    payload = state.as_dict()

    assert payload["state_id"] == "collaborative_spark"
    assert payload["canonical_slot"] == "St2"
    assert payload["relationship_contract"] == "creative_partner"
    assert "voice" not in payload
    assert "persona" not in payload
    assert "model" not in payload
