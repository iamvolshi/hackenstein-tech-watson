"""The persona plate — who can answer, and who cannot yet.

Plain words: the reply in the interface comes as an ARCHE
cartridge persona, and the interface shows which one is
running (Darren's ruling 3). This module is driven by the
cartridge folder, not by a table of seats: the plate is
whatever the engine registry offers right now, and the
registry is whatever is in ``cartridges/cartridges.json``
at boot. Put a cartridge entry in the folder, restart,
and it is on the plate. Take it out, and it is gone.

The same record sits underneath every persona. Switching
personas never moves the record — knowledge belongs to the
user's record, never to the persona. A persona is a voice,
not an owner.

Caveman and Psyrene have no cartridge file, so they are
not on the plate at all — no hard-coded "not available"
seat claiming a cartridge exists. The one exception to
"no hard-coded ids" is the default voice below: "scribe"
answers through the "brunel" cartridge, and only when
brunel is actually in the live registry. If brunel is
taken out of the folder, scribe is gone too, and that
is shown plainly, never faked.
"""
from __future__ import annotations

# The default voice, and the cartridge it answers through.
# This is the ONLY cartridge id hard-coded in Scribe's own
# code, and it is checked against the live registry every
# time — never assumed to be there.
DEFAULT_VOICE_ID = "scribe"
DEFAULT_CARTRIDGE_ID = "brunel"

_BUILD_YOUR_OWN = {
    "id": "build_your_own",
    "name": "Build your own",
    "cartridge": None,
    "status": "coming_later",
    "reason": (
        "A seat for building your own persona later — a socket "
        "kept open, not a builder yet. It is not a persona and "
        "cannot answer."
    ),
}


def _cartridge_names(engine) -> dict[str, str]:
    """Display names per cartridge id, from the live engine if it has them."""
    names = getattr(engine, "cartridge_names", None)
    if callable(names):
        return dict(names())
    return {}


def plate(engine) -> list[dict]:
    """The persona plate, driven by what the folder/engine offers.

    ``engine`` is an ``ArcheeEngine`` (anything with
    ``cartridges()``). One row per active cartridge in the
    live registry, plus the default "scribe" voice first
    when its cartridge is registered, plus the
    "build your own" socket last. Cartridges with no file
    simply have no row. Returns fresh dicts: id, name,
    cartridge, status, reason.
    """
    registered = tuple(engine.cartridges())
    names = _cartridge_names(engine)
    out: list[dict] = []
    if DEFAULT_CARTRIDGE_ID in registered:
        out.append(
            {
                "id": DEFAULT_VOICE_ID,
                "name": "Scribe",
                "cartridge": DEFAULT_CARTRIDGE_ID,
                "status": "available",
                "reason": (
                    "The default Scribe voice, answering through "
                    "the Brunel cartridge."
                ),
            }
        )
    for cartridge_id in registered:
        out.append(
            {
                "id": cartridge_id,
                "name": names.get(cartridge_id) or cartridge_id.title(),
                "cartridge": cartridge_id,
                "status": "available",
                "reason": (
                    f"The {names.get(cartridge_id) or cartridge_id} "
                    "cartridge, answering as itself."
                ),
            }
        )
    out.append(dict(_BUILD_YOUR_OWN))
    return out


def resolve_persona(engine, persona_id: str) -> str:
    """The cartridge id for a persona, or a plain refusal.

    Raises ValueError for an unknown persona, for the
    build-your-own socket (it cannot answer yet), and for
    the default voice when its cartridge is not in the
    live registry — with the reason in plain words, so the
    interface can show it instead of faking a reply.
    """
    registered = tuple(engine.cartridges())
    if persona_id == DEFAULT_VOICE_ID:
        if DEFAULT_CARTRIDGE_ID not in registered:
            raise ValueError(
                f"persona {persona_id!r} is not available: cartridge "
                f"{DEFAULT_CARTRIDGE_ID!r} is not registered in ARCHEE "
                "right now — it is not in the cartridges folder."
            )
        return DEFAULT_CARTRIDGE_ID
    if persona_id == _BUILD_YOUR_OWN["id"]:
        raise ValueError(
            f"persona {persona_id!r} cannot answer yet: "
            f"{_BUILD_YOUR_OWN['reason']}"
        )
    if persona_id in registered:
        return persona_id
    known = ", ".join([DEFAULT_VOICE_ID, *registered, _BUILD_YOUR_OWN["id"]])
    raise ValueError(
        f"unknown persona {persona_id!r} — it has no cartridge file "
        f"in the cartridges folder. Known personas: {known}"
    )
