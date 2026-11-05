"""ARCHEE — the full ARCHE engine, vendored verbatim at ``archee/``.

Read this before touching the two "ARCHE" boots in Scribe, because
there are two and they are different things:

- **`scribe/arche_boot.py` stays, and the pipeline uses it.** It
  boots Scribe's own engine loop (TEMPE → KATIE → ERIE → ELLE),
  births or reloads the kernel KID, verifies the K-record chain, and
  reads the record back. That is the loop ARCHE directs. The
  pipeline's per-message path runs on it, and only on it.
- **This module is the full engine, alongside.** It boots the real
  ARCHEngine (volshi-ai/ARCHEE @ be7c7f4 — see
  ``archee/PROVENANCE.md``): ``ARCHEngine().boot()``, the cartridge
  registry (default cartridge ``brunel`` — "Brunel is a cartridge.
  ARCHE is the machine."), sessions, and turns through a provider.
  The pipeline does NOT route its per-message path through ARCHEE:
  Scribe never replies, so there is no model call for ARCHEE to
  make. This adapter exists so the full engine is present, bootable,
  and exercised — not so the loop pretends to be it.

Verified headless in this environment with the MockProvider (no
external call, no network): ``boot()`` → booted, cartridges →
``('brunel',)``, ``create_session`` + ``run_session_turn`` end to
end, turns recorded on the session. The CHIMERA Studio web app in
the same tree (``archee/backend/chimera_app/``, ``server.py``) is
vendored, not run — it needs fastapi/uvicorn/httpx, which are not
installed here.
"""
from __future__ import annotations

import sys
from pathlib import Path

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
from backend.arche.providers.mock_provider import MockProvider  # noqa: E402


class ArcheeEngine:
    """The real ARCHEngine, booted, with a session boundary.

    The default provider is the MockProvider: deterministic, no
    external call. A real provider (OpenRouter, etc.) can be passed
    to :meth:`turn` instead — that is the caller's decision, and it
    is a model call, so it never happens inside Scribe's observation
    path.
    """

    def __init__(self) -> None:
        self._engine = ARCHEngine()
        self._status = self._engine.boot()
        if not self._status.booted:
            raise RuntimeError(f"ARCHEngine failed to boot: {self._status!r}")

    @property
    def booted(self) -> bool:
        return bool(self._status.booted)

    @property
    def version(self) -> str:
        return self._status.version

    def cartridges(self) -> tuple[str, ...]:
        """Cartridge ids the engine registry knows (default: brunel)."""
        return tuple(self._engine.available_cartridges())

    def new_session(self, cartridge_id: str = "brunel") -> str:
        """Open a session on a cartridge. Returns the session id."""
        session = self._engine.create_session(cartridge_id=cartridge_id)
        return session.session_id

    def turn(self, session_id: str, user_message: str,
             provider=None) -> str:
        """Run one turn through the engine. Returns the response text."""
        response = self._engine.run_session_turn(
            session_id, user_message, provider or MockProvider()
        )
        return response.content

    def session_turns(self, session_id: str) -> list[tuple[str, str]]:
        """(user message, response) pairs recorded on a session, in order."""
        return [
            (t.user_message, t.response_content)
            for t in self._engine.session_turns(session_id)
        ]
