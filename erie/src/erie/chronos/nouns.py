"""Chronos noun discovery.

CHRONOS-003 — the first learning capability. Discovery establishes what
exists within an organization's knowledge:

  "What exists?"

Discovery is fully deterministic:

- candidates are extracted by fixed rules (quoted phrases, capitalized
  sequences, sentence-initial filtering) — never by probabilistic ranking
- canonical naming normalizes every candidate to a stable identity
- occurrence counts are deterministic observations of the source content and
  are informational only — they never imply confidence or importance
- every discovered noun begins at knowledge maturity 1: it exists, nothing
  more — no relationships, no verbs, no timeline, no semantic understanding

Each discovered noun becomes a canonical :class:`KnowledgeObject` in the
world. Repeated synchronization adds newly discovered nouns, updates
occurrence counts, preserves identities, and never recreates unchanged nouns.

No verbs, relationships, events, timelines, semantic neighborhoods, meaning,
or reasoning are discovered here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from erie.chronos.exceptions import ChronosCompositionError
from erie.chronos.identity import canonical_concept_id, normalize_object_key
from erie.chronos.lifecycle import (
    admit_object,
    mark_synced,
    record_evidence,
    record_occurrences,
)
from erie.chronos.models import ChronosWorld, KnowledgeObject
from erie.chronos.ontology import is_canonical_concept_id

__all__ = [
    "CONCEPT_KEYWORD_RULES",
    "NounCandidate",
    "classify_concept",
    "discover_nouns",
    "sync_nouns",
]

# Ordered keyword rules: the first matching rule classifies the candidate.
# Order is deliberate (more specific concepts first) and deterministic.
CONCEPT_KEYWORD_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "collection",
        ("collection", "archive", "library", "repository", "folder", "catalog",
         "catalogue", "dataset"),
    ),
    (
        "artifact",
        ("document", "report", "record", "memo", "manual", "invoice", "receipt",
         "specification", "spec", "agenda", "minutes", "draft", "file", "plan"),
    ),
    (
        "system",
        ("system", "platform", "application", "software", "database", "api",
         "server", "infrastructure", "dashboard", "portal"),
    ),
    (
        "product",
        ("product", "sku", "merchandise"),
    ),
    (
        "service",
        ("service", "helpline"),
    ),
    (
        "policy",
        ("policy", "policies", "regulation", "regulations", "compliance",
         "guideline", "guidelines", "handbook", "standard", "standards",
         "code of conduct"),
    ),
    (
        "process",
        ("process", "procedure", "workflow", "protocol", "playbook", "checklist"),
    ),
    (
        "asset",
        ("asset", "contract", "agreement", "license", "licence", "equipment",
         "inventory", "property", "lease", "trademark", "patent"),
    ),
    (
        "place",
        ("headquarters", "location", "office", "plant", "warehouse", "facility",
         "site", "campus", "store", "branch"),
    ),
    (
        "person",
        ("person", "people", "ceo", "cfo", "cto", "manager", "director",
         "founder", "employee", "staff", "officer", "executive", "owner",
         "president", "chairman"),
    ),
    (
        "organization",
        ("organization", "organisation", "company", "corporation", "firm",
         "agency", "department", "division", "group", "partnership",
         "corp", "bank", "hospital", "university"),
    ),
    (
        "capability",
        ("capability", "competency", "expertise", "skill set", "skill"),
    ),
    (
        "business_domain",
        ("business domain", "domain", "industry", "business unit", "line of business"),
    ),
    (
        "knowledge_domain",
        ("knowledge domain", "knowledge", "topic", "subject area", "discipline", "field"),
    ),
    (
        "event",
        ("event", "incident", "meeting", "launch", "release", "outage",
         "conference", "workshop", "campaign"),
    ),
)

# Common English function words — never noun candidates.
_STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "a", "an", "and", "or", "but", "if", "then", "else", "when",
        "while", "of", "to", "in", "on", "at", "by", "for", "with", "without",
        "from", "into", "over", "under", "about", "between", "after", "before",
        "during", "this", "that", "these", "those", "it", "its", "he", "she",
        "they", "we", "you", "i", "our", "their", "his", "her", "my", "your",
        "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
        "do", "does", "did", "will", "would", "can", "could", "should", "shall",
        "may", "might", "must", "not", "no", "yes", "so", "very", "just", "also",
        "as", "per", "etc", "via", "vs", "eg", "ie", "new", "all", "any", "each",
        "every", "more", "most", "other", "some", "such", "only", "own", "same",
        "too", "up", "down", "out", "off", "s", "t", "d", "ll", "re", "ve",
    }
)

# Words that almost always begin sentences or clauses — skipped as
# single-word candidates even when capitalized.
_SENTENCE_INITIAL_WORDS: frozenset[str] = frozenset(
    {
        "the", "a", "an", "this", "that", "these", "those", "our", "their",
        "his", "her", "my", "your", "its", "we", "they", "it", "he", "she",
        "i", "you", "in", "on", "at", "by", "for", "with", "per", "new", "all",
        "any", "each", "every", "more", "most", "other", "some", "such", "only",
    }
)

_QUOTED_RE = re.compile(r'"([^"\n]+)"')
_CAPITALIZED_SEQUENCE_RE = re.compile(
    r"\b[A-Z][A-Za-z0-9&'-]*(?:\s+[A-Z][A-Za-z0-9&'-]*){1,}\b"
)
_SINGLE_CAPITALIZED_RE = re.compile(r"\b[A-Z][a-z]{2,}\b")
_NUMERIC_ONLY_RE = re.compile(r"^\d+$")


def _count_occurrences(content: str, canonical: str) -> int:
    """Count non-overlapping whole-token occurrences deterministically.

    ``content`` is the lowercased source text and ``canonical`` a normalized
    candidate key. The haystack is whitespace-collapsed first so candidates
    normalized from multi-space source text ("Acme  Corp" → "acme corp") are
    still countable. Whitespace alone is not treated as a boundary: a phrase
    edge counts as an occurrence boundary only when the adjacent source
    character is not a word character (letter, digit, or underscore), so
    ``"acme corp"`` is counted in ``"acme corp X"`` and ``"acme corp."`` but
    not inside ``"acme corporations"`` or ``"xacme corp"``.
    """
    haystack = " ".join(content.split())
    if not canonical:
        return 0
    pattern = r"(?<![0-9A-Za-z_])" + re.escape(canonical) + r"(?![0-9A-Za-z_])"
    return len(re.findall(pattern, haystack))


@dataclass(frozen=True)
class NounCandidate:
    """A single discovered noun candidate.

    ``canonical_name`` is the normalized identity (also the object key);
    ``display_name`` preserves original casing; ``concept_id`` is the
    deterministic ontology classification (empty when unclassified);
    ``occurrence_count`` is the deterministic observed count in the source.
    """

    canonical_name: str
    display_name: str = ""
    concept_id: str = ""
    occurrence_count: int = 1

    def __post_init__(self) -> None:
        if not self.canonical_name or not str(self.canonical_name).strip():
            raise ValueError("NounCandidate.canonical_name is required.")
        if self.occurrence_count < 1:
            raise ValueError(
                f"NounCandidate.occurrence_count must be >= 1, got {self.occurrence_count}."
            )


def _normalize_phrase(phrase: str) -> str:
    return re.sub(r"\s+", " ", phrase.lower().strip())


def _is_sentence_initial(content: str, start: int) -> bool:
    head = content[:start].rstrip()
    if not head:
        return True
    return head[-1] in ".!?;:"


def _extract_phrases(content: str) -> list[str]:
    """Extract candidate phrases by deterministic rules."""
    phrases: list[str] = []

    for match in _QUOTED_RE.finditer(content):
        phrases.append(match.group(1))

    for match in _CAPITALIZED_SEQUENCE_RE.finditer(content):
        words = match.group(0).split()
        while words and words[0].lower() in _SENTENCE_INITIAL_WORDS:
            words = words[1:]
        if len(words) >= 2:
            phrases.append(" ".join(words))

    for match in _SINGLE_CAPITALIZED_RE.finditer(content):
        word = match.group(0)
        if word.lower() in _SENTENCE_INITIAL_WORDS:
            continue
        if _is_sentence_initial(content, match.start()):
            continue
        phrases.append(word)

    return phrases


def _is_candidate_phrase(canonical: str) -> bool:
    if len(canonical) < 2:
        return False
    if _NUMERIC_ONLY_RE.match(canonical):
        return False
    tokens = canonical.split()
    if not tokens:
        return False
    if all(token in _STOPWORDS for token in tokens):
        return False
    return True


def classify_concept(name: str) -> str:
    """Deterministically classify a candidate into an ontology concept.

    The first matching keyword rule wins. Returns "" (unclassified) when no
    rule matches. Never probabilistic.
    """
    canonical = normalize_object_key(name)
    if not canonical:
        return ""
    for concept_name, keywords in CONCEPT_KEYWORD_RULES:
        for keyword in keywords:
            if keyword in canonical:
                return canonical_concept_id(concept_name)
    return ""


def discover_nouns(content: str | None) -> tuple[NounCandidate, ...]:
    """Deterministically discover noun candidates in source content.

    Returns candidates ordered by canonical name, deduplicated, each with a
    deterministic occurrence count (informational only).
    """
    if content is None:
        raise ChronosCompositionError("Content is required for noun discovery.")
    if not content.strip():
        return ()

    lowered = content.lower()
    display_names: dict[str, str] = {}

    for phrase in _extract_phrases(content):
        canonical = _normalize_phrase(phrase)
        if not _is_candidate_phrase(canonical):
            continue
        if canonical in display_names:
            continue
        display_names[canonical] = phrase.strip()

    candidates = tuple(
        NounCandidate(
            canonical_name=canonical,
            display_name=display_name,
            concept_id=classify_concept(canonical),
            occurrence_count=_count_occurrences(lowered, canonical),
        )
        for canonical, display_name in sorted(display_names.items())
    )
    return candidates


def _find_object_by_key(world: ChronosWorld, object_key: str) -> KnowledgeObject | None:
    """Return the object with ``object_key`` in the world, or None."""
    for obj in world.objects:
        if obj.object_key == object_key:
            return obj
    return None


def sync_nouns(
    world: ChronosWorld,
    candidates: Iterable[NounCandidate] | None,
) -> ChronosWorld:
    """Synchronize discovered nouns into a world (incremental, immutable).

    New nouns are admitted (maturity 1, classified, occurrence-counted);
    existing nouns get their occurrence count updated; unchanged nouns are
    never recreated. Every touched noun is marked synchronized afterwards, so
    the world ends with a consistent registry.

    Repeated synchronization with identical candidates is a no-op.
    """
    if world is None:
        raise ChronosCompositionError("Cannot synchronize nouns into a None world.")

    if not candidates:
        return world

    by_name: dict[str, NounCandidate] = {}
    for candidate in candidates:
        if candidate is None:
            raise ChronosCompositionError("A noun candidate must not be None.")
        if not candidate.canonical_name or not str(candidate.canonical_name).strip():
            raise ChronosCompositionError(
                "A noun candidate must have a canonical name."
            )
        if candidate.concept_id and not is_canonical_concept_id(candidate.concept_id):
            raise ChronosCompositionError(
                f"Concept {candidate.concept_id!r} is not a canonical ontology concept."
            )
        if candidate.occurrence_count < 1:
            raise ChronosCompositionError(
                f"Occurrence count must be >= 1, got {candidate.occurrence_count}."
            )
        existing = by_name.get(candidate.canonical_name)
        if existing is None:
            by_name[candidate.canonical_name] = candidate
        else:
            by_name[candidate.canonical_name] = NounCandidate(
                canonical_name=existing.canonical_name,
                display_name=existing.display_name,
                concept_id=existing.concept_id,
                occurrence_count=(
                    existing.occurrence_count + candidate.occurrence_count
                ),
            )

    touched: list[str] = []
    for canonical_name, candidate in sorted(by_name.items()):
        current = _find_object_by_key(world, canonical_name)

        if current is None:
            world = admit_object(
                world,
                canonical_name,
                concept=candidate.concept_id or None,
                display_name=candidate.display_name,
                occurrence_count=candidate.occurrence_count,
                maturity=1,
                evidence_count=1,
                content="",
            )
            admitted = _find_object_by_key(world, canonical_name)
            assert admitted is not None  # admit_object guarantees the key exists
            touched.append(admitted.object_id)
        else:
            delta = candidate.occurrence_count - current.occurrence_count
            if delta > 0:
                world = record_occurrences(world, current.object_id, delta)
                world = record_evidence(world, current.object_id, 1)
                touched.append(current.object_id)

    for object_id in sorted(touched):
        world = mark_synced(world, object_id)

    return world
