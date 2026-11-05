from backend.arche import (
    ExpressionCache,
    ExpressionCacheStatus,
    ExpressionEntry,
    ExpressionFragment,
    create_expression_cache,
    create_expression_entry,
    create_expression_fragment,
)


def test_create_expression_fragment():
    fragment = create_expression_fragment("hello", index=3, metadata={"kind": "chunk"})

    assert isinstance(fragment, ExpressionFragment)
    assert fragment.content == "hello"
    assert fragment.index == 3
    assert fragment.metadata == {"kind": "chunk"}
    assert fragment.fragment_id
    assert fragment.created_at


def test_create_expression_entry():
    fragment = create_expression_fragment("hello")

    entry = create_expression_entry(
        source_id="turn-1",
        fragments=[fragment],
        status=ExpressionCacheStatus.PAUSED,
        metadata={"kind": "entry"},
    )

    assert isinstance(entry, ExpressionEntry)
    assert entry.source_id == "turn-1"
    assert entry.fragments == [fragment]
    assert entry.status == ExpressionCacheStatus.PAUSED
    assert entry.metadata == {"kind": "entry"}


def test_entry_appends_fragments_and_concatenates_text():
    entry = create_expression_entry()

    first = entry.append_fragment("hel")
    second = entry.append_fragment("lo", metadata={"tail": True})

    assert first.index == 0
    assert second.index == 1
    assert second.metadata == {"tail": True}
    assert entry.text() == "hello"


def test_entry_status_transitions():
    entry = create_expression_entry()

    entry.pause()
    assert entry.status == ExpressionCacheStatus.PAUSED

    entry.interrupt()
    assert entry.status == ExpressionCacheStatus.INTERRUPTED

    entry.mark_delivered()
    assert entry.status == ExpressionCacheStatus.DELIVERED

    entry.evict()
    assert entry.status == ExpressionCacheStatus.EVICTED


def test_create_expression_cache():
    entry = create_expression_entry()

    cache = create_expression_cache(entries=[entry], metadata={"scope": "delivery"})

    assert isinstance(cache, ExpressionCache)
    assert cache.entries == [entry]
    assert cache.metadata == {"scope": "delivery"}
    assert cache.cache_id
    assert cache.created_at
    assert cache.modified_at


def test_cache_remember_creates_latest_entry():
    cache = create_expression_cache()

    entry = cache.remember("hello", source_id="turn-1", metadata={"live": True})

    assert cache.latest() is entry
    assert entry.source_id == "turn-1"
    assert entry.text() == "hello"
    assert entry.metadata == {"live": True}


def test_cache_find_and_evict_entry():
    cache = create_expression_cache()
    entry = cache.remember("hello")

    found = cache.find(entry.entry_id)
    evicted = cache.evict(entry.entry_id)

    assert found is entry
    assert evicted is entry
    assert entry.status == ExpressionCacheStatus.EVICTED


def test_cache_clear_evicts_and_removes_entries():
    cache = create_expression_cache()
    first = cache.remember("one")
    second = cache.remember("two")

    cache.clear()

    assert first.status == ExpressionCacheStatus.EVICTED
    assert second.status == ExpressionCacheStatus.EVICTED
    assert cache.entries == []


def test_cache_as_dict_serializes_entries():
    cache = create_expression_cache(metadata={"scope": "delivery"})
    entry = cache.remember("hello")

    snapshot = cache.as_dict()

    assert snapshot["cache_id"] == cache.cache_id
    assert snapshot["entries"][0]["entry_id"] == entry.entry_id
    assert snapshot["entries"][0]["fragments"][0]["content"] == "hello"
    assert snapshot["metadata"] == {"scope": "delivery"}
