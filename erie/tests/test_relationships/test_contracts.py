"""Tests for relationship-domain contracts and storage helpers.

Covers the abstract engine-only interfaces and the pure helper functions
that operate against :class:`IRelationshipStore`.
"""

from __future__ import annotations

from abc import ABC

import pytest

from erie.relationships.contracts import (
    IRelationshipStore,
    RelationshipIdentityProvider,
    RelationshipRepository,
    RelationshipValidator,
    dedup_canonical_relationship,
    find_canonical_relationship,
    get_relationship_by_id,
    insert_canonical_relationship,
    insert_relationship,
    is_canonical_id,
    is_relationship_id,
    resolve_canonical_relationship,
    upsert_relationship,
)
from erie.relationships.exceptions import (
    RelationshipConflictError,
    RelationshipIdentityError,
    RelationshipNotFoundError,
)
from erie.relationships.identity import (
    relationship_id,
)
from erie.relationships.lifecycle import (
    canonicalize_relationship,
    create_relationship,
)
from erie.relationships.models import (
    CanonicalRelationship,
    EndpointRef,
    Relationship,
    RelationshipDirection,
    RelationshipIdentity,
)

SRC = EndpointRef("entity", "e1")
TGT = EndpointRef("claim", "c1")


class _FakeStore:
    """Minimal in-memory store satisfying IRelationshipStore (runtime_checkable)."""

    def __init__(self) -> None:
        self._rels: dict[str, Relationship] = {}
        self._cans: dict[str, CanonicalRelationship] = {}

    def get_relationship_by_id(self, rid: str) -> Relationship | None:
        return self._rels.get(rid)

    def upsert_relationship(self, rel: Relationship) -> Relationship:
        self._rels[rel.relationship_id] = rel
        return rel

    def get_canonical_relationship_by_id(self, cid: str) -> CanonicalRelationship | None:
        return self._cans.get(cid)

    def upsert_canonical_relationship(
        self, canonical: CanonicalRelationship
    ) -> CanonicalRelationship:
        self._cans[canonical.canonical_id] = canonical
        return canonical

    def list_canonical_relationships(
        self,
        *,
        source: EndpointRef | None = None,
        target: EndpointRef | None = None,
        rel_type: str | None = None,
        direction: RelationshipDirection | None = None,
        exact_duplicate_of: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[CanonicalRelationship, ...]:
        results = list(self._cans.values())
        if exact_duplicate_of is not None:
            results = [c for c in results if c.exact_duplicate_of == exact_duplicate_of]
        if limit is not None:
            results = results[offset:offset + limit]
        return tuple(results)


class TestIsRelationshipId:
    def test_valid(self) -> None:
        assert is_relationship_id("rel_abc123")

    def test_canonical_not_rel(self) -> None:
        assert is_relationship_id("canonical_rel_abc123") is False

    def test_none(self) -> None:
        assert is_relationship_id(None) is False

    def test_empty(self) -> None:
        assert is_relationship_id("") is False


class TestIsCanonicalId:
    def test_valid(self) -> None:
        assert is_canonical_id("canonical_rel_abc123")

    def test_rel_not_canonical(self) -> None:
        assert is_canonical_id("rel_abc123") is False

    def test_none(self) -> None:
        assert is_canonical_id(None) is False


class TestIRelationshipStore:
    def test_protocol_is_runtime_checkable(self) -> None:
        store = _FakeStore()
        assert isinstance(store, IRelationshipStore)

    def test_partial_impl_not_protocol(self) -> None:
        class Partial:
            pass

        assert not isinstance(Partial(), IRelationshipStore)


class TestRelationshipIdentityProvider:
    def test_is_abstract(self) -> None:
        assert issubclass(RelationshipIdentityProvider, ABC)
        with pytest.raises(TypeError):
            RelationshipIdentityProvider()  # type: ignore[abstract]

    def test_subclass_implements(self) -> None:
        class FakeProvider(RelationshipIdentityProvider):
            def relationship_id(
                self,
                s: EndpointRef,
                t: EndpointRef,
                rt: str,
                d: RelationshipDirection,
            ) -> str:
                return "rel_x"

            def canonical_id(
                self,
                s: EndpointRef,
                t: EndpointRef,
                rt: str,
                d: RelationshipDirection,
            ) -> str:
                return "canonical_rel_x"

            def identity(
                self,
                s: EndpointRef,
                t: EndpointRef,
                rt: str,
                d: RelationshipDirection,
            ) -> RelationshipIdentity:
                return RelationshipIdentity(
                    relationship_id="rel_x", canonical_id="canonical_rel_x",
                    type=rt, direction=d, source_ref=s, target_ref=t,
                )

        assert isinstance(FakeProvider(), RelationshipIdentityProvider)


class TestRelationshipValidator:
    def test_is_abstract(self) -> None:
        assert issubclass(RelationshipValidator, ABC)
        with pytest.raises(TypeError):
            RelationshipValidator()  # type: ignore[abstract]


class TestRelationshipRepository:
    def test_is_abstract(self) -> None:
        assert issubclass(RelationshipRepository, ABC)
        with pytest.raises(TypeError):
            RelationshipRepository()  # type: ignore[abstract]


class TestStoreHelpers:
    def _store_with_rel(self) -> tuple[_FakeStore, Relationship]:
        store = _FakeStore()
        rel = create_relationship(SRC, TGT, "supports")
        store.upsert_relationship(rel)
        return store, rel

    def test_get_by_id_valid(self) -> None:
        store, rel = self._store_with_rel()
        fetched = get_relationship_by_id(store, rel.relationship_id)
        assert fetched is rel

    def test_get_by_id_invalid_prefix_raises(self) -> None:
        store = _FakeStore()
        with pytest.raises(RelationshipIdentityError):
            get_relationship_by_id(store, "canonical_rel_x")

    def test_get_by_id_not_found(self) -> None:
        store = _FakeStore()
        rid = relationship_id(SRC, TGT, "supports", RelationshipDirection.FORWARD)
        assert get_relationship_by_id(store, rid) is None

    def test_insert_relationship_new(self) -> None:
        store = _FakeStore()
        rel = create_relationship(SRC, TGT, "supports")
        result = insert_relationship(store, rel)
        assert result is rel
        assert store.get_relationship_by_id(rel.relationship_id) is rel

    def test_insert_relationship_conflict(self) -> None:
        store, rel = self._store_with_rel()
        with pytest.raises(RelationshipConflictError):
            insert_relationship(store, rel)

    def test_upsert_relationship(self) -> None:
        store = _FakeStore()
        rel = create_relationship(SRC, TGT, "supports")
        upsert_relationship(store, rel)
        assert get_relationship_by_id(store, rel.relationship_id) is rel

    def test_find_canonical_relationship(self) -> None:
        store = _FakeStore()
        rel = create_relationship(SRC, TGT, "supports")
        can = canonicalize_relationship(rel)
        store.upsert_canonical_relationship(can)
        found = find_canonical_relationship(store, SRC, TGT, "supports", RelationshipDirection.FORWARD)
        assert found is can

    def test_find_canonical_not_found(self) -> None:
        store = _FakeStore()
        assert find_canonical_relationship(
            store, SRC, TGT, "supports", RelationshipDirection.FORWARD
        ) is None

    def test_insert_canonical_new(self) -> None:
        store = _FakeStore()
        rel = create_relationship(SRC, TGT, "supports")
        can = canonicalize_relationship(rel)
        result = insert_canonical_relationship(store, can)
        assert result is can

    def test_insert_canonical_conflict(self) -> None:
        store = _FakeStore()
        rel = create_relationship(SRC, TGT, "supports")
        can = canonicalize_relationship(rel)
        store.upsert_canonical_relationship(can)
        with pytest.raises(RelationshipConflictError):
            insert_canonical_relationship(store, can)

    def test_dedup_returns_canonical_when_new(self) -> None:
        store = _FakeStore()
        rel = create_relationship(SRC, TGT, "supports")
        can = canonicalize_relationship(rel)
        result = dedup_canonical_relationship(store, can)
        assert result is can

    def test_dedup_returns_none_when_duplicate(self) -> None:
        store = _FakeStore()
        rel = create_relationship(SRC, TGT, "supports")
        can = canonicalize_relationship(rel)
        store.upsert_canonical_relationship(can)
        assert dedup_canonical_relationship(store, can) is None

    def test_resolve_canonical_found(self) -> None:
        store = _FakeStore()
        rel = create_relationship(SRC, TGT, "supports")
        can = canonicalize_relationship(rel)
        store.upsert_relationship(rel)
        store.upsert_canonical_relationship(can)
        resolved = resolve_canonical_relationship(store, rel.relationship_id)
        assert resolved is can

    def test_resolve_canonical_rel_not_found(self) -> None:
        store = _FakeStore()
        rid = relationship_id(SRC, TGT, "supports", RelationshipDirection.FORWARD)
        with pytest.raises(RelationshipNotFoundError):
            resolve_canonical_relationship(store, rid)

    def test_resolve_canonical_canonical_missing(self) -> None:
        store = _FakeStore()
        rel = create_relationship(SRC, TGT, "supports")
        store.upsert_relationship(rel)
        with pytest.raises(RelationshipNotFoundError):
            resolve_canonical_relationship(store, rel.relationship_id)
