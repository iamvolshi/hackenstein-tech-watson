"""ARCHE boot — thin delegate to the ONE boot (Darren's ruling, 2026-11-05).

ARCHEE's boot is the one boot path. This module used to boot the
engine loop directly; it now delegates to
``scribe.archee_adapter.ArcheeEngine``, which boots ARCHEngine
first and then the loop (TEMPE -> KATIE -> ERIE -> ELLE) on the
data dir. Same shape in (a data dir), same shape out (a live loop
plus a resume summary) — the call sites keep working, but there
is only one live path underneath. The pipeline boots through
``ArcheeEngine`` directly; nothing boots the loop standalone any
more.

Fail closed, as before: a tampered K-record raises ``KatieError``
out of ``boot()`` and the machine refuses to start.
"""
from __future__ import annotations

from pathlib import Path

from .archee_adapter import ArcheeEngine
from .engines import EngineLoop, ResumeInfo

__all__ = ["boot", "shutdown", "ResumeInfo"]


def boot(data_dir: str | Path) -> tuple[EngineLoop, ResumeInfo]:
    """ARCHE boot, once, via the unified ARCHEE boot.

    Raises KatieError if the chain is tampered — fail closed.
    """
    engine = ArcheeEngine(data_dir)
    resume = engine.resume
    assert resume is not None  # a data dir always boots a loop
    return engine.loop, resume


def shutdown(loop: EngineLoop, reason: str = "clean shutdown"):
    """Exit-append: the shutdown itself is recorded, so the next boot
    knows the last run ended cleanly and when."""
    return loop.exit_append(reason=reason)
