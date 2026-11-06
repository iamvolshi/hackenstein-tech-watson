"""ARCHEE — the director, and the ONE boot. (Darren's ruling, 2026-11-05.)

ARCHE is the dad: he directs, he does not do the work himself. His
boot is the one boot path in Scribe: ``ArcheeEngine`` boots the real
ARCHEngine (volshi-ai/ARCHEE @ be7c7f4 — see ``archee/PROVENANCE.md``)
and then boots the engine loop (TEMPE -> KATIE -> ERIE -> ELLE) on
the data dir. "Get the Archie engine to boot up Katie and Ellie and
Erie because those things weren't around when I built Archie. Archie
was the first build." TEMPE rides along, because KATIE's birth takes
TEMPE's tick.

One path, never two. ``scribe/arche_boot.py`` is a thin delegate to
this boot, kept only so old call sites keep their shape; the
pipeline boots through this class directly. There is no standalone
loop boot left anywhere in the live path.

What the boot does, in order:

1. ``ARCHEngine(cartridge_manifest_path=...).boot()`` — the
   cartridge registry is loaded from the manifest in
   ``cartridges/cartridges.json`` at the repo root, session
   store. It touches no engine: no TEMPE, no KATIE, no ERIE,
   no ELLE. A missing or malformed manifest fails the boot
   plainly; nothing is invented to cover it.
2. ``EngineLoop.boot()`` on the data dir — births or reloads the
   kernel KID, verifies the K-record chain, reads the record back.
   A tampered chain raises ``KatieError`` and the constructor
   raises with it: the ARCHEE boot refuses, fail closed, same as
   the loop always did. Nothing half-booted escapes.

What a turn carries (``turn()``):

1. The loop runs first: TEMPE stamps, ERIE retrieves from the
   durable K-record pool (or cannot-answers — never a guess),
   KATIE registers the user turn under the kernel KID, ELLE's
   current lessons are read.
2. That engine context travels to the provider in the request's
   system-prompt slot — the system-message slot the loop's own
   ``EngineContext.to_text()`` is designed for — via a small
   provider wrapper (``_ContextCarryingProvider``) in this file.
   ARCHEE's own production path builds its provider request with
   empty session metadata, so metadata alone cannot carry a
   per-turn context; the wrapper is the seam that does. The
   cartridge's own system prompt is kept and the context is
   appended after it, never replacing it.
3. The session is stamped at creation (``new_session``) with the
   loop's identity — ``scribe_kid`` and ``scribe_boot_day`` in
   session metadata, ARCHEE's own seam (metadata is set at
   creation; ARCHEE copy-protects it read-only after that).
4. The reply is recorded in the K-record (``record_reply``) and
   ELLE derives over the pool. The K-record is the single source
   of truth: turns run through ARCHEE are recorded in it, and
   ARCHEE's session turns are the engine's own session record,
   not a second truth. If they ever disagreed, the K-record wins.

The default provider is the MockProvider: deterministic, no
external call. A real provider can be passed to :meth:`turn`
instead — that is the caller's decision, and it is a model call,
so it never happens inside Scribe's observation path.

``ArcheeEngine()`` with no data dir boots ARCHEE only, with no
loop and no K-record — the engine on its own, for tests of the
engine itself. Any turn on it runs without loop context, and
``loop`` raises. The pipeline always passes a data dir.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

# Real ARCHEE lives vendored in this repo. The engine's own modules
# import each other as `backend.arche...`, so the ARCHEE repo root
# goes on the path — not `backend/` (that was the first boot
# attempt's failure: `lord_runtime` does an absolute
# `from backend.arche.lord_runtime.slot_registry import ...`).
_ROOT = Path(__file__).resolve().parents[1]
_ARCHEE_DIR = _ROOT / "archee"
if str(_ARCHEE_DIR) not in sys.path:
    sys.path.insert(0, str(_ARCHEE_DIR))

from backend.arche.ARCHEngine import ARCHEngine  # noqa: E402
from backend.arche.providers.base import BaseProvider, ProviderRequest  # noqa: E402
from backend.arche.providers.mock_provider import MockProvider  # noqa: E402

from .engines import EngineContext, EngineLoop, ResumeInfo  # noqa: E402
from .personas import DEFAULT_CARTRIDGE_ID  # noqa: E402
from .engines.tempe import absolute_day  # noqa: E402

__all__ = ["ArcheeEngine", "ResumeInfo"]


class _ContextCarryingProvider(BaseProvider):
    """Wrap a provider so the loop's engine context reaches it.

    ARCHEE's production path hands the provider a request whose
    system prompt is the cartridge's own. This wrapper appends the
    engine-context block (TEMPE stamp, KID, ERIE outcome, ELLE
    lessons) after it, in the system-message slot, and forwards the
    request unchanged otherwise. The response passes through
    untouched. The forwarded request is kept as ``last_request``
    so a caller can show exactly what the provider received.
    """

    def __init__(self, inner: BaseProvider, context_text: str) -> None:
        self._inner = inner
        self._context_text = context_text
        self.last_request: ProviderRequest | None = None

    def generate(self, request: ProviderRequest):
        system_prompt = request.system_prompt
        if system_prompt:
            system_prompt = system_prompt + "\n\n" + self._context_text
        else:
            system_prompt = self._context_text
        forwarded = replace(request, system_prompt=system_prompt)
        self.last_request = forwarded
        return self._inner.generate(forwarded)


class ArcheeEngine:
    """The real ARCHEngine, booted, with the loop under it.

    One boot: ARCHEE first, then the engine loop on ``data_dir``.
    ``data_dir`` is the loop's own data dir — the pipeline passes
    ``<data>/engines``, so the K-record, KID state, TEMPE state and
    lessons log live exactly where they always did.
    """

    def __init__(
        self,
        data_dir: str | Path | None = None,
        cartridge_manifest_path: str | Path | None = None,
    ) -> None:
        # Cartridges come from the folder, not from code: the
        # manifest at <repo root>/cartridges/cartridges.json is
        # passed to ARCHEE, which loads it into its own registry
        # at boot. The path is resolved from this module's file
        # location, never from the caller's working directory —
        # starting Scribe from anywhere boots the same plate.
        # A missing or malformed manifest raises
        # CartridgeManifestError out of boot(): the engine stays
        # unbooted, and Scribe never falls back to inventing
        # cartridges to cover a bad file.
        if cartridge_manifest_path is None:
            cartridge_manifest_path = _ROOT / "cartridges" / "cartridges.json"
        self._manifest_path = Path(cartridge_manifest_path)
        self._engine = ARCHEngine(cartridge_manifest_path=self._manifest_path)
        self._status = self._engine.boot()
        if not self._status.booted:
            raise RuntimeError(f"ARCHEngine failed to boot: {self._status!r}")
        self._loop: EngineLoop | None = None
        self._resume: ResumeInfo | None = None
        if data_dir is not None:
            # The loop boot raises KatieError on a tampered chain —
            # the ARCHEE boot refuses with it. Fail closed.
            self._loop = EngineLoop(data_dir=Path(data_dir))
            self._resume = self._loop.boot()
        self._last_context: EngineContext | None = None
        self._last_request: ProviderRequest | None = None
        self._last_lessons: list[str] = []

    @property
    def booted(self) -> bool:
        return bool(self._status.booted)

    @property
    def version(self) -> str:
        return self._status.version

    @property
    def loop(self) -> EngineLoop:
        """The engine loop booted under ARCHEE. Raises if booted without a data dir."""
        if self._loop is None:
            raise RuntimeError(
                "ArcheeEngine booted without a data dir: no loop, no K-record"
            )
        return self._loop

    @property
    def resume(self) -> ResumeInfo | None:
        """What the loop boot found in the record (None without a data dir)."""
        return self._resume

    @property
    def last_context(self) -> EngineContext | None:
        """The loop context of the most recent turn (None before any turn)."""
        return self._last_context

    @property
    def last_context_text(self) -> str | None:
        """The engine-context block sent on the most recent turn."""
        if self._last_context is None:
            return None
        return self._last_context.to_text()

    @property
    def last_request(self) -> ProviderRequest | None:
        """The provider request forwarded on the most recent turn."""
        return self._last_request

    @property
    def last_lessons(self) -> list[str]:
        """Lessons ELLE newly derived on the most recent turn."""
        return list(self._last_lessons)

    @property
    def manifest_path(self) -> Path:
        """The cartridge manifest this boot read from."""
        return self._manifest_path

    def cartridges(self) -> tuple[str, ...]:
        """Cartridge ids the engine registry knows (from the manifest)."""
        return tuple(self._engine.available_cartridges())

    def cartridge_names(self) -> dict[str, str]:
        """Display name per cartridge id, read from the live registry."""
        names: dict[str, str] = {}
        for cartridge_id in self.cartridges():
            descriptor = self._engine.select_cartridge(cartridge_id)
            names[cartridge_id] = descriptor.name or cartridge_id
        return names

    def new_session(
        self, cartridge_id: str | None = None, metadata: dict[str, Any] | None = None
    ) -> str:
        """Open a session on a cartridge. Returns the session id.

        No cartridge given means the default voice's cartridge
        (``personas.DEFAULT_CARTRIDGE_ID``) — and only when it
        is actually registered in the live registry, else a
        plain refusal. The session is stamped at creation with
        the loop's identity (``scribe_kid``, ``scribe_boot_day``)
        when a loop is booted — ARCHEE's own metadata seam, set
        here because ARCHEE copy-protects metadata read-only
        after creation. Caller metadata is kept; the
        ``scribe_*`` keys are Scribe's own.
        """
        if cartridge_id is None:
            cartridge_id = DEFAULT_CARTRIDGE_ID
        if cartridge_id not in self.cartridges():
            raise ValueError(
                f"cartridge {cartridge_id!r} is not registered in ARCHEE "
                "right now — it is not in the cartridges folder."
            )
        merged: dict[str, Any] = dict(metadata or {})
        if self._resume is not None:
            merged["scribe_kid"] = self._resume.kid
            merged["scribe_boot_day"] = self._last_boot_day()
        session = self._engine.create_session(
            cartridge_id=cartridge_id, metadata=merged
        )
        return session.session_id

    def _last_boot_day(self) -> int:
        """Absolute day the loop booted on (TEMPE's day — the day is the
        only constant; read without stamping, so no tick is burned)."""
        from datetime import date

        return absolute_day(date.today())

    def turn(
        self,
        session_id: str,
        user_message: str,
        provider=None,
        *,
        channel_id: int = 0,
        author_name: str = "",
        author_id: int | None = None,
        history_limit: int | None = None,
        context_policy=None,
    ) -> str:
        """Run one turn through ARCHEE with the loop's context.

        With a loop booted: the loop runs first (TEMPE stamp, ERIE
        retrieval, KATIE registration), the engine context rides the
        provider request, and the reply is recorded in the K-record
        with ELLE deriving over the pool. Without a loop: a plain
        ARCHEE turn, no context. Returns the response text.
        """
        inner = provider or MockProvider()
        if self._loop is None:
            response = self._engine.run_session_turn(
                session_id, user_message, inner
            )
            return response.content
        ctx = self._loop.run(
            user_text=user_message,
            channel_id=channel_id,
            trigger="archee-turn",
            author_id=author_id,
            author_name=author_name,
        )
        carrying = _ContextCarryingProvider(inner, ctx.to_text())
        kwargs: dict[str, Any] = {}
        if history_limit is not None:
            kwargs["history_limit"] = history_limit
        if context_policy is not None:
            kwargs["context_policy"] = context_policy
        response = self._engine.run_session_turn(
            session_id, user_message, carrying, **kwargs
        )
        lessons = self._loop.record_reply(
            channel_id=channel_id,
            reply=response.content,
            ctx=ctx,
            author_name=author_name,
        )
        self._last_context = ctx
        self._last_request = carrying.last_request
        self._last_lessons = lessons
        return response.content

    def session_turns(self, session_id: str) -> list[tuple[str, str]]:
        """(user message, response) pairs recorded on a session, in order.

        This is the engine's own session record — not a second truth.
        The K-record is authoritative; if they ever disagreed, it wins.
        """
        return [
            (t.user_message, t.response_content)
            for t in self._engine.session_turns(session_id)
        ]

    def session_metadata(self, session_id: str) -> dict[str, Any]:
        """The session's metadata as ARCHEE holds it (read-only mapping copied)."""
        session = self._engine.get_session(session_id)
        if session is None:
            raise ValueError(f"unknown session id: {session_id!r}")
        return dict(session.metadata)

    def shutdown(self, reason: str = "clean shutdown"):
        """Exit-append: the shutdown itself is recorded, so the next boot
        knows the last run ended cleanly and when. No loop, nothing to append."""
        if self._loop is None:
            return None
        return self._loop.exit_append(reason=reason)
