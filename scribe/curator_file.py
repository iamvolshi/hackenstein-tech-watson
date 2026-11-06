"""Curator filing — RATTER's record into a Curator K-record file.

This is the contract with the Curator copy in ``curator/`` (see
``curator/record/entry.js`` and ``curator/record/store.js``,
iamvolshi/curator @ aadbc67). Scribe does not rewrite Curator; it
writes files Curator can read:

- Append-only JSONL, one entry per line, ``{seq, when, label, what}``.
- Labels: ``fact`` | ``judgment`` | ``question`` | ``delivery``.
  Only facts are observations. A derived reading is filed as a
  ``judgment`` that names the fact it read — never as a fact.
- ``seq`` is the entry's position in the file, assigned on write.
- Hash dedupe: the SHA-256 of a message's text is kept in
  ``what.hash``; a message whose hash is already in the file is
  skipped, so filing the same RATTER log twice appends nothing.
- The file is never rewritten: filing only appends lines. Existing
  lines are byte-identical afterwards (the tests check this).
- Day close: ``file_chapter_summary`` / ``file_day_summary`` build
  per-chapter and per-day summaries deterministically from the
  already-filed facts — message counts, senders, first/last time,
  derived-kind counts, latest Watson telling confidence. Summaries
  are ``judgment`` entries labelled derived, hash-bound to the fact
  hashes + date + endpoint they read, and idempotent (re-closing a
  day appends nothing). An empty day files nothing.

Provenance lives inside ``what``, because the entry format has no
provenance fields of its own — the same shape the proven import
path uses: ``kind`` (``'scribe-observation'``), ``source``,
``endpoint``, ``sender``, ``text`` (the original, unedited),
``prompt`` (the original text), ``hash``, ``subjects`` (the chat /
conversation title, so the message lands in that chapter),
``ratter_seq`` (the independent record's position for this event),
``capture`` (where it was captured: "typed" | "bus" | "dom"),
and ``snapshotDate`` (the date it was filed).
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from .derive import DERIVED_KINDS, derive

LABELS = ("fact", "judgment", "question", "delivery")


def hash_text(text: str) -> str:
    """SHA-256 of the message text — the dedupe key."""
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()


def today_date(now: datetime | None = None) -> str:
    """Today's date, YYYY-MM-DD, in UTC: the filing stamp."""
    return (now or datetime.now(timezone.utc)).date().isoformat()


def check_entry(entry: dict) -> str | None:
    """Mirror of Curator's checkEntry: plain description or None."""
    if not isinstance(entry, dict) or isinstance(entry, list):
        return "an entry must be an object"
    when = entry.get("when")
    if not isinstance(when, str):
        return "when must be a date written as an ISO string"
    try:
        datetime.fromisoformat(when.replace("Z", "+00:00"))
    except ValueError:
        return "when must be a date written as an ISO string"
    if entry.get("label") not in LABELS:
        return f"label must be one of: {', '.join(LABELS)}"
    what = entry.get("what")
    if not isinstance(what, dict) or isinstance(what, list):
        return "what must be an object describing what happened"
    if not what:
        return "what cannot be empty"
    return None


def check_summary_date(date) -> None:
    """A summary date must be YYYY-MM-DD. Raises ValueError otherwise."""
    if not isinstance(date, str):
        raise ValueError("refusing to file a summary: date must be YYYY-MM-DD")
    try:
        parsed = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise ValueError("refusing to file a summary: date must be YYYY-MM-DD") from None
    if parsed.strftime("%Y-%m-%d") != date:
        raise ValueError("refusing to file a summary: date must be YYYY-MM-DD")


def _entry_date(when) -> str | None:
    """The YYYY-MM-DD date of an entry's ``when``, or None if unparseable."""
    if not isinstance(when, str):
        return None
    try:
        return datetime.fromisoformat(when.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return None


class CuratorFile:
    """A Curator-format K-record file, written append-only from Python."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.touch()

    def read_all(self) -> list[dict]:
        """Every entry, oldest first."""
        entries = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entries.append(json.loads(line))
        return entries

    def existing_hashes(self) -> set[str]:
        """Content hashes already filed — the dedupe set."""
        return {
            e["what"]["hash"]
            for e in self.read_all()
            if isinstance(e.get("what"), dict)
            and isinstance(e["what"].get("hash"), str)
        }

    def append(self, when: str, label: str, what: dict) -> dict:
        """Append one entry, assigning seq. Refuses malformed entries."""
        problem = check_entry({"when": when, "label": label, "what": what})
        if problem:
            raise ValueError(f"refusing to record a malformed entry: {problem}")
        existing = self.read_all()
        stored = {"seq": len(existing) + 1, "when": when, "label": label, "what": what}
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(stored) + "\n")
        return stored

    def file_observation(
        self, *, when: str, source: str, endpoint: str, sender: str,
        text: str, ratter_seq: int | None = None,
        capture: str = "dom",
    ) -> dict | None:
        """File one observed message as a fact. None when already filed.

        ``capture`` names where the observation was captured
        ("typed" | "bus" | "dom", default "dom") and is filed in
        ``what`` so every fact shows its provenance. It is an
        additive, keyword-only parameter: the day-summary work
        elsewhere in this file is untouched.
        """
        text_hash = hash_text(text)
        if text_hash in self.existing_hashes():
            return None
        return self.append(
            when,
            "fact",
            {
                "kind": "scribe-observation",
                "source": source,
                "endpoint": endpoint,
                "sender": sender,
                "text": text,
                "prompt": text,
                "hash": text_hash,
                "subjects": [endpoint],
                "ratter_seq": ratter_seq,
                "capture": capture,
                "snapshotDate": today_date(),
            },
        )

    def file_derived(self, *, when: str, kinds: list[str], matches: dict,
                     source_hash: str) -> dict:
        """File a derived reading as a judgment, naming the fact it read."""
        return self.append(
            when,
            "judgment",
            {
                "kind": "scribe-derived",
                "source": "scribe-derive",
                "text": (
                    "Derived reading (deterministic patterns, not observed): "
                    + ", ".join(f"{k} ({matches.get(k, '')})" for k in kinds)
                ),
                "prompt": "",
                "hash": hash_text(source_hash + "|" + ",".join(kinds)),
                "subjects": [],
                "reads_fact_hash": source_hash,
                "kinds": kinds,
                "snapshotDate": today_date(),
            },
        )


    def file_watson_telling(self, *, when: str, summary: str,
                            confidence: float, claims: list,
                            citations: list, investigation_id: str,
                            source_hash: str) -> dict:
        """File a Watson telling as a judgment, naming the facts it read.

        The telling is derived, never a fact: it is Watson's prose
        summary of the evidence, with its claims and citations. The
        ``hash`` binds the telling to the investigation run and the
        evidence pool it read, so a telling is never mistaken for an
        observation.
        """
        return self.append(
            when,
            "judgment",
            {
                "kind": "scribe-watson-telling",
                "source": "scribe-watson",
                "text": summary,
                "prompt": "",
                "hash": hash_text(investigation_id + "|" + source_hash),
                "subjects": [],
                "reads_fact_hash": source_hash,
                "confidence": confidence,
                "claims": claims,
                "citations": citations,
                "investigation_id": investigation_id,
                "snapshotDate": today_date(),
            },
        )


    def day_facts(self, date: str) -> dict[str, list[dict]]:
        """Facts filed on ``date``, grouped by chapter (``subjects[0]``).

        Only facts carrying a content hash are included — a summary is
        hash-bound to the facts it read, so a fact with no hash cannot
        be summarised. Chapters appear in first-seen order; facts
        within a chapter are in file order.
        """
        check_summary_date(date)
        grouped: dict[str, list[dict]] = {}
        for entry in self.read_all():
            if entry.get("label") != "fact":
                continue
            if _entry_date(entry.get("when")) != date:
                continue
            what = entry.get("what") or {}
            subjects = what.get("subjects") or []
            if not subjects or not isinstance(what.get("hash"), str):
                continue
            grouped.setdefault(subjects[0], []).append(entry)
        return grouped

    def _telling_confidences(self, date: str) -> dict[str, tuple[float, str]]:
        """Latest Watson telling (confidence, hash) per chapter, for ``date``.

        A telling carries no endpoint of its own, so it belongs to the
        chapter of the nearest preceding fact in the file: the pipeline
        files fact, derived, telling in that order per observation, and
        a telling's ``when`` is its triggering observation's ``when``.
        Later tellings overwrite earlier ones, so the value is the
        latest telling for that chapter that day.
        """
        latest: dict[str, tuple[float, str]] = {}
        current_endpoint: str | None = None
        for entry in self.read_all():
            what = entry.get("what") or {}
            if entry.get("label") == "fact":
                subjects = what.get("subjects") or []
                current_endpoint = subjects[0] if subjects else None
            elif what.get("kind") == "scribe-watson-telling":
                if current_endpoint is None:
                    continue
                if _entry_date(entry.get("when")) != date:
                    continue
                confidence = what.get("confidence")
                if isinstance(confidence, (int, float)):
                    latest[current_endpoint] = (
                        float(confidence),
                        what.get("hash", "") if isinstance(what.get("hash"), str) else "",
                    )
        return latest

    @staticmethod
    def _derived_counts(facts: list[dict]) -> dict[str, int]:
        """Derived-kind counts for filed facts, re-derived from their text.

        The summary is built from the filed facts alone, so it does not
        depend on whether derived judgments happened to be filed
        alongside them. Same deterministic patterns as the live loop.
        """
        counts = {kind: 0 for kind in DERIVED_KINDS}
        for fact in facts:
            for kind in derive((fact.get("what") or {}).get("text") or "")["kinds"]:
                counts[kind] += 1
        return counts

    def file_chapter_summary(self, *, endpoint: str, date: str) -> dict | None:
        """File one chapter's day summary as a judgment. None when empty or already filed.

        A chapter summary covers one endpoint (one chapter) for one
        date: message count, distinct senders, first/last time, counts
        of the derived kinds present, and the latest Watson telling
        confidence for that chapter if one exists. It is a ``judgment``
        labelled derived, never a fact, and its hash binds it to the
        fact hashes + date + endpoint it read — so re-closing the day
        appends nothing, and a changed record yields a new summary
        instead of rewriting the old one.
        """
        check_summary_date(date)
        if not isinstance(endpoint, str) or not endpoint:
            raise ValueError(
                "refusing to file a chapter summary: endpoint must be a non-empty string"
            )
        facts = self.day_facts(date).get(endpoint)
        if not facts:
            return None
        fact_hashes = [f["what"]["hash"] for f in facts]
        senders = sorted({f["what"].get("sender") for f in facts if f["what"].get("sender")})
        whens = [f["when"] for f in facts]
        counts = self._derived_counts(facts)
        telling = self._telling_confidences(date).get(endpoint)
        confidence = telling[0] if telling else None
        summary_hash = hash_text(
            "|".join(
                ["chapter-summary", date, endpoint, *fact_hashes,
                 json.dumps(counts, sort_keys=True), str(confidence)]
            )
        )
        if summary_hash in self.existing_hashes():
            return None
        telling_line = (
            f"; latest Watson telling confidence {confidence}"
            if confidence is not None
            else "; no Watson telling filed"
        )
        what = {
            "kind": "scribe-chapter-summary",
            "source": "scribe-day-close",
            "text": (
                f"Chapter summary for {endpoint!r} on {date}: "
                f"{len(facts)} messages from {len(senders)} sender(s) "
                f"({', '.join(senders)}), first {min(whens)}, last {max(whens)}; "
                f"appointments {counts['appointment']}, "
                f"invitations {counts['invitation']}, "
                f"commitments {counts['commitment']}{telling_line}."
            ),
            "prompt": "",
            "hash": summary_hash,
            "subjects": [endpoint],
            "reads_fact_hashes": fact_hashes,
            "date": date,
            "endpoint": endpoint,
            "message_count": len(facts),
            "senders": senders,
            "first_when": min(whens),
            "last_when": max(whens),
            "derived_counts": counts,
            "watson_confidence": confidence,
            "snapshotDate": today_date(),
        }
        if telling is not None:
            what["reads_telling_hash"] = telling[1]
        return self.append(f"{date}T23:59:59Z", "judgment", what)

    def file_day_summary(self, *, date: str) -> dict | None:
        """File one day's summary as a judgment. None when empty or already filed.

        Covers every chapter with facts that day: the chapter list with
        message counts, total facts, and day totals of the derived
        kinds. Same contract as the chapter summary — a ``judgment``
        labelled derived, hash-bound to the day's fact hashes + date,
        idempotent on re-close.
        """
        check_summary_date(date)
        grouped = self.day_facts(date)
        if not grouped:
            return None
        chapters = [
            {"endpoint": endpoint, "message_count": len(facts)}
            for endpoint, facts in sorted(grouped.items())
        ]
        all_facts = [fact for facts in grouped.values() for fact in facts]
        fact_hashes = sorted(f["what"]["hash"] for f in all_facts)
        counts = self._derived_counts(all_facts)
        summary_hash = hash_text(
            "|".join(
                ["day-summary", date, *fact_hashes,
                 json.dumps(counts, sort_keys=True)]
            )
        )
        if summary_hash in self.existing_hashes():
            return None
        chapter_line = "; ".join(
            f"{c['endpoint']}: {c['message_count']}" for c in chapters
        )
        return self.append(
            f"{date}T23:59:59Z",
            "judgment",
            {
                "kind": "scribe-day-summary",
                "source": "scribe-day-close",
                "text": (
                    f"Day summary for {date}: {len(chapters)} chapters, "
                    f"{len(all_facts)} messages ({chapter_line}); "
                    f"appointments {counts['appointment']}, "
                    f"invitations {counts['invitation']}, "
                    f"commitments {counts['commitment']}."
                ),
                "prompt": "",
                "hash": summary_hash,
                "subjects": sorted(grouped),
                "reads_fact_hashes": fact_hashes,
                "date": date,
                "chapters": chapters,
                "total_facts": len(all_facts),
                "derived_counts": counts,
                "snapshotDate": today_date(),
            },
        )


def file_ratter_log(log_entries: list, curator_path: str | Path,
                    derive_fn=None) -> dict:
    """File RATTER entries into a Curator K-record. Idempotent.

    Returns {"appended": n, "skipped": n, "judgments": n}.
    Filing the same log twice appends nothing the second time.
    """
    store = CuratorFile(curator_path)
    appended = skipped = judgments = 0
    for entry in log_entries:
        entry = entry if isinstance(entry, dict) else entry.to_dict()
        filed = store.file_observation(
            when=entry["when"],
            source=entry["source"],
            endpoint=entry["endpoint"],
            sender=entry["sender"],
            text=entry["text"],
            ratter_seq=entry["seq"],
            # RATTER entries carry capture in the envelope payload;
            # entries filed before capture existed default to "dom".
            capture=entry.get("capture", "dom"),
        )
        if filed is None:
            skipped += 1
            continue
        appended += 1
        if derive_fn is not None:
            reading = derive_fn(entry["text"])
            if reading.get("kinds"):
                store.file_derived(
                    when=entry["when"],
                    kinds=reading["kinds"],
                    matches=reading.get("matches", {}),
                    source_hash=hash_text(entry["text"]),
                )
                judgments += 1
    return {"appended": appended, "skipped": skipped, "judgments": judgments}
