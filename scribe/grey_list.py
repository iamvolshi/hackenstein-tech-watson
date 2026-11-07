"""ELLE's grey list — what the record does not settle, kept grey.

Plain words: during a normal turn ELLE never calls a model.
She just files the uncertain things — the not-known, the
unverified, the gossip, the claims the record cannot settle
— in a list, and leaves them there. Not-knowing is a
first-class object: registered and visible, never filled
with a plausible guess.

Once a day, maybe, one reasoning pass goes over the whole
list in a single call to ELLE's super-reasoning model
(``OPENROUTER_MODEL_ELLE``) and judges each item: settled
into a derived lesson, or stays grey. The pass is explicit
— a named call, never per turn, never on a timer. An empty
list means no call at all, cost zero. The pass never
retries and never fans out per item: one call, one list.

Both files are append-only JSONL, in the data dir, like the
rest of Scribe's records. Lines are never rewritten: a grey
item is added once, and a pass record marks which items it
settled. A settled item leaves the open list; what stays
grey stays on it. Conclusions are filed as derived lessons
— labelled derived, never as facts — and the pass record
carries what it cost (tokens in/out, dollars) in plain
numbers, so Darren can see what each day's pass spent.
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

from backend.arche.providers.base import ProviderRequest

from .openrouter_provider import cost_usd
from .peep_adapter import utcnow_iso

GREY_LIST_FILE = "grey-list.jsonl"
GREY_PASSES_FILE = "grey-passes.jsonl"

# One verdict line per item, exactly this shape. The pass
# prompt asks for it; the parser only trusts lines that
# match it, and anything unmentioned stays grey.
SETTLED_RE = re.compile(r"^SETTLED:\s*(\S+)\s*[-—]\s*(.+?)\s*$")
STAYS_GREY_RE = re.compile(r"^STAYS GREY:\s*(\S+)\s*[-—]\s*(.+?)\s*$")

SYSTEM_PROMPT = (
    "You are reasoning over a list of uncertain items — things "
    "the record does not settle: not-known, unverified, gossip, "
    "unproven claims. For each item, reply exactly one line in "
    "one of these two shapes, nothing else:\n"
    "SETTLED: <id> - <the lesson, one line>\n"
    "STAYS GREY: <id> - <why it cannot be settled, one line>\n"
    "A lesson is a derived judgment, never a fact. Do not invent "
    "facts, do not fill a gap with a plausible guess. If you "
    "cannot settle an item, say it stays grey. Items you do not "
    "mention stay grey."
)


class GreyList:
    """The grey list for one data dir: add, list open, reason once a day."""

    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._list_path = self.data_dir / GREY_LIST_FILE
        self._passes_path = self.data_dir / GREY_PASSES_FILE

    # -- filing -------------------------------------------------------

    def _append(self, path: Path, line: dict) -> None:
        """Append one JSON line. Lines are never rewritten."""
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(line, sort_keys=True) + "\n")

    def _read_lines(self, path: Path) -> list[dict]:
        if not path.is_file():
            return []
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
        return rows

    def add(self, text: str, source: str, day=None, tick=None) -> dict:
        """File one grey item. No model call — just the filing.

        The same unresolved text is filed once: adding it
        again returns the item already on the list, with
        ``already_listed`` set, instead of piling up a
        duplicate. ``source`` says where it came from
        ("talk", "elle", ...); ``day``/``tick`` place it in
        the record when known.
        """
        if not isinstance(text, str) or not text.strip():
            raise ValueError("a grey item needs some text")
        text = text.strip()
        for item in self.open_items():
            if item["text"] == text:
                return dict(item, already_listed=True)
        item = {
            "type": "grey-item",
            "id": uuid.uuid4().hex,
            "text": text,
            "source": source,
            "day": day,
            "tick": tick,
            "status": "grey",
            "when": utcnow_iso(),
        }
        self._append(self._list_path, item)
        return dict(item, already_listed=False)

    def _settled_ids(self) -> set[str]:
        """Item ids a past pass settled — from the pass records."""
        settled = set()
        for record in self._read_lines(self._passes_path):
            for verdict in record.get("verdicts", []):
                if verdict.get("status") == "settled":
                    settled.add(verdict.get("id"))
        return settled

    def open_items(self) -> list[dict]:
        """The grey items still open, oldest first."""
        settled = self._settled_ids()
        return [
            row for row in self._read_lines(self._list_path)
            if row.get("type") == "grey-item"
            and row.get("id") not in settled
        ]

    def passes(self) -> list[dict]:
        """Every reasoning pass on record, oldest first."""
        return self._read_lines(self._passes_path)

    # -- the once-a-day pass ------------------------------------------

    def reason_over(self, provider) -> dict:
        """One reasoning pass over the open grey list. Exactly one call.

        ``provider`` is ELLE's OpenRouter provider (never None —
        a missing provider raises plainly instead of faking a
        pass). An empty list makes no call at all and costs
        zero. Otherwise one batched call over the whole list,
        and the pass record — verdicts, derived lessons, tokens,
        dollars — is appended to the passes file. Items the
        model does not mention stay grey.
        """
        if provider is None:
            raise ValueError(
                "no ELLE model socket — set OPENROUTER_API_KEY "
                "in the environment to reason over the grey list"
            )
        items = self.open_items()
        if not items:
            return {
                "called": False,
                "model": provider.model,
                "items_considered": 0,
                "settled": [],
                "stayed_grey": [],
                "lessons": [],
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "cost_usd": 0.0,
                "reason": "grey list empty — no call, cost zero",
            }
        numbered = "\n".join(
            f"{item['id']}: {item['text']}" for item in items
        )
        prompt = (
            "Here is today's grey list — one uncertain item per "
            "line, each with its id:\n"
            f"{numbered}\n"
            "Judge each item, one line per item."
        )
        response = provider.generate(ProviderRequest(
            packet_id=f"grey-pass-{uuid.uuid4().hex[:8]}",
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
        ))
        usage = getattr(provider, "last_usage", {}) or {}
        prompt_tokens = usage.get("prompt_tokens", 0)
        completion_tokens = usage.get("completion_tokens", 0)
        verdicts = self._parse_verdicts(response.content, items)
        lessons = [
            {
                "item_id": verdict["id"],
                "lesson": verdict["lesson"],
                "derived": True,
            }
            for verdict in verdicts
            if verdict["status"] == "settled"
        ]
        record = {
            "type": "grey-pass",
            "when": utcnow_iso(),
            "model": provider.model,
            "items_considered": [item["id"] for item in items],
            "verdicts": verdicts,
            "lessons": lessons,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "cost_usd": (
                round(cost, 6)
                if (cost := cost_usd(provider.model, usage)) is not None
                else None
            ),
        }
        self._append(self._passes_path, record)
        return {
            "called": True,
            "model": provider.model,
            "items_considered": len(items),
            "settled": [v["id"] for v in verdicts if v["status"] == "settled"],
            "stayed_grey": [v["id"] for v in verdicts if v["status"] == "grey"],
            "lessons": lessons,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "cost_usd": record["cost_usd"],
        }

    def _parse_verdicts(self, content: str, items: list[dict]) -> list[dict]:
        """The model's verdict lines, one per item it judged.

        Only lines in the asked-for shape count, and only for
        ids on the list. Anything the model did not mention
        stays grey — silence is never read as settled.
        """
        by_id = {item["id"]: item for item in items}
        judged: dict[str, dict] = {}
        for line in (content or "").splitlines():
            line = line.strip()
            match = SETTLED_RE.match(line)
            if match and match.group(1) in by_id:
                judged[match.group(1)] = {
                    "id": match.group(1),
                    "status": "settled",
                    "lesson": match.group(2),
                }
                continue
            match = STAYS_GREY_RE.match(line)
            if match and match.group(1) in by_id:
                judged[match.group(1)] = {
                    "id": match.group(1),
                    "status": "grey",
                    "reason": match.group(2),
                }
        verdicts = []
        for item in items:
            verdict = judged.get(item["id"])
            if verdict is None:
                verdict = {
                    "id": item["id"],
                    "status": "grey",
                    "reason": "the model did not judge this item",
                }
            verdicts.append(verdict)
        return verdicts
