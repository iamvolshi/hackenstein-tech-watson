"""Delivery beat splitting helpers."""

from __future__ import annotations

import re


def split_into_beats(text: str, max_chars: int = 280) -> list[str]:
    cleaned = (text or "").strip()
    if not cleaned:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", cleaned) if p.strip()]
    beats: list[str] = []
    for paragraph in paragraphs:
        if len(paragraph) <= max_chars:
            beats.append(paragraph)
        else:
            beats.extend(_split_long_paragraph(paragraph, max_chars))
    return beats


def _split_long_paragraph(paragraph: str, max_chars: int) -> list[str]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", paragraph) if s.strip()]
    if not sentences:
        return [paragraph]

    beats: list[str] = []
    current = ""
    for sentence in sentences:
        if not current:
            current = sentence
        elif len(current) + 1 + len(sentence) <= max_chars:
            current = f"{current} {sentence}"
        else:
            beats.append(current)
            current = sentence
    if current:
        beats.append(current)
    return beats
