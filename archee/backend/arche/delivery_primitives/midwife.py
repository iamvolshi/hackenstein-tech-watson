"""Midwife delivery organ."""

from __future__ import annotations

from ..delivery_policy import DeliveryPolicy


class Midwife:
    """Bring candidate language into readable form."""

    def shape(self, raw_text: str, *, policy: DeliveryPolicy | None = None) -> str:
        text = (raw_text or "").strip()
        if not text:
            return ""
        lines = [line.strip() for line in text.splitlines()]
        cleaned = "\n".join(line for line in lines if line)
        return cleaned.strip()
