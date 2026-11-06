"""The Sherlock KID seam — bind Sherlock evidence to the K-record.

Sherlock used to carry ERIE / observer evidence ids only: a case
bundle item's ``id`` is the observer's event id, and a Curator fact
carries only a content hash. Neither is a KID. The K-record is
KATIE's world — every turn there has a KID, a KATIE event id, a
day, a tick, and a k_start — and that is how you prove what was
believed, when, and why.

This module is the seam that binds the two, and it is a seam, not
a table. Nothing here is hard-coded: no baked-in ids, no mapping
file, no hand-written list of evidence -> KID pairs. Every binding
is resolved at runtime, from the live record, in one of two ways:

1. **Live binding (the normal path).** The pipeline runs the loop
   first (``loop.run`` registers the user turn in KATIE and hands
   back its record), then passes that record's KID, event id,
   day, tick and k_start into ``SherlockCase.append``. The binding
   comes from the record that was just written, in this run.
2. **Reconciliation (legacy bundles).** A bundle written before
   this seam has evidence with no KID. ``reconcile_case`` re-reads
   the K-record at runtime and matches each unbound item by what
   the two records actually share — the exact message text, the
   channel the endpoint maps to, and the sender — and fills the
   KID fields in. An item that matches nothing stays unbound
   (``kid`` stays ``None``); it is never given an invented KID.

Matching is deliberately strict: exact text, same channel, and
same sender when a sender is known. A KATIE turn's content is
the observed text verbatim, so an exact match is the right key;
a fuzzy match would be a guess, and the record never guesses.
Where two KATIE turns carry the same text in the same channel,
the latest one wins — the record's newest reading of that text.
"""
from __future__ import annotations

from typing import Any

from .pipeline import channel_id_for


def resolve_kid(katie, *, text: str, endpoint: str,
                sender: str = "") -> dict[str, Any] | None:
    """Resolve one observed message to its KATIE turn, at runtime.

    ``katie`` is a ``KatieKernel`` (or anything with ``turns()``
    returning records with ``content`` / ``channel_id`` /
    ``author_name`` / ``kid`` / ``event_id`` / ``day`` / ``tick`` /
    ``k_start``). Returns the binding, or None when no turn in the
    record matches this message. Nothing is invented: no match,
    no binding.
    """
    channel_id = channel_id_for(endpoint)
    candidates = [
        turn for turn in katie.turns(channel_id)
        if turn.content == text
        and (not sender or turn.author_name == sender)
    ]
    if not candidates:
        return None
    turn = candidates[-1]
    return {
        "kid": turn.kid,
        "katie_event_id": turn.event_id,
        "day": turn.day,
        "tick": turn.tick,
        "k_start": turn.k_start,
        "channel_id": turn.channel_id,
    }


def bind_evidence(item: dict, binding: dict[str, Any] | None) -> dict:
    """Return a copy of a Sherlock evidence item with its KID binding.

    The legacy ``id`` (the observer's event id) is kept exactly as
    it is — the binding is added alongside it, never instead of it.
    ``binding`` None leaves the item unbound (``kid`` None).
    """
    bound = dict(item)
    if binding is None:
        bound["kid"] = None
        bound["katie_event_id"] = None
        return bound
    bound["kid"] = binding["kid"]
    bound["katie_event_id"] = binding["katie_event_id"]
    bound["day"] = binding["day"]
    bound["tick"] = binding["tick"]
    bound["k_start"] = binding["k_start"]
    return bound


def reconcile_case(case, katie) -> dict[str, int]:
    """Fill KID bindings into a Sherlock case bundle, at runtime.

    ``case`` is a ``SherlockCase``; ``katie`` is a ``KatieKernel``.
    Every evidence item with no ``kid`` yet is resolved through
    ``resolve_kid`` against the live K-record and, when a match
    is found, written back with its binding. Items that match
    nothing stay unbound. Returns counts: bound, still unbound,
    and already bound (left alone).
    """
    bundle = case.read_all()
    bound = unbound = already = 0
    changed = False
    for stored_case in bundle.get("cases", {}).values():
        endpoint = stored_case.get("endpoint", "")
        for item in stored_case.get("evidence", []):
            if item.get("kid"):
                already += 1
                continue
            binding = resolve_kid(
                katie, text=item.get("text", ""),
                endpoint=endpoint, sender=item.get("sender", ""),
            )
            if binding is None:
                unbound += 1
                continue
            item.update(bind_evidence(item, binding))
            bound += 1
            changed = True
    if changed:
        case._write(bundle)
    return {"bound": bound, "unbound": unbound, "already_bound": already}
