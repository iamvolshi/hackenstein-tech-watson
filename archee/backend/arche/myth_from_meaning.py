"""Build myth structures from meaning output."""

from __future__ import annotations

from .meaning import MeaningRecord, MythRecord, create_myth_record


def build_myth_record_from_meaning(meaning: MeaningRecord) -> MythRecord:
    """Build a candidate myth record from a meaning record."""
    return create_myth_record(
        meaning.statement,
        confidence=meaning.confidence,
        evidence_ids=[meaning.meaning_id],
        metadata={
            **meaning.metadata,
            "source": meaning.metadata.get("source", "meaning_record"),
            "myth_source": "meaning_record",
            "meaning_id": meaning.meaning_id,
            "theme": meaning.theme,
            "strength": meaning.strength,
        },
    )


def build_myth_records_from_meanings(meanings: list[MeaningRecord]) -> list[MythRecord]:
    """Build candidate myth records from meaning records."""
    return [build_myth_record_from_meaning(meaning) for meaning in meanings]
