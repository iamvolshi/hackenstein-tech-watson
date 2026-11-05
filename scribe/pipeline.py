"""The Scribe pipeline — PEEP sees, RATTER records, Curator files.

One observed chat event travels one way through the whole stack,
locally, in this order:

1. PEEP observes it (``scribe.peep_adapter.PeepStore`` — real PEEP's
   ``EventStore``, SQLite, append-only, chat events as ``PeepEvent``).
   Observation adds no interpretation: what is stored is exactly
   what arrived.
2. RATTER records it independently (``scribe.ratter_adapter.RatterLog``
   — real RATTER v1.0.0 telemetry envelopes, hash-chained, its own
   chain, readable without PEEP).
3. The engines run (``scribe.engines.EngineLoop`` — ARCHE directing:
   TEMPE stamps it, ERIE retrieves from the durable record,
   KATIE registers the turn under the kernel KID, ELLE derives
   lessons). The engines never touch the RATTER log.
4. Curator files it (``scribe.curator_file`` — Curator-format
   JSONL: the fact verbatim, plus a ``judgment`` entry when the
   deterministic derive step finds an appointment, invitation or
   commitment — labelled derived, never filed as a fact).

Snapshots (a file the user hands in) enter at step 1 with
``observer="snapshot"`` — same pipeline, same record, the
provenance always visible.

Everything lands under one data dir (default ``data/``):
``peep.sqlite3``, ``ratter.jsonl``, ``k-record.jsonl``,
``katie.jsonl`` / ``katie-state.json`` / ``tempe-state.json`` /
``elle-lessons.jsonl`` (the engine loop's own files).
"""
from __future__ import annotations

import threading
import zlib
from pathlib import Path

from scribe.peep_adapter import Bridge, ChatEvent, PeepStore, utcnow_iso
from scribe.ratter_adapter import RatterLog
from . import arche_boot
from .curator_file import CuratorFile, file_ratter_log, hash_text
from .derive import derive
from .snapshot import parse_linkedin_export, parse_whatsapp_export


def channel_id_for(endpoint: str) -> int:
    """Stable per-chat channel number for the engine loop.

    The engine loop keys turns by an integer channel id; a chat
    endpoint is a string, so this maps it deterministically.
    Same endpoint, same number, every run.
    """
    return zlib.crc32(endpoint.encode("utf-8")) & 0x7FFFFFFF


class ScribePipeline:
    """The whole loop, wired together, under one data dir."""

    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.peep = PeepStore(self.data_dir / "peep.sqlite3")
        self.ratter = RatterLog(self.data_dir / "ratter.jsonl")
        self.curator = CuratorFile(self.data_dir / "k-record.jsonl")
        self.loop, self.resume = arche_boot.boot(self.data_dir / "engines")
        self.bridge = Bridge(on_event=self.observe)
        # The bridge serves on its own threads; one observation at a
        # time through the whole loop keeps the three records in step.
        self._lock = threading.Lock()

    # -- the loop ------------------------------------------------------

    def observe(self, event: ChatEvent) -> dict:
        """Run one observed event through PEEP -> RATTER -> engines -> Curator."""
        with self._lock:
            return self._observe_locked(event)

    def _observe_locked(self, event: ChatEvent) -> dict:
        self.peep.append(event)
        ratter_entry = self.ratter.append(event.to_dict())
        ctx = self.loop.run(
            user_text=event.text,
            channel_id=channel_id_for(event.endpoint),
            trigger=f"scribe-{event.observer}",
            author_name=event.sender,
        )
        filed = self.curator.file_observation(
            when=event.when,
            source=event.source,
            endpoint=event.endpoint,
            sender=event.sender,
            text=event.text,
            ratter_seq=ratter_entry.seq,
        )
        judgments = 0
        if filed is not None:
            reading = derive(event.text)
            if reading["kinds"]:
                self.curator.file_derived(
                    when=event.when,
                    kinds=reading["kinds"],
                    matches=reading["matches"],
                    source_hash=hash_text(event.text),
                )
                judgments = 1
        # ELLE derives lessons from the pool. Scribe never replies —
        # a reply in the chat is itself an observed event, filed as
        # its own turn — so derive runs here, over the recorded pool,
        # instead of inside record_reply (which registers a reply).
        pool = [
            {
                "role": t.role,
                "content": t.content,
                "author_name": t.author_name,
                "day": t.day,
                "tick": t.tick,
            }
            for t in self.loop.katie.turns(channel_id_for(event.endpoint))
        ]
        self.loop.elle.derive(
            history=pool,
            day=ctx.stamp.absolute_day,
            tick=ctx.stamp.tick,
        )
        return {
            "event_id": event.event_id,
            "ratter_seq": ratter_entry.seq,
            "filed": filed is not None,
            "judgments": judgments,
        }

    def observe_dict(self, payload: dict) -> dict:
        """Observe from a raw observer payload (bridge / extension)."""
        return self.observe(ChatEvent.from_dict(payload))

    # -- snapshots (manual fallback) -----------------------------------

    def file_snapshot(self, path: str | Path, source: str) -> dict:
        """File a user-handed export through the same pipeline.

        ``source`` is "whatsapp" or "linkedin". Returns counts.
        """
        path = Path(path)
        text = path.read_text(encoding="utf-8")
        endpoint = path.stem
        if source == "whatsapp":
            parsed = parse_whatsapp_export(text, endpoint)
        elif source == "linkedin":
            parsed = parse_linkedin_export(text, endpoint)
        else:
            raise ValueError(f"unknown snapshot source: {source!r}")
        filed = 0
        for message in parsed["messages"]:
            self.observe(
                ChatEvent(
                    source=source,  # type: ignore[arg-type]
                    endpoint=endpoint,
                    sender=message["sender"],
                    text=message["text"],
                    when=message["when"] or utcnow_iso(),
                    kind="message",
                    observer="snapshot",
                    when_source="export",
                )
            )
            filed += 1
        return {"parsed": len(parsed["messages"]), "skipped": parsed["skipped"],
                "filed": filed}

    # -- re-filing from RATTER (the Curator consumer path) -------------

    def refile_from_ratter(self) -> dict:
        """File the whole RATTER log into the Curator record. Idempotent."""
        return file_ratter_log(
            self.ratter.read_all(), self.curator.path, derive_fn=derive
        )

    # -- verification --------------------------------------------------

    def verify_all(self) -> dict:
        """Verify every layer. Nothing here repairs anything — it reports."""
        ratter_ok, ratter_detail = self.ratter.verify()
        katie_ok, katie_detail = self.loop.katie.verify_chain()
        return {
            "peep_events": self.peep.count(),
            "ratter_ok": ratter_ok,
            "ratter_detail": ratter_detail,
            "katie_ok": katie_ok,
            "katie_detail": katie_detail,
            "curator_entries": len(self.curator.read_all()),
        }

    def shutdown(self, reason: str = "clean shutdown") -> None:
        """Exit-append, then close the PEEP store."""
        arche_boot.shutdown(self.loop, reason=reason)
        self.peep.close()
