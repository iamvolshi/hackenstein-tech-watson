"""The one interface, backend — Scribe Phase 8.

Plain words: Darren sits down and talks, and the whole machine
answers through this one place. One conversation, one screen
(the page itself lives in ``scribe/interface_page.html`` and is
owned by another builder — this module is the backend behind
it, plus a loopback-only HTTP server in
``scribe/interface_server.py``).

What it gathers up, through the pipeline, never around it:

- Talk: one conversation, through ARCHEE's one boot, as a
  cartridge persona (see ``scribe/personas.py``). Every reply
  is a turn already filed in the K-record, and the record is
  one click away (``record_for``).
- Curator forward: days, chapters, search over the filed
  record. Sherlock backward: requisition a task, keep talking,
  get the telling when it is ready — never wait on Sherlock.
- ROSIE hands: fenced to one workspace, approval default ask,
  nothing runs without approval, nothing runs inline — the
  queue is the only way a hand moves.
- Observing: in the page, demure, no popup anywhere. Off until
  switched on, per host.

The model behind a reply comes from the sockets
(``scribe/model_sockets.py``): OpenRouter when a key is set
in the environment, else the deterministic mock, labelled
as such. No Big Wheel, no animation, no folder enlarge —
those are parked, not built.
"""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime
from pathlib import Path

from . import model_sockets, personas, watson_adapter
from .curator_file import check_summary_date, hash_text
from .grey_list import GreyList
from .openrouter_provider import OpenRouterError
from .peep_adapter import utcnow_iso
from .pipeline import ScribePipeline
from .interface_hands import InterfaceHands
from .rosie_adapter import RosieQueue

# The one conversation. The interface never embeds in LinkedIn
# or WhatsApp — it watches them, and the talking happens here.
ENDPOINT = "Scribe — one conversation"

# Typed close-day commands (Darren's ruling 10: button AND
# command). Matched exactly, case-insensitive, after stripping.
CLOSE_COMMANDS = {"/close-day", "close_day", "close the day"}

# Hosts PEEP may look at, once observing is switched on. Off
# until switched on; the demo localhost is always allowed.
KNOWN_HOSTS = ("web.whatsapp.com", "www.linkedin.com", "linkedin.com")

PROVIDER_LABEL = "mock — no model wired"


def _entry_date(when) -> str | None:
    """The YYYY-MM-DD date of an entry's ``when``, or None."""
    if not isinstance(when, str):
        return None
    try:
        return datetime.fromisoformat(when.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return None


class ScribeInterface(InterfaceHands):
    """One conversation with the whole machine, through the pipeline.

    ROSIE hand methods live in ``scribe/interface_hands.py``
    (mixin) so this file stays under its line cap.
    """

    def __init__(self, data_dir: str | Path, queue_dir: str | Path | None = None):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.pipeline = ScribePipeline(self.data_dir)
        self.grey = GreyList(self.data_dir)
        self.queue = RosieQueue(
            Path(queue_dir) if queue_dir is not None
            else self.data_dir / "rosie-queue"
        )
        self._sessions: dict[str, str] = {}
        self.default_persona = "scribe"
        # Observing lives in the page, demure — off until switched on.
        self.observing = False
        self.observed_hosts: set[str] = set()
        self._environment: dict | None = None
        env_path = self.data_dir / "rosie-environment.json"
        if env_path.is_file():
            try:
                self._environment = json.loads(env_path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                self._environment = None
        self._lock = threading.Lock()

    # -- personas ------------------------------------------------------

    def plate(self) -> list[dict]:
        """The persona plate, availability read from the live engine."""
        return personas.plate(self.pipeline.archee)

    def _session_for(self, persona_id: str) -> str:
        """One ARCHEE session per persona, opened lazily."""
        if persona_id not in self._sessions:
            cartridge = personas.resolve_persona(self.pipeline.archee, persona_id)
            self._sessions[persona_id] = self.pipeline.archee.new_session(cartridge)
        return self._sessions[persona_id]

    # -- talk ----------------------------------------------------------

    def talk(self, text: str, persona: str = "scribe") -> dict:
        """One turn in the one conversation.

        Runs through ARCHEE with the socket's provider —
        OpenRouter when a key is set, else the default mock —
        files the message as a Curator fact, and returns the
        reply with its record link and the label of the provider
        that actually answered. A close-day command closes the
        day instead of taking a turn. When ERIE found nothing,
        the reply says cannot-answer plainly — the reply is
        never presented as an answer from the record. If the
        key is set but OpenRouter errors, the error surfaces
        plainly; the mock never quietly answers in its place.
        """
        if not isinstance(text, str) or not text.strip():
            raise ValueError("nothing to say — talk needs some text")
        text = text.strip()
        cartridge = personas.resolve_persona(self.pipeline.archee, persona)
        if text.lower() in CLOSE_COMMANDS:
            closed = self._close_day_with_grey()
            return {
                "closed_day": closed,
                "kid": self.pipeline.resume.kid,
                "date": closed["date"],
                "persona": persona,
                "cartridge": cartridge,
                "provider": PROVIDER_LABEL,
            }
        with self._lock:
            session = self._session_for(persona)
            model = model_sockets.talk_socket()
            reply = self.pipeline.archee.turn(session, text, provider=model)
            provider_label = model.label if model is not None else PROVIDER_LABEL
            ctx = self.pipeline.archee.last_context
            record = ctx.record
            erie_found = bool(ctx.erie.found)
            filed = self.pipeline.curator.file_observation(
                when=utcnow_iso(),
                source="scribe-interface",
                endpoint=ENDPOINT,
                sender="Darren",
                text=text,
                capture="typed",
            )
            # A cannot-answer turn files a grey item — the
            # question the record does not settle — and nothing
            # else. No model call happens here: ELLE's model is
            # never called per turn, only in the once-a-day pass.
            grey_item = None
            if not erie_found:
                grey_item = self.grey.add(
                    text, source="talk", day=record.day, tick=record.tick,
                )
            grey_open = len(self.grey.open_items())
        result = {
            "reply": reply,
            "persona": persona,
            "cartridge": cartridge,
            "kid": record.kid,
            "katie_event_id": record.event_id,
            "day": record.day,
            "tick": record.tick,
            "ratter_seq": None,
            "capture": "typed",
            "erie_found": erie_found,
            "cannot_answer": not erie_found,
            "erie_cannot_answer": not erie_found,
            "curator_seq": filed["seq"] if filed is not None else None,
            "provider": provider_label,
            "grey_items_open": grey_open,
        }
        if grey_item is not None:
            result["grey_item_id"] = grey_item["id"]
        if not erie_found:
            result["note"] = (
                "ERIE found nothing in the record for this — "
                "cannot-answer, not a guess"
            )
        return result

    def record_for(self, katie_event_id: str) -> dict | None:
        """The KATIE turn behind a reply, plus its Curator fact seq.

        One click away: reply -> this. None when the event id is
        not in the record.
        """
        for turn in self.pipeline.loop.katie.turns():
            if turn.event_id != katie_event_id:
                continue
            curator_seq = None
            for entry in self.pipeline.curator.read_all():
                if entry.get("label") != "fact":
                    continue
                if (entry.get("what") or {}).get("text") == turn.content:
                    curator_seq = entry["seq"]
                    break
            return {
                "kid": turn.kid,
                "event_id": turn.event_id,
                "day": turn.day,
                "tick": turn.tick,
                "channel_id": turn.channel_id,
                "role": turn.role,
                "content": turn.content,
                "trust": turn.trust,
                "curator_seq": curator_seq,
            }
        return None

    # -- Curator: days, one day, search -------------------------------

    def days(self) -> list[str]:
        """Dates with filed facts, oldest first."""
        dates = set()
        for entry in self.pipeline.curator.read_all():
            if entry.get("label") != "fact":
                continue
            date = _entry_date(entry.get("when"))
            if date is not None:
                dates.add(date)
        return sorted(dates)

    def day(self, date: str) -> dict:
        """One day: its chapters, facts, and judgment entries.

        Chapters are the endpoints with facts that day. Summaries
        are the judgment entries for that date — chapter/day
        summaries and Watson tellings, all labelled derived, never
        presented as facts. No Big Wheel, no animation: a plain
        list of days (see ``days()``) is the navigation.
        """
        check_summary_date(date)
        entries = self.pipeline.curator.read_all()
        facts = [
            e for e in entries
            if e.get("label") == "fact" and _entry_date(e.get("when")) == date
        ]
        chapters = sorted({
            (e.get("what") or {}).get("subjects", [None])[0]
            for e in facts
        } - {None})
        summaries = [
            e for e in entries
            if e.get("label") == "judgment" and _entry_date(e.get("when")) == date
        ]
        return {"date": date, "chapters": chapters, "facts": facts,
                "summaries": summaries}

    def search(self, query: str) -> list[dict]:
        """Curator entries (fact + judgment) whose text holds the query."""
        needle = (query or "").strip().lower()
        if not needle:
            return []
        out = []
        for entry in self.pipeline.curator.read_all():
            if entry.get("label") not in ("fact", "judgment"):
                continue
            text = (entry.get("what") or {}).get("text") or ""
            if needle in text.lower():
                out.append({
                    "seq": entry["seq"],
                    "when": entry["when"],
                    "label": entry["label"],
                    "text": text,
                })
        return out

    # -- observing (in-page, demure, no popup) ------------------------

    def set_observing(self, on: bool, hosts: list[str] | None = None) -> dict:
        """Switch observing on or off, with the hosts PEEP may look at.

        ``hosts`` must be known hosts (WhatsApp / LinkedIn); an
        unknown host is refused, never silently added. Turning it
        off keeps the host list, so switching back on restores it.
        This is interface state only — the extension popup is
        untouched.
        """
        if hosts is not None:
            unknown = [h for h in hosts if h not in KNOWN_HOSTS]
            if unknown:
                raise ValueError(
                    "unknown observing host(s): " + ", ".join(unknown)
                    + " — known hosts: " + ", ".join(KNOWN_HOSTS)
                )
            self.observed_hosts = set(hosts)
        self.observing = bool(on)
        return {"observing": self.observing, "hosts": sorted(self.observed_hosts)}

    # -- Sherlock: requisition, never wait ----------------------------

    def _tasks_path(self) -> Path:
        return self.data_dir / "sherlock-tasks.jsonl"

    def _append_task_line(self, line: dict) -> None:
        """Append one task line. Lines are never rewritten."""
        with self._tasks_path().open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(line, sort_keys=True) + "\n")

    def requisition(self, query: str, endpoint: str = ENDPOINT) -> dict:
        """Hand Sherlock a task and go about your business.

        Returns at once with status "requisitioned" — you do NOT
        wait on Sherlock. The bounds are the query, the endpoint,
        the fact dates on record, and the kernel KID.
        """
        if not isinstance(query, str) or not query.strip():
            raise ValueError("a Sherlock task needs a question")
        task_id = uuid.uuid4().hex
        bounds = {
            "query": query.strip(),
            "endpoint": endpoint,
            "record_days": self.days(),
            "kid": self.pipeline.resume.kid,
        }
        line = {
            "task_id": task_id,
            "query": query.strip(),
            "endpoint": endpoint,
            "bounds": bounds,
            "status": "requisitioned",
            "when": utcnow_iso(),
        }
        self._append_task_line(line)
        return {
            "task_id": task_id,
            "query": query.strip(),
            "bounds": bounds,
            "status": "requisitioned",
        }

    def tasks(self) -> list[dict]:
        """Current status per Sherlock task (latest line wins)."""
        current: dict[str, dict] = {}
        order: list[str] = []
        path = self._tasks_path()
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                if row["task_id"] not in current:
                    order.append(row["task_id"])
                current[row["task_id"]] = row
        return [current[task_id] for task_id in order]

    def deliver(self, task_id: str) -> dict:
        """Collect a requisitioned Sherlock task, told by Watson.

        Runs the investigation over the case bundle's KID-bound
        evidence for the task's endpoint — every item with a KID
        and a KATIE event id; unbound items are skipped and
        counted, never shown as evidence. Watson tells it, the
        telling is filed as a derived judgment (never as a fact,
        never rewriting a chapter), and the task is marked
        delivered. The clinical bundle and the telling stay
        visibly separate.
        """
        current = {t["task_id"]: t for t in self.tasks()}
        task = current.get(task_id)
        if task is None:
            raise ValueError(f"unknown Sherlock task: {task_id!r}")
        if task.get("status") != "requisitioned":
            raise ValueError(
                f"Sherlock task {task_id!r} is {task.get('status')}, "
                "not requisitioned — it cannot be delivered again"
            )
        endpoint = task.get("endpoint") or ENDPOINT
        bound: list[dict] = []
        skipped = 0
        for case in self.pipeline.sherlock.read_all().get("cases", {}).values():
            if case.get("endpoint") != endpoint:
                continue
            for item in case.get("evidence", []):
                if item.get("kid") and item.get("katie_event_id"):
                    bound.append(item)
                else:
                    skipped += 1
        if not bound:
            raise ValueError(
                "no KID-bound evidence for this Sherlock task — "
                "nothing verified to tell, so nothing is told"
            )
        evidence = [
            {"source": f"{endpoint} / {item.get('sender', '')}",
             "content": item.get("text", "")}
            for item in bound
        ]
        conclusion = watson_adapter.tell(evidence)
        self.pipeline.curator.file_watson_telling(
            when=utcnow_iso(),
            summary=conclusion["summary"],
            confidence=conclusion["confidence"],
            claims=conclusion["claims"],
            citations=conclusion["citations"],
            investigation_id=conclusion["investigation_id"],
            source_hash=hash_text("|".join(item.get("text", "") for item in bound)),
        )
        self._append_task_line({
            "task_id": task_id,
            "status": "delivered",
            "when": utcnow_iso(),
            "investigation_id": conclusion["investigation_id"],
        })
        clinical = [dict(item) for item in bound]
        return {
            "task_id": task_id,
            "status": "delivered",
            "telling": conclusion["summary"],
            "clinical_bundle": clinical,
            "citations": conclusion["citations"],
            "skipped_unbound": skipped,
        }

    # -- ELLE's grey list: once a day, one call -----------------------

    def reason_grey_list(self) -> dict:
        """One reasoning pass over ELLE's grey list, explicit only.

        This is the ONLY place ELLE's model is called: one
        batched pass over the open grey items, never per turn,
        never on a timer. No key set means no socket — that
        raises plainly, never a faked pass. An empty list makes
        no call and costs zero. The pass record, with its
        tokens and dollar cost, is filed by the grey list.
        """
        model = model_sockets.elle_socket()
        if model is None:
            raise ValueError(
                "no ELLE model socket — set OPENROUTER_API_KEY "
                "in the environment to reason over the grey list"
            )
        return self.grey.reason_over(model)

    def _close_day_with_grey(self) -> dict:
        """Close the day, then reason over the grey list once.

        The pass is part of the day's close, but it never
        breaks the close: with no key, or an empty list, or
        an OpenRouter failure, the close still lands and the
        pass result says plainly what happened (or did not).
        """
        closed = self.pipeline.close_day()
        try:
            closed["grey_pass"] = self.reason_grey_list()
        except ValueError as exc:
            closed["grey_pass"] = {"called": False, "reason": str(exc)}
        except OpenRouterError as exc:
            closed["grey_pass"] = {"called": False, "error": str(exc)}
        return closed

    # -- day close, verify, status, serve ------------------------------

    def close_day_button(self) -> dict:
        """The button path for closing the day — same as the typed command."""
        return self._close_day_with_grey()

    def verify(self) -> dict:
        """Verify every layer, through the pipeline."""
        return self.pipeline.verify_all()

    def status(self) -> dict:
        """The interface at a glance: kid, bridge, personas, sockets, tasks, hands."""
        tasks = self.tasks()
        return {
            "kid": self.pipeline.resume.kid,
            "bridge": "loopback only",
            "observing": self.observing,
            "persona": self.default_persona,
            "personas": self.plate(),
            "sockets": model_sockets.status(),
            "grey_items_open": len(self.grey.open_items()),
            "sherlock_tasks": {
                "total": len(tasks),
                "requisitioned": sum(1 for t in tasks if t.get("status") == "requisitioned"),
                "delivered": sum(1 for t in tasks if t.get("status") == "delivered"),
            },
            "rosie": dict(self._environment) if self._environment else None,
        }

    def serve(self, port: int = 0):
        """Start the loopback-only HTTP server. Returns the server object."""
        from .interface_server import serve

        return serve(self, port=port)
