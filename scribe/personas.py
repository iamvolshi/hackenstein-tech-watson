"""The persona plate — who can answer, and who cannot yet.

Plain words: the reply in the interface comes as an ARCHE
cartridge persona, and the interface shows which one is running
(Darren's ruling 3). This module is data only — no engine calls
except one honest check: a persona counts as "available" only
when its cartridge id is in the live engine's cartridge list
right now. Nothing about availability is hard-coded here.

The same record sits underneath every persona. Switching
personas never moves the record — knowledge belongs to the
user's record, never to the persona. A persona is a voice,
not an owner.
"""
from __future__ import annotations

# The seats on the plate. "cartridge" is the ARCHE cartridge id
# the persona answers through, or None when there is no cartridge
# to answer through. "status" is the fixed part of the story for
# the seats that cannot answer; for scribe/brunel the live check
# in plate() decides between "available" and "not_available".
PERSONAS = [
    {
        "id": "scribe",
        "name": "Scribe",
        "cartridge": "brunel",
        "status": "available",
        "reason": "The default Scribe voice, answering through the Brunel cartridge.",
    },
    {
        "id": "brunel",
        "name": "Brunel",
        "cartridge": "brunel",
        "status": "available",
        "reason": "The Brunel cartridge, answering as itself.",
    },
    {
        "id": "caveman",
        "name": "Caveman",
        "cartridge": None,
        "status": "not_available",
        "reason": (
            "Cartridge not registered in ARCHEE in Scribe — no caveman "
            "cartridge exists in the vendored engine; a try-out needs "
            "a cartridge registration, it must not be faked."
        ),
    },
    {
        "id": "psyrene",
        "name": "Psyrene",
        "cartridge": None,
        "status": "in_development",
        "reason": (
            "Expressive emotional companion, still in development / "
            "not built out as of Oct 20."
        ),
    },
    {
        "id": "build_your_own",
        "name": "Build your own",
        "cartridge": None,
        "status": "coming_later",
        "reason": (
            "A seat for building your own persona later — a socket "
            "kept open, not a builder yet."
        ),
    },
]

# Seats whose status is decided by the live engine, not by the
# table above: their cartridge must be registered right now.
_LIVE_CHECKED = ("scribe", "brunel")


def plate(engine) -> list[dict]:
    """The persona plate, with availability read from the live engine.

    ``engine`` is an ``ArcheeEngine`` (anything with
    ``cartridges()``). For scribe/brunel the status is "available"
    only when the cartridge id is in ``engine.cartridges()`` right
    now, else "not_available". The other seats keep the status in
    the table — caveman has no cartridge id to check, psyrene is
    still being built, build-your-own is a seat for later.
    Returns a fresh list of dicts: id, name, cartridge, status,
    reason. Switching personas never moves the record — the
    knowledge belongs to the user's record, never to the persona.
    """
    registered = set(engine.cartridges())
    out = []
    for seat in PERSONAS:
        row = dict(seat)
        if seat["id"] in _LIVE_CHECKED:
            if seat["cartridge"] in registered:
                row["status"] = "available"
            else:
                row["status"] = "not_available"
                row["reason"] = (
                    f"Cartridge {seat['cartridge']!r} is not registered "
                    "in ARCHEE right now."
                )
        out.append(row)
    return out


def resolve_persona(engine, persona_id: str) -> str:
    """The cartridge id for a persona, or a plain refusal.

    Raises ValueError for an unknown persona, and for a persona
    that cannot answer yet (not available, still in development,
    or a seat for later) — with the reason in plain words, so the
    interface can show it instead of faking a reply.
    """
    seats = {seat["id"]: seat for seat in PERSONAS}
    seat = seats.get(persona_id)
    if seat is None:
        known = ", ".join(sorted(seats))
        raise ValueError(
            f"unknown persona {persona_id!r} — known personas: {known}"
        )
    if seat["id"] in _LIVE_CHECKED:
        if seat["cartridge"] not in set(engine.cartridges()):
            raise ValueError(
                f"persona {persona_id!r} is not available: cartridge "
                f"{seat['cartridge']!r} is not registered in ARCHEE right now."
            )
        return seat["cartridge"]
    raise ValueError(
        f"persona {persona_id!r} cannot answer yet: {seat['reason']}"
    )
