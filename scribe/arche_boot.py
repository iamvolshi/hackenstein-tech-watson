"""ARCHE boot — the director, once, at startup.

ARCHE is the dad: he directs, he does not do the work himself. In
Scribe his boot is one call: build the engine loop, birth or reload
the kernel KID, verify the K-record chain, read the record back.
After boot, the loop owns live state; the cartridge / config is
never re-read.

The loop itself lives in ``scribe.engines`` (``EngineLoop`` — the
TEMPE -> KATIE -> ERIE -> ELLE loop, copied verbatim from the bots
repo). The Discord-specific wrapper (``bot/arche.py`` in the bots
repo, which imports a Discord persona) stays there; Scribe does
not run Discord, so it boots the loop directly. When the real
ARCHEngine grows a boot the bots can call, this module is the
socket it plugs into: same shape in (a data dir), same shape out
(a live loop plus a resume summary).
"""
from __future__ import annotations

from pathlib import Path

from .engines import EngineLoop, ResumeInfo

__all__ = ["boot", "shutdown", "ResumeInfo"]


def boot(data_dir: str | Path) -> tuple[EngineLoop, ResumeInfo]:
    """ARCHE boot, once. Raises KatieError if the chain is tampered.

    Fail closed: a tampered K-record refuses to boot rather than
    starting up on a lie.
    """
    loop = EngineLoop(data_dir=Path(data_dir))
    resume = loop.boot()
    return loop, resume


def shutdown(loop: EngineLoop, reason: str = "clean shutdown"):
    """Exit-append: the shutdown itself is recorded, so the next boot
    knows the last run ended cleanly and when."""
    return loop.exit_append(reason=reason)
