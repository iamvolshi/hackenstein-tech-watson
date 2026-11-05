"""ELLE — the learning loop. Derived lessons, actually derived.

This is the REAL ELLE engine, vendored verbatim at ``elle/``
(volshi-ai/ELLE @ 792b2de — see ``elle/PROVENANCE.md``), driven
through its ``SlowPathCoordinator``. It replaces the minimal port
that used to live in this file (v0.4).

Rules (Darren's ELLE doctrine):
- ELLE listens and reads only. She never rewrites a chapter, a pool,
  or the K-record. A lesson is derived, labelled derived, and
  appended separately. Old versions stay visible.
- A lesson is a framework about the user — a higher reasoning
  framework the machine applies to itself — not a preference file
  and not a personnel file.

What is real here: every candidate thesis runs as a progression
turn through the coordinator — the turn becomes an immutable Event,
prior occurrences of the same thesis arrive as Developmental
Observations, the coordinator accumulates the parcel, computes the
deterministic signal profile (recurrence, frequency), and holds the
thesis as Gossip. The thesis candidates themselves still come from
the same deterministic patterns the minimal port used:
- Preference: "I like / love / prefer / hate ..." in a user turn
  becomes a lesson naming the preference and who holds it.
- Repetition: a content word coming up in 3+ distinct user turns
  becomes a lesson that the topic recurs.
- Correction: a user turn that corrects the bot ("no, ...",
  "I meant ...", "actually ...") becomes a lesson quoting the
  correction, so the machine does not repeat the mistake.
A lesson forms when the coordinator's own numbers say so: a
preference or correction thesis on first sight; a repetition thesis
when the measured ``recurrence_count`` reaches 2 (the third
distinct turn). A lesson is derived once: derive() dedupes against
every lesson already in the log, so a restart does not re-derive
the same lesson and the log never fills with copies.

What is NOT wired: the CognitiveProvider. The coordinator runs with
no provider, so no judgment ever fires and no Rule ever forms —
same as the minimal v1, and none is claimed. Gossip stays GRAY.
The judgment socket is real ELLE's, not a stub: wire a provider
and the keyword ladder maps its reply (REJECTED -> discard,
CONCLUDED -> form Rule). Until then, lessons are derived by the
deterministic signals only.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

# Real ELLE lives vendored in this repo. Its src/ goes first on the
# path so `import elle` finds the vendored engine, never anything
# installed site-wide.
_ROOT = Path(__file__).resolve().parents[2]
_ELLE_SRC = _ROOT / "elle" / "src"
if str(_ELLE_SRC) not in sys.path:
    sys.path.insert(0, str(_ELLE_SRC))

from elle.domain.event import Event  # noqa: E402
from elle.domain.observation import DevelopmentalObservation  # noqa: E402
from elle.domain.scope import RuleScope  # noqa: E402
from elle.learning.slow_path import SlowPathCoordinator  # noqa: E402

# Words too common to count as a recurring topic.
_STOPWORDS = frozenset({
    "that", "this", "with", "about", "there", "here", "when", "what",
    "have", "been", "were", "your", "you", "just", "like", "really",
    "going", "think", "know", "want", "said", "says", "tell", "much",
    "more", "some", "then", "than", "them", "they", "from", "into",
    "over", "under", "after", "before", "again", "still", "also",
})

_PREFERENCE = re.compile(
    r"\bi\s+(like|love|prefer|hate|enjoy|adore|dislike)\b\s+(.{1,80})",
    re.IGNORECASE,
)
_CORRECTION = re.compile(
    r"^\s*(no[,! ]|actually[, ]|i meant\b|not that\b|wrong\b)",
    re.IGNORECASE,
)
_WORD = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class ElleLesson:
    """One derived lesson. Labelled derived, never record."""

    text: str
    day: int
    tick: int
    source: str = "explicit"


class ElleEngine:
    """ELLE learning-loop port, over the real coordinator. Append-only, derived only."""

    def __init__(self, log_path: Path | None = None) -> None:
        self._log_path = log_path
        self._lessons: list[str] = []
        self._known: set[str] = set()
        # Real ELLE: one coordinator, no CognitiveProvider (no judgment,
        # no Rule ever forms), project scope for this Scribe run.
        self._coordinator = SlowPathCoordinator()
        self._scope = RuleScope.project("scribe")
        # Gossip per thesis, carried across derive() calls so the
        # coordinator updates the same gossip instead of starting over.
        self._gossip: dict = {}
        if log_path is not None and log_path.is_file():
            for line in log_path.read_text(encoding="utf-8").splitlines():
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                text = str(entry.get("text", ""))
                if text:
                    self._lessons.append(text)
                    self._known.add(text.lower())

    def derive(
        self, *, history: list[dict], day: int, tick: int,
    ) -> list[str]:
        """Derive new lessons from conversation turns.

        `history` is turn dicts (role/content/author_name/day/tick),
        newest last. Each candidate thesis runs one progression turn
        through real ELLE; a lesson forms only when the coordinator's
        own signal profile says so. Returns only lessons derived for
        the first time — and appends each one to the lessons log,
        labelled derived, with its provenance. Nothing already
        derived is derived again.
        """
        user_turns = [
            t for t in history
            if str(t.get("role", "")) == "user"
            and str(t.get("content", "")).strip()
        ]
        # Candidate theses per turn, in first-appearance order, with
        # how many distinct turns produced each one.
        candidates: list[tuple[str, str]] = []  # (text, rule)
        for turn in user_turns:
            content = str(turn["content"]).strip()
            author = str(turn.get("author_name", "") or "the user")
            pref = _PREFERENCE.search(content)
            if pref:
                verb, obj = pref.group(1).lower(), pref.group(2).strip(" .!?,;")
                candidates.append(
                    (f"{author} {verb}s {obj}", "preference")
                )
            if _CORRECTION.search(content):
                candidates.append(
                    (f"{author} corrected the record: {content[:120]}",
                     "correction")
                )
        counts: Counter[str] = Counter()
        for turn in user_turns:
            words = {
                w for w in _WORD.findall(str(turn["content"]).lower())
                if len(w) > 3 and w not in _STOPWORDS
            }
            counts.update(words)
        # Occurrences per thesis text, across distinct turns. A
        # preference/correction thesis occurs once per turn that states
        # it; a repetition thesis occurs once per turn containing the
        # word (the candidate is built once, but it represents all
        # those turns).
        occurrences: Counter[str] = Counter(text for text, _ in candidates)
        for word, count in counts.items():
            if count >= 3:
                text = f"'{word}' comes up often — a recurring topic"
                candidates.append((text, "repetition"))
                occurrences[text] = count
        seen_order: list[tuple[str, str]] = []
        seen_texts: set[str] = set()
        for text, rule in candidates:
            if text in seen_texts:
                continue
            seen_texts.add(text)
            seen_order.append((text, rule))
        new: list[str] = []
        for text, rule in seen_order:
            if text.lower() in self._known:
                continue
            # Prior occurrences of this thesis arrive as observations;
            # recurrence_count is exactly how many came before this one.
            prior = occurrences[text] - 1
            observations = [
                DevelopmentalObservation(
                    event_type="chat_message",
                    scope=self._scope,
                    payload={"content": text, "thesis": text},
                    sequence_number=i,
                )
                for i in range(prior)
            ]
            latest = user_turns[-1]
            event = Event.create(
                "chat_message",
                payload={
                    "content": str(latest.get("content", "")),
                    "thesis": text,
                },
                metadata={"day": day, "tick": tick},
            )
            result = self._coordinator.run_progression_turn(
                event=event,
                scope=self._scope,
                thesis=text,
                observations=observations,
                existing_gossip=self._gossip.get(text),
            )
            self._gossip[text] = result.gossip
            # A preference or correction forms on first sight; a
            # repetition forms only when ELLE measures recurrence 2+
            # (third distinct turn). Rule stays None — no provider.
            if rule in ("preference", "correction"):
                forms = True
            else:
                forms = result.signal_profile.recurrence_count >= 2
            if not forms:
                continue
            self._known.add(text.lower())
            self._lessons.append(text)
            new.append(text)
            self._write(ElleLesson(text=text, day=day, tick=tick, source=f"derived:{rule}"))
        return new

    def lessons(self) -> list[str]:
        """Lessons derived so far (loaded from disk + this run)."""
        return list(self._lessons)

    def append_lesson(self, lesson: ElleLesson) -> None:
        """Append one explicitly-derived lesson, labelled derived."""
        if lesson.text.lower() in self._known:
            return
        self._known.add(lesson.text.lower())
        self._lessons.append(lesson.text)
        self._write(lesson)

    def _write(self, lesson: ElleLesson) -> None:
        if self._log_path is None:
            return
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(
            {
                "text": lesson.text,
                "day": lesson.day,
                "tick": lesson.tick,
                "source": lesson.source,
                "kind": "derived",
            },
            sort_keys=True,
        )
        with self._log_path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")


# Backwards-compatible name: the live bot called it ElleSocket.
ElleSocket = ElleEngine
