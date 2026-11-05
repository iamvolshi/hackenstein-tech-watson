"""MetroGnome delivery organ."""

from __future__ import annotations

from ..delivery_policy import DeliveryPolicy
from .beat import DeliveryBeat
from .splitting import split_into_beats


class MetroGnome:
    """Convert shaped text into paced beats."""

    def make_beats(self, text: str, *, policy: DeliveryPolicy) -> list[DeliveryBeat]:
        chunks = split_into_beats(text, max_chars=policy.max_chars_per_beat)
        return [DeliveryBeat(text=chunk, index=index) for index, chunk in enumerate(chunks)]
