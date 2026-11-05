"""Tests for chronos noun discovery — extraction, classification, sync, registry."""

from __future__ import annotations

import pytest

from erie.chronos import (
    activate_world,
    canonical_concept_id,
    canonical_object_id,
    create_world,
    derive_noun_registry,
    discover_nouns,
    get_object,
    lookup_noun,
    nouns,
    seal_world,
    sync_nouns,
)
from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosStateError,
)
from erie.chronos.models import ObjectSyncState
from erie.chronos.nouns import NounCandidate, classify_concept

CONTENT = (
    "Acme Corporation operates the Enterprise Portal. "
    "The employee handbook requires compliance training. "
    '"Vendor Agreement #482" covers the Enterprise Portal. '
    "The bakery on Main Street bakes bread."
)


def _active_world():
    return activate_world(create_world("acme"))


def _object_id_for(world, key: str) -> str:
    for obj in world.objects:
        if obj.object_key == key:
            return obj.object_id
    raise AssertionError(f"Object {key!r} not found in world.")


class TestDiscovery:
    def test_quoted_phrases_discovered(self) -> None:
        candidates = discover_nouns('Refer to "Vendor Agreement #482".')
        names = {c.canonical_name for c in candidates}
        assert "vendor agreement #482" in names

    def test_capitalized_sequences_discovered(self) -> None:
        candidates = discover_nouns("Acme Corporation runs the portal.")
        names = {c.canonical_name for c in candidates}
        assert "acme corporation" in names

    def test_single_capitalized_word_discovered(self) -> None:
        candidates = discover_nouns("Then Alice manages the Bakery.")
        names = {c.canonical_name for c in candidates}
        assert "alice" in names
        assert "bakery" in names

    def test_sentence_initial_words_skipped(self) -> None:
        candidates = discover_nouns("The Bakery is open. This policy applies.")
        names = {c.canonical_name for c in candidates}
        assert "the" not in names
        assert "this" not in names
        assert "bakery" in names
        assert "policy" not in names  # lowercase, not capitalized

    def test_capitalized_at_sentence_start_skipped(self) -> None:
        candidates = discover_nouns("Acme Corporation runs the portal.")
        names = {c.canonical_name for c in candidates}
        assert "acme" not in names  # sentence-initial single word
        assert "acme corporation" in names

    def test_stopwords_skipped(self) -> None:
        candidates = discover_nouns("We are the Bakery.")
        names = {c.canonical_name for c in candidates}
        assert "we" not in names
        assert "are" not in names
        assert "bakery" in names

    def test_numeric_only_skipped(self) -> None:
        candidates = discover_nouns("In 2024 the Bakery opened.")
        names = {c.canonical_name for c in candidates}
        assert not any(name.isdigit() for name in names)

    def test_occurrence_counts(self) -> None:
        candidates = discover_nouns(CONTENT)
        by_name = {c.canonical_name: c for c in candidates}
        assert by_name["enterprise portal"].occurrence_count == 2
        assert by_name["acme corporation"].occurrence_count == 1
        assert by_name["vendor agreement #482"].occurrence_count == 1

    def test_occurrence_counts_word_boundary(self) -> None:
        # "alphacentauri" contains "alpha" as a substring — word-boundary
        # matching must not inflate the count for the standalone word.
        candidates = discover_nouns("Alpha in alphacentauri and Alpha")
        by_name = {c.canonical_name: c for c in candidates}
        assert by_name["alpha"].occurrence_count == 2

    def test_occurrence_counts_phrase_boundaries(self) -> None:
        # Phrase edges delimit on non-word characters only: whitespace and
        # punctuation count as boundaries, an embedded word character does not
        # ("acme corp" is not inside "acme corporations").
        candidates = discover_nouns("Acme Corp and Acme  Corp, but not acme corporations")
        by_name = {c.canonical_name: c for c in candidates}
        assert by_name["acme corp"].occurrence_count == 2

    def test_occurrence_counts_collapsed_whitespace(self) -> None:
        # Multi-space source text normalizes into the canonical key, so the
        # count must not silently drop to zero.
        candidates = discover_nouns("Acme  Corp filed it")
        by_name = {c.canonical_name: c for c in candidates}
        assert by_name["acme corp"].occurrence_count == 1

    def test_quoted_phrase_with_punctuation_is_counted(self) -> None:
        candidates = discover_nouns('The "Corp." document exists')
        by_name = {c.canonical_name: c for c in candidates}
        assert by_name["corp."].occurrence_count == 1

    def test_quoted_punctuation_only_phrase_is_counted(self) -> None:
        candidates = discover_nouns('He said "!!!" loudly')
        by_name = {c.canonical_name: c for c in candidates}
        assert by_name["!!!"].occurrence_count == 1

    def test_deduplicated(self) -> None:
        candidates = discover_nouns("Alice and Alice met at the Bakery.")
        alices = [c for c in candidates if c.canonical_name == "alice"]
        assert len(alices) == 1

    def test_deterministic(self) -> None:
        assert discover_nouns(CONTENT) == discover_nouns(CONTENT)

    def test_ordered_by_canonical_name(self) -> None:
        candidates = discover_nouns(CONTENT)
        names = [c.canonical_name for c in candidates]
        assert names == sorted(names)

    def test_display_name_preserves_casing(self) -> None:
        candidates = discover_nouns("Acme Corporation runs it.")
        acme = next(c for c in candidates if c.canonical_name == "acme corporation")
        assert acme.display_name == "Acme Corporation"

    def test_empty_content(self) -> None:
        assert discover_nouns("") == ()
        assert discover_nouns("   ") == ()

    def test_none_content(self) -> None:
        with pytest.raises(ChronosCompositionError, match="Content"):
            discover_nouns(None)

    def test_candidates_classified(self) -> None:
        candidates = discover_nouns(CONTENT)
        by_name = {c.canonical_name: c for c in candidates}
        assert by_name["acme corporation"].concept_id == canonical_concept_id(
            "organization"
        )
        assert by_name["enterprise portal"].concept_id == canonical_concept_id("system")
        assert by_name["vendor agreement #482"].concept_id == canonical_concept_id(
            "asset"
        )

    def test_some_candidates_unclassified(self) -> None:
        candidates = discover_nouns(CONTENT)
        by_name = {c.canonical_name: c for c in candidates}
        assert by_name["street"].concept_id == ""
        assert by_name["vendor"].concept_id == ""


class TestClassifyConcept:
    def test_keyword_rules(self) -> None:
        assert classify_concept("Privacy Policy") == canonical_concept_id("policy")
        assert classify_concept("Enterprise Portal") == canonical_concept_id("system")
        assert classify_concept("Vendor Agreement") == canonical_concept_id("asset")
        assert classify_concept("Employee Handbook") == canonical_concept_id("policy")
        assert classify_concept("Incident Report") == canonical_concept_id("artifact")
        assert classify_concept("CEO") == canonical_concept_id("person")
        assert classify_concept("Acme Corporation") == canonical_concept_id("organization")
        assert classify_concept("Regional Warehouse") == canonical_concept_id("place")
        assert classify_concept("Data Archive") == canonical_concept_id("collection")
        assert classify_concept("Compliance Training") == canonical_concept_id("policy")
        assert classify_concept("Security Incident") == canonical_concept_id("event")
        assert classify_concept("Delivery Service") == canonical_concept_id("service")
        assert classify_concept("Billing Process") == canonical_concept_id("process")
        assert classify_concept("Data Platform") == canonical_concept_id("system")

    def test_unclassified(self) -> None:
        assert classify_concept("Bread") == ""
        assert classify_concept("Quokka") == ""

    def test_deterministic(self) -> None:
        assert classify_concept("Acme Corporation") == classify_concept("acme corporation")

    def test_empty(self) -> None:
        assert classify_concept("") == ""
        assert classify_concept(None) == ""


class TestSyncNouns:
    def test_initial_sync_admits_nouns(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns(CONTENT))
        portal = get_object(world, _object_id_for(world, "enterprise portal"))
        assert portal is not None
        assert portal.maturity == 1
        assert portal.occurrence_count == 2
        assert portal.sync_state == ObjectSyncState.CLEAN
        assert portal.display_name == "Enterprise Portal"
        assert portal.concept == canonical_concept_id("system")
        assert portal.version == 1
        assert validate_world_ok(world)

    def test_initial_sync_classifies(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns(CONTENT))
        acme = get_object(world, _object_id_for(world, "acme corporation"))
        assert acme.concept == canonical_concept_id("organization")
        agreement = get_object(world, _object_id_for(world, "vendor agreement #482"))
        assert agreement.concept == canonical_concept_id("asset")

    def test_repeated_sync_is_noop(self) -> None:
        candidates = discover_nouns(CONTENT)
        first = sync_nouns(_active_world(), candidates)
        second = sync_nouns(first, candidates)
        assert second == first
        assert second.summary.total_objects == first.summary.total_objects

    def test_incremental_sync_adds_new_nouns(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns("Acme Corporation."))
        world = sync_nouns(world, discover_nouns("The Acme Policy is here."))
        policy = get_object(world, _object_id_for(world, "acme policy"))
        assert policy is not None
        assert policy.concept == canonical_concept_id("policy")

    def test_counts_update_without_new_objects(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns("Acme Corporation."))
        acme_id = _object_id_for(world, "acme corporation")
        before = get_object(world, acme_id)
        world = sync_nouns(
            world, discover_nouns("Acme Corporation and Acme Corporation again.")
        )
        after = get_object(world, acme_id)
        assert after.occurrence_count == 2
        # The repeated sync also discovers the mid-sentence nouns "acme" and
        # "corporation" — the corporation noun itself is never recreated.
        assert world.summary.total_objects == 3
        assert before.occurrence_count < after.occurrence_count
        assert after.version == 1

    def test_identity_stable_across_syncs(self) -> None:
        first = sync_nouns(_active_world(), discover_nouns("Acme Corporation."))
        second = sync_nouns(first, discover_nouns("Acme Corporation."))
        assert first.objects[0].object_id == second.objects[0].object_id

    def test_no_duplicates(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns(CONTENT))
        keys = [obj.object_key for obj in world.objects]
        assert len(keys) == len(set(keys))

    def test_counting_does_not_bump_version(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns("Acme Corporation."))
        acme_id = _object_id_for(world, "acme corporation")
        world = sync_nouns(
            world, discover_nouns("Acme Corporation and Acme Corporation again.")
        )
        after = get_object(world, acme_id)
        assert after.version == 1

    def test_rejects_unknown_concept_candidate(self) -> None:
        candidate = NounCandidate(
            canonical_name="acme", concept_id="concept_missing", occurrence_count=1
        )
        with pytest.raises(ChronosCompositionError, match="canonical ontology concept"):
            sync_nouns(_active_world(), [candidate])

    def test_rejects_empty_name_candidate(self) -> None:
        with pytest.raises(ValueError, match="canonical_name"):
            NounCandidate(canonical_name="", occurrence_count=1)

    def test_rejects_zero_count_candidate(self) -> None:
        with pytest.raises(ValueError, match=">= 1"):
            NounCandidate(canonical_name="acme", occurrence_count=0)

    def test_none_candidates_is_noop(self) -> None:
        world = _active_world()
        assert sync_nouns(world, None) is world

    def test_sealed_world_rejects_sync(self) -> None:
        world = seal_world(_active_world())
        with pytest.raises(ChronosStateError, match="does not permit"):
            sync_nouns(world, discover_nouns("Acme Corporation."))

    def test_candidate_dedupe_sums_counts(self) -> None:
        candidates = (
            NounCandidate(canonical_name="acme", occurrence_count=1),
            NounCandidate(canonical_name="acme", occurrence_count=2),
        )
        world = sync_nouns(_active_world(), candidates)
        acme = get_object(world, _object_id_for(world, "acme"))
        assert acme.occurrence_count == 3


def validate_world_ok(world) -> bool:
    from erie.chronos import validate

    return validate(world).valid


class TestNounRegistry:
    def test_derive_sorted_and_summarized(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns(CONTENT))
        registry = derive_noun_registry(world)
        assert registry.summary.total_nouns == world.summary.total_objects
        assert registry.summary.total_occurrences >= registry.summary.total_nouns
        names = [entry.canonical_name for entry in nouns(registry)]
        assert names == sorted(names)
        assert registry.summary.classified_nouns + registry.summary.unclassified_nouns == (
            registry.summary.total_nouns
        )

    def test_summary_classification_and_maturity(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns(CONTENT))
        registry = derive_noun_registry(world)
        assert registry.summary.classified_nouns >= 3
        assert registry.summary.maturity_distribution == (
            (1, registry.summary.total_nouns),
        )
        concept_ids = {cid for cid, _count in registry.summary.concept_distribution}
        assert canonical_concept_id("organization") in concept_ids
        assert canonical_concept_id("system") in concept_ids

    def test_lookup_by_canonical_name(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns(CONTENT))
        registry = derive_noun_registry(world)
        acme = lookup_noun(registry, "acme corporation")
        assert acme is not None
        assert acme.concept_id == canonical_concept_id("organization")
        assert acme.maturity == 1
        assert acme.occurrence_count == 1
        assert len(acme.checksum) == 64

    def test_lookup_by_identity(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns("Acme Corporation."))
        registry = derive_noun_registry(world)
        acme = lookup_noun(registry, "acme corporation")
        assert lookup_noun(registry, acme.noun_id) == acme

    def test_lookup_absence_is_deterministic(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns("Acme Corporation."))
        registry = derive_noun_registry(world)
        assert lookup_noun(registry, "unicorn") is None
        assert lookup_noun(registry, "") is None
        assert lookup_noun(registry, None) is None  # type: ignore[arg-type]

    def test_registry_id_canonical(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns("Acme Corporation."))
        registry = derive_noun_registry(world)
        assert registry.registry_id.startswith("registry_")
        assert derive_noun_registry(world).registry_id == registry.registry_id

    def test_answers_does_organization_know(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns(CONTENT))
        registry = derive_noun_registry(world)
        assert lookup_noun(registry, "main street") is not None
        assert lookup_noun(registry, "bread") is None
        assert lookup_noun(registry, "overseas_competitor") is None

    def test_deterministic(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns(CONTENT))
        assert derive_noun_registry(world) == derive_noun_registry(world)

    def test_sync_state_recorded(self) -> None:
        world = sync_nouns(_active_world(), discover_nouns("Acme Corporation."))
        registry = derive_noun_registry(world)
        acme = lookup_noun(registry, "acme corporation")
        assert acme.sync_state == ObjectSyncState.CLEAN


def test_noun_object_id_scoped_to_world() -> None:
    world_a = sync_nouns(activate_world(create_world("acme")), discover_nouns("The Bakery is open."))
    world_b = sync_nouns(
        activate_world(create_world("globex")), discover_nouns("The Bakery is open.")
    )
    assert canonical_object_id(world_a.world_id, "bakery") == world_a.objects[0].object_id
    assert canonical_object_id(world_b.world_id, "bakery") == world_b.objects[0].object_id
    assert world_a.objects[0].object_id != world_b.objects[0].object_id
