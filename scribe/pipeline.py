"""The Scribe pipeline — PEEP sees, RATTER records, SHERLOCK investigates,
WATSON tells it, Curator files it.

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
4. SHERLOCK investigates it (``scribe.sherlock_adapter.SherlockCase``
   — the observation joins the Sherlock case bundle for its chat,
   as canonical evidence, with the derived judgments and the open
   questions (known unknowns) the record leaves). Sherlock's running
   system is a Firebase web app and does not run inside Scribe; the
   case bundle is what it ingests when the case is taken there.
5. WATSON tells it (``scribe.watson_adapter`` — the vendored Watson
   SDK runs one investigation over the channel's filed evidence and
   returns a conclusion: prose summary, confidence, claims with
   citations). The telling is deterministic — no model, no API key.
6. Curator files it (``scribe.curator_file`` — Curator-format
   JSONL: the fact verbatim, plus a ``judgment`` entry when the
   deterministic derive step finds an appointment, invitation or
   commitment, plus a ``judgment`` entry carrying Watson's telling —
   both labelled derived, never filed as a fact).

Steps 4–6 only run for newly filed evidence: an observation already
in the record (Curator dedupe) adds no new case evidence and no new
telling. The telling reads the whole channel pool, so it grows
with the conversation; the case bundle and the telling are filed
under the same data dir.

Snapshots (a file the user hands in) enter at step 1 with
``observer="snapshot"`` — same pipeline, same record, the
provenance always visible.

Everything lands under one data dir (default ``data/``):
``peep.sqlite3``, ``ratter.jsonl``, ``k-record.jsonl``,
``sherlock-case.json``, ``katie.jsonl`` / ``katie-state.json`` /
``tempe-state.json`` / ``elle-lessons.jsonl`` (the engine loop's
own files).
"""
from __future__ import annotations

import threading
import zlib
from pathlib import Path

from scribe.peep_adapter import Bridge, ChatEvent, PeepStore, utcnow_iso
from scribe.ratter_adapter import RatterLog
from .archee_adapter import ArcheeEngine
from .curator_file import CuratorFile, check_summary_date, file_ratter_log, hash_text, today_date
from .derive import derive
from .sherlock_adapter import SherlockCase
from .snapshot import parse_linkedin_export, parse_whatsapp_export
from . import watson_adapter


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
        self.sherlock = SherlockCase(self.data_dir / "sherlock-case.json")
        # The ONE boot: ARCHEE boots the engine loop under itself
        # (Darren's ruling 2026-11-05 — one boot path, never two).
        self.archee = ArcheeEngine(self.data_dir / "engines")
        self.loop = self.archee.loop
        self.resume = self.archee.resume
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
            capture=event.capture,
        )
        judgments = 0
        telling = None
        confidence = None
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
            # SHERLOCK investigates: the observation joins the case
            # bundle for its chat, with the derived kinds attached,
            # and the case's open questions are recomputed.
            # KID rebind (Phase 8, Darren's ruling — proper seam,
            # never hard-coded): the KATIE record the loop just
            # wrote for this turn (ctx.record) is the binding, passed
            # in at runtime from the live record.
            self.sherlock.append(
                when=event.when,
                source=event.source,
                endpoint=event.endpoint,
                sender=event.sender,
                text=event.text,
                ratter_seq=ratter_entry.seq,
                event_id=event.event_id,
                kinds=reading["kinds"],
                kid=ctx.record.kid,
                katie_event_id=ctx.record.event_id,
                k_start=ctx.record.k_start,
                day=ctx.record.day,
                tick=ctx.record.tick,
            )
            self.sherlock.open_questions(event.endpoint)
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
        if filed is not None and pool:
            # WATSON tells it: one deterministic investigation over
            # the channel's filed evidence. The telling is filed as
            # a derived judgment, never as a fact.
            evidence = [
                {
                    "source": f"{event.endpoint} / {t['author_name']}",
                    "content": t["content"],
                }
                for t in pool
            ]
            conclusion = watson_adapter.tell(evidence)
            pool_hash = hash_text("|".join(t["content"] for t in pool))
            self.curator.file_watson_telling(
                when=event.when,
                summary=conclusion["summary"],
                confidence=conclusion["confidence"],
                claims=conclusion["claims"],
                citations=conclusion["citations"],
                investigation_id=conclusion["investigation_id"],
                source_hash=pool_hash,
            )
            telling = conclusion["summary"]
            confidence = conclusion["confidence"]
        return {
            "event_id": event.event_id,
            "ratter_seq": ratter_entry.seq,
            "filed": filed is not None,
            "judgments": judgments,
            "sherlock_evidence": self.sherlock.count(event.endpoint),
            "watson_telling": telling,
            "watson_confidence": confidence,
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

    def reconcile_sherlock(self) -> dict:
        """Bind legacy Sherlock evidence to the K-record, at runtime.

        Bundles written before the KID seam carry no KID. This
        re-reads the live K-record and matches each unbound item
        by exact text, channel and sender — see
        ``scribe.kid_seam.reconcile_case``. Nothing is invented:
        an item that matches nothing stays unbound.
        """
        from .kid_seam import reconcile_case

        with self._lock:
            return reconcile_case(self.sherlock, self.loop.katie)

    # -- re-filing from RATTER (the Curator consumer path) -------------

    def refile_from_ratter(self) -> dict:
        """File the whole RATTER log into the Curator record. Idempotent."""
        return file_ratter_log(
            self.ratter.read_all(), self.curator.path, derive_fn=derive
        )

    # -- day close (Phase 7: the day-filing half) ----------------------

    def close_day(self, date: str | None = None) -> dict:
        """Close one day: chapter summaries + one day summary, from the filed record.

        Reads only the Curator file — no re-observation, no
        re-derivation through the live loop, no engine calls, no PEEP
        or RATTER writes. ``date`` defaults to today (UTC, same clock
        as ``today_date``). Returns counts: chapters with facts that
        day, summaries considered (one per chapter + one day summary),
        facts read, entries appended, summaries skipped as already
        filed. Idempotent: a second close of the same day appends
        nothing. An empty day files nothing.
        """
        with self._lock:
            date = date or today_date()
            check_summary_date(date)
            grouped = self.curator.day_facts(date)
            chapters = sorted(grouped)
            facts = sum(len(facts) for facts in grouped.values())
            appended = skipped = 0
            for endpoint in chapters:
                if self.curator.file_chapter_summary(endpoint=endpoint, date=date) is None:
                    skipped += 1
                else:
                    appended += 1
            summaries = len(chapters) + 1 if chapters else 0
            if chapters:
                if self.curator.file_day_summary(date=date) is None:
                    skipped += 1
                else:
                    appended += 1
            return {
                "date": date,
                "chapters": len(chapters),
                "summaries": summaries,
                "facts": facts,
                "appended": appended,
                "skipped": skipped,
            }

    # -- verification --------------------------------------------------

    def verify_all(self) -> dict:
        """Verify every layer. Nothing here repairs anything — it reports."""
        ratter_ok, ratter_detail = self.ratter.verify()
        katie_ok, katie_detail = self.loop.katie.verify_chain()
        try:
            watson = watson_adapter.health()
            watson_ok = bool(watson.get("ok"))
            watson_detail = "watson sdk ok"
        except Exception as exc:  # noqa: BLE001 - verification reports
            watson_ok, watson_detail = False, f"watson health failed: {exc}"
        return {
            "peep_events": self.peep.count(),
            "ratter_ok": ratter_ok,
            "ratter_detail": ratter_detail,
            "katie_ok": katie_ok,
            "katie_detail": katie_detail,
            "sherlock_evidence": self.sherlock.count(),
            "watson_ok": watson_ok,
            "watson_detail": watson_detail,
            "curator_entries": len(self.curator.read_all()),
        }

    def shutdown(self, reason: str = "clean shutdown") -> None:
        """Exit-append, then close the PEEP store."""
        self.archee.shutdown(reason=reason)
        self.peep.close()
