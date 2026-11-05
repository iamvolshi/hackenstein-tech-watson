"""ERIE Docket provenance links.

A Docket link is a reference — it is not the thing referenced:

    Docket -> Evidence ID
    Docket -> Source ID
    Docket -> Parent Docket ID
    Docket -> Derived Output ID
    Docket -> Unresolved Reference

Links make a Docket a traversable provenance node by structure: they project
the Docket's compilation into explicit edges without copying evidence,
inventing claims, or becoming a report. The Docket does not own the referenced
things; it preserves that the relationship existed in that compilation state.

Links carry no timestamps, no confidence, no explanation text, no legal
meaning, no evidence content, and no answer content. Roles are normalized
strings and are empty for now — role semantics are a later OCME.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from erie.docket.models import Docket

__all__ = [
    "DocketLink",
    "DocketLinkKind",
    "docket_links",
]


class DocketLinkKind(StrEnum):
    """What a Docket link points at.

    The architectural vocabulary of a Docket's provenance edges — kinds are
    not implementations.
    """

    MEMBER_EVIDENCE = "member_evidence"
    SOURCE = "source"
    PARENT_DOCKET = "parent_docket"
    DERIVED_OUTPUT = "derived_output"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True)
class DocketLink:
    """A single reference edge from a Docket.

    ``ref_id`` is the referenced identity: an evidence id, a source id, a
    parent Docket id, a derived output id, or an unresolved reference.
    ``role`` is a normalized string, empty by default; role semantics are
    deferred to a later OCME. The link never embeds the referenced thing.

    The kind must be a real :class:`DocketLinkKind` and the role a normalized
    string. An empty ``ref_id`` is permitted at construction so a malformed
    Docket can still be projected for inspection — ref non-emptiness is a
    validation-layer concern (:func:`validate_docket_links`).
    """

    kind: DocketLinkKind
    ref_id: str
    role: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.kind, DocketLinkKind):
            raise ValueError(f"DocketLink.kind is invalid: {self.kind!r}.")
        if not isinstance(self.role, str) or self.role != self.role.strip():
            raise ValueError("DocketLink.role must be a normalized string.")


def docket_links(docket: Docket) -> tuple[DocketLink, ...]:
    """Project a Docket into deterministic provenance links.

    Pure structural projection:

    - one ``MEMBER_EVIDENCE`` link per member evidence id
    - one ``SOURCE`` link per source id
    - one ``PARENT_DOCKET`` link when a parent Docket id exists
    - one ``DERIVED_OUTPUT`` link per derived output id
    - one ``UNRESOLVED`` link per unresolved item

    Ordering is deterministic (the Docket's own reference tuples are ordered),
    there is no mutation, and there is no store access, content access,
    retrieval, or inference.
    """
    links: list[DocketLink] = []
    links.extend(
        DocketLink(DocketLinkKind.MEMBER_EVIDENCE, ref) for ref in docket.member_evidence_ids
    )
    links.extend(DocketLink(DocketLinkKind.SOURCE, ref) for ref in docket.source_ids)
    if docket.parent_docket_id is not None:
        links.append(DocketLink(DocketLinkKind.PARENT_DOCKET, docket.parent_docket_id))
    links.extend(
        DocketLink(DocketLinkKind.DERIVED_OUTPUT, ref) for ref in docket.derived_output_ids
    )
    links.extend(DocketLink(DocketLinkKind.UNRESOLVED, ref) for ref in docket.unresolved)
    return tuple(links)