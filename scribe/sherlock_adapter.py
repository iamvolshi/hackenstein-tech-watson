"""Sherlock adapter — build the Sherlock case bundle from the filed record.

SHERLOCK is the internal investigator: it rebuilds what happened from
evidence, and says plainly when the evidence does not support an
answer. Its running system is a Firebase web app (see
``../sherlock/README.md``) — it does not run headless inside Scribe,
and Scribe does not pretend it does.

What this adapter does instead is build the thing SHERLOCK ingests:
a **case bundle** — one JSON file per data dir (``sherlock-case.json``)
holding the case's evidence in the shape Sherlock's own ingestion
tests use (a source with ``id`` / ``fileName`` / ``caseId`` /
``uploadedAt``, one per observed chat event), plus the derived
judgments and the open questions (known unknowns) the record leaves.

That bundle is what SHERLOCK opens when the case is taken there.
Nothing here re-implements Sherlock's investigation: the case is
assembled, the investigating happens in Sherlock.

The bundle is append-only in the same sense as the rest of Scribe:
new evidence is appended; existing entries are never rewritten.
Re-running over the same observation is a no-op (dedupe by the
observation's content hash, the same key Curator uses).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .curator_file import hash_text


def _case_id(endpoint: str) -> str:
    """Stable case id for one chat endpoint — same endpoint, same case."""
    return "scribe-" + hashlib.sha256(endpoint.encode("utf-8")).hexdigest()[:12]


class SherlockCase:
    """One Sherlock case bundle, built from Scribe's filed record."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists() or not self.path.read_text(
            encoding="utf-8"
        ).strip():
            self.path.write_text(
                json.dumps({"cases": {}}, indent=2) + "\n", encoding="utf-8"
            )

    def read_all(self) -> dict:
        """The whole bundle, as stored."""
        text = self.path.read_text(encoding="utf-8").strip()
        return json.loads(text) if text else {"cases": {}}

    def _write(self, bundle: dict) -> None:
        self.path.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")

    def append(self, *, when: str, source: str, endpoint: str, sender: str,
               text: str, ratter_seq: int | None, event_id: str,
               kinds: list[str] | None = None, kid: str | None = None,
               katie_event_id: str | None = None,
               k_start: int | None = None, day: int | None = None,
               tick: int | None = None) -> dict | None:
        """Add one observed chat event as canonical Sherlock evidence.

        Returns the evidence item, or None when this exact message is
        already in the case (dedupe by content hash).

        The KID binding (``kid`` / ``katie_event_id`` / ``k_start`` /
        ``day`` / ``tick``) is the live KATIE record for this turn,
        passed in by the caller at runtime — see
        ``scribe.kid_seam``. It is stored alongside the legacy
        ``id`` (the observer's event id), never instead of it, and
        never hard-coded: a caller that has no binding passes none,
        and the item stays unbound until ``reconcile_case`` binds it.
        """
        bundle = self.read_all()
        case_id = _case_id(endpoint)
        case = bundle["cases"].setdefault(
            case_id,
            {
                "caseId": case_id,
                "endpoint": endpoint,
                "sources": [],
                "evidence": [],
                "judgments": [],
                "open_questions": [],
            },
        )
        text_hash = hash_text(text)
        if any(e.get("hash") == text_hash for e in case["evidence"]):
            return None
        item = {
            "id": event_id,
            "fileName": endpoint,
            "caseId": case_id,
            "uploadedAt": when,
            "source": source,
            "sender": sender,
            "text": text,
            "hash": text_hash,
            "ratter_seq": ratter_seq,
            "kid": kid,
            "katie_event_id": katie_event_id,
            "k_start": k_start,
            "day": day,
            "tick": tick,
        }
        case["sources"].append(
            {"id": event_id, "fileName": endpoint, "caseId": case_id,
             "uploadedAt": when}
        )
        case["evidence"].append(item)
        if kinds:
            case["judgments"].append(
                {"reads_hash": text_hash, "kinds": kinds,
                 "derived": True, "when": when}
            )
        self._write(bundle)
        return item

    def open_questions(self, endpoint: str) -> list[dict]:
        """Known unknowns for one case, derived deterministically.

        Sherlock tracks what is unknown, not just what is known. The
        questions here come only from the filed record, by fixed rules:

        - an appointment with no place named ("where?" unanswered);
        - a commitment with no time named ("when?" unanswered);
        - a message with no derived event label at all (unclassified).
        """
        bundle = self.read_all()
        case = bundle["cases"].get(_case_id(endpoint))
        if case is None:
            return []
        questions: list[dict] = []
        for item in case["evidence"]:
            kinds = [
                j["kinds"]
                for j in case["judgments"]
                if j["reads_hash"] == item["hash"]
            ]
            flat = [k for group in kinds for k in group]
            text = item["text"]
            if "appointment" in flat and not any(
                w in text.lower()
                for w in (" at the ", " in the ", " café", " cafe",
                          " office ", " room ", " online", " on zoom",
                          " on teams")
            ):
                questions.append(
                    {"about_hash": item["hash"], "question":
                     "appointment named, but no place given"}
                )
            if "commitment" in flat and not any(
                w in text.lower()
                for w in (" today", " tomorrow", " monday", " tuesday",
                          " wednesday", " thursday", " friday", " saturday",
                          " sunday", " by ", " at ", " next week")
            ):
                questions.append(
                    {"about_hash": item["hash"], "question":
                     "commitment named, but no time given"}
                )
            if not flat:
                questions.append(
                    {"about_hash": item["hash"], "question":
                     "message filed with no event label"}
                )
        case["open_questions"] = questions
        self._write(bundle)
        return questions

    def count(self, endpoint: str | None = None) -> int:
        """Evidence items in the bundle (one case, or all cases)."""
        bundle = self.read_all()
        if endpoint is not None:
            case = bundle["cases"].get(_case_id(endpoint))
            return len(case["evidence"]) if case else 0
        return sum(len(c["evidence"]) for c in bundle["cases"].values())
