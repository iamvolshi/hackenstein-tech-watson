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

Provenance lives inside ``what``, because the entry format has no
provenance fields of its own — the same shape the proven import
path uses: ``kind`` (``'scribe-observation'``), ``source``,
``endpoint``, ``sender``, ``text`` (the original, unedited),
``prompt`` (the original text), ``hash``, ``subjects`` (the chat /
conversation title, so the message lands in that chapter),
``ratter_seq`` (the independent record's position for this event),
and ``snapshotDate`` (the date it was filed).
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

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
    ) -> dict | None:
        """File one observed message as a fact. None when already filed."""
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
