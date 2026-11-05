"""ERIE-004 — the cognitive scratch pad.

The Scratch Pad is ERIE's temporary cognitive workspace. It exists solely to
support an active investigation:

> Chronos remembers. ERIE investigates. The Scratch Pad thinks.

Each Active Target owns its own pad — the temporary cognitive state of that
investigation. The pad is disposable, editable, and expected to change. It is
not knowledge, not truth, not persistent memory, and never the source of
truth: identity, evidence, relationships, events, and persistent conclusions
belong in Chronos. Nothing moves directly from speculation into persistent
knowledge; everything must pass deterministic validation (verified entries
are candidates, never knowledge).

Entry lifecycle: observation -> evaluated -> discarded, or verified. When a
target resolves, its pad is discarded, archived, or summarized into
provenance — the pad is never treated as memory.

When semantic reasoning becomes necessary, the pad joins the Piggyback Seed:
the semantic engine receives the current working state and joins an existing
investigation rather than starting a new one.
"""

from __future__ import annotations

from erie.target.exceptions import TargetCompositionError
from erie.target.identity import (
    canonical_pad_id,
    canonical_scratch_entry_id,
)
from erie.target.models import (
    ActiveTarget,
    ScratchEntryKind,
    ScratchEntryStatus,
    ScratchPad,
    ScratchPadEntry,
)
from erie.target.targets import _rebuild_target

__all__ = [
    "ScratchEntryKind",
    "ScratchEntryStatus",
    "ScratchPad",
    "ScratchPadEntry",
    "active_entries",
    "discard_entry",
    "discard_pad",
    "mark_evaluated",
    "scratch_note",
    "verify_entry",
]


def empty_pad(target_id: str, *, schema_version: int = 1) -> ScratchPad:
    """The empty scratch pad owned by a target."""
    return ScratchPad(
        pad_id=canonical_pad_id(target_id, schema_version=schema_version),
        target_id=target_id,
        entries=(),
    )


def _find_entry(pad: ScratchPad, entry_id: str) -> ScratchPadEntry:
    for entry in pad.entries:
        if entry.entry_id == entry_id:
            return entry
    raise TargetCompositionError(
        f"Scratch entry {entry_id!r} not found in pad."
    )


def _replace_entries(
    target: ActiveTarget, entries: tuple[ScratchPadEntry, ...]
) -> ActiveTarget:
    pad = target.scratch_pad
    if pad is None:
        pad = empty_pad(target.target_id)
    new_pad = ScratchPad(
        pad_id=pad.pad_id,
        target_id=pad.target_id,
        entries=entries,
        schema_version=pad.schema_version,
    )
    return _rebuild_target(target, scratch_pad=new_pad)


def scratch_note(
    target: ActiveTarget,
    kind: ScratchEntryKind,
    content: str,
    *,
    provenance: str = "",
    schema_version: int = 1,
) -> ActiveTarget:
    """Add a working note to the target's scratch pad (immutable).

    Identical observations collapse into one entry — the pad never
    duplicates. The entry starts ``current`` and is expected to change.
    """
    if target is None:
        raise TargetCompositionError("Cannot note on None.")
    if kind not in ScratchEntryKind:
        raise TargetCompositionError(f"Unknown scratch entry kind {kind!r}.")
    if not content or not str(content).strip():
        raise TargetCompositionError("Scratch entry content is required.")

    pad = target.scratch_pad
    if pad is None:
        pad = empty_pad(target.target_id, schema_version=schema_version)

    entry = ScratchPadEntry(
        entry_id=canonical_scratch_entry_id(
            target.target_id,
            len(pad.entries),
            kind,
            content,
            schema_version=schema_version,
        ),
        target_id=target.target_id,
        kind=kind,
        content=content,
        status=ScratchEntryStatus.CURRENT,
        provenance=provenance,
    )
    for existing in pad.entries:
        if (
            existing.kind == kind
            and existing.content == content
            and existing.status == entry.status
            and existing.provenance == provenance
        ):
            return target  # identical observation already present
    return _replace_entries(target, pad.entries + (entry,))


def _transition(
    target: ActiveTarget,
    entry_id: str,
    status: ScratchEntryStatus,
) -> ActiveTarget:
    pad = target.scratch_pad
    if pad is None:
        raise TargetCompositionError(
            f"Scratch entry {entry_id!r} not found in pad."
        )
    entry = _find_entry(pad, entry_id)
    if entry.status in (ScratchEntryStatus.DISCARDED, ScratchEntryStatus.VERIFIED):
        raise TargetCompositionError(
            f"Scratch entry {entry_id!r} is terminal ({entry.status.value}) "
            f"and may not change."
        )
    if entry.status == status:
        return target

    new_entry = ScratchPadEntry(
        entry_id=entry.entry_id,
        target_id=entry.target_id,
        kind=entry.kind,
        content=entry.content,
        status=status,
        provenance=entry.provenance,
        schema_version=entry.schema_version,
    )
    new_entries = tuple(
        new_entry if existing.entry_id == entry_id else existing
        for existing in pad.entries
    )
    return _replace_entries(target, new_entries)


def mark_evaluated(
    target: ActiveTarget,
    entry_id: str,
) -> ActiveTarget:
    """Mark an entry evaluated (immutable)."""
    return _transition(target, entry_id, ScratchEntryStatus.EVALUATED)


def discard_entry(
    target: ActiveTarget,
    entry_id: str,
) -> ActiveTarget:
    """Discard an entry: the failed reasoning path leaves cognition.

    The entry is preserved in the pad history for traceability but is no
    longer part of active consideration.
    """
    return _transition(target, entry_id, ScratchEntryStatus.DISCARDED)


def verify_entry(
    target: ActiveTarget,
    entry_id: str,
) -> ActiveTarget:
    """Verify an entry: a validated outcome candidate.

    Verification marks the entry as having passed deterministic validation —
    it is a candidate for knowledge, never knowledge itself. Chronos never
    consumes scratch entries directly; only validated outcomes become
    knowledge, through an explicit external promotion.
    """
    return _transition(target, entry_id, ScratchEntryStatus.VERIFIED)


def active_entries(target: ActiveTarget) -> tuple[ScratchPadEntry, ...]:
    """Entries currently under consideration, in pad order.

    Discarded and verified entries are not part of active cognition.
    """
    if target is None:
        raise TargetCompositionError("Cannot read the pad of None.")
    pad = target.scratch_pad
    if pad is None:
        return ()
    return tuple(
        entry
        for entry in pad.entries
        if entry.status in (ScratchEntryStatus.CURRENT, ScratchEntryStatus.EVALUATED)
    )


def discard_pad(target: ActiveTarget) -> ActiveTarget:
    """Discard the entire pad (used when a target resolves).

    Every entry is marked discarded; the pad history is preserved for
    debugging or provenance summarization — it is never treated as memory.
    """
    if target is None:
        raise TargetCompositionError("Cannot discard the pad of None.")
    pad = target.scratch_pad
    if pad is None or not pad.entries:
        return target
    result = target
    for entry in pad.entries:
        if entry.status not in (
            ScratchEntryStatus.DISCARDED,
            ScratchEntryStatus.VERIFIED,
        ):
            result = discard_entry(result, entry.entry_id)
    return result
