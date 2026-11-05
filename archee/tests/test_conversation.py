from backend.arche import Conversation, TurnRecord, create_conversation, create_turn_record


def test_create_turn_record():
    turn = create_turn_record("user", "hello", metadata={"source": "test"})

    assert isinstance(turn, TurnRecord)
    assert turn.role == "user"
    assert turn.content == "hello"
    assert turn.metadata == {"source": "test"}
    assert turn.turn_id
    assert turn.created_at


def test_create_conversation_defaults():
    conversation = create_conversation(metadata={"kind": "dialogue"})

    assert isinstance(conversation, Conversation)
    assert conversation.turns == []
    assert conversation.summary is None
    assert conversation.metadata == {"kind": "dialogue"}
    assert conversation.conversation_id
    assert conversation.created_at
    assert conversation.modified_at


def test_append_turn_adds_ordered_turn_and_updates_modified_at():
    conversation = create_conversation()
    before = conversation.modified_at

    first = conversation.append_turn("user", "question")
    second = conversation.append_turn("assistant", "answer", metadata={"draft": False})

    assert conversation.turns == [first, second]
    assert first.role == "user"
    assert second.role == "assistant"
    assert second.metadata == {"draft": False}
    assert conversation.modified_at >= before


def test_latest_turn_returns_most_recent_turn():
    conversation = create_conversation()

    assert conversation.latest_turn() is None

    first = conversation.append_turn("user", "one")
    second = conversation.append_turn("assistant", "two")

    assert conversation.latest_turn() is second
    assert conversation.latest_turn() is not first


def test_turn_count_counts_raw_turns():
    conversation = create_conversation()

    assert conversation.turn_count() == 0

    conversation.append_turn("user", "one")
    conversation.append_turn("assistant", "two")

    assert conversation.turn_count() == 2


def test_clear_summary_does_not_touch_turns():
    turn = create_turn_record("user", "keep me")
    conversation = create_conversation(turns=[turn], summary="compressed")

    conversation.clear_summary()

    assert conversation.summary is None
    assert conversation.turns == [turn]


def test_conversation_as_dict_serializes_turns():
    conversation = create_conversation(metadata={"kind": "dialogue"})
    turn = conversation.append_turn("user", "hello")

    snapshot = conversation.as_dict()

    assert snapshot["conversation_id"] == conversation.conversation_id
    assert snapshot["turns"][0]["turn_id"] == turn.turn_id
    assert snapshot["turns"][0]["content"] == "hello"
    assert snapshot["metadata"] == {"kind": "dialogue"}
