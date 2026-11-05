"""Delivery Room coordinator."""

from __future__ import annotations

from typing import Any

from ..delivery_policy import DeliveryPolicy, build_delivery_policy
from .beat import DeliveryBeat
from .cache import ExpressionCache
from .gate import ExpressionGate
from .metrognome import MetroGnome
from .midwife import Midwife
from .receipt import DeliveryReceipt
from .sideplate import SidePlate
from .states import GateState, InterruptionPriority
from .thought import DeliveryThought


class DeliveryRoom:
    """Coordinate Midwife, MetroGnome, ExpressionGate, Cache, and SidePlate."""

    def __init__(self) -> None:
        self.midwife = Midwife()
        self.metrognome = MetroGnome()
        self.gate = ExpressionGate()
        self.cache = ExpressionCache()
        self.sideplate = SidePlate()
        self.receipts: list[DeliveryReceipt] = []

    def prepare(
        self,
        *,
        raw_text: str,
        source_packet_id: str | None = None,
        policy: DeliveryPolicy | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> DeliveryThought:
        policy = policy or build_delivery_policy()
        shaped = self.midwife.shape(raw_text, policy=policy)
        thought = DeliveryThought(
            source_packet_id=source_packet_id,
            raw_text=raw_text,
            shaped_text=shaped,
            policy=policy,
            metadata=metadata or {},
        )
        thought.beats = self.metrognome.make_beats(shaped, policy=policy)
        return thought

    def release_available(self, thought: DeliveryThought, *, max_beats: int | None = None) -> tuple[list[DeliveryBeat], DeliveryReceipt]:
        released: list[DeliveryBeat] = []
        if not self.gate.can_release():
            receipt = DeliveryReceipt(action="release_blocked", thought_id=thought.thought_id, gate_state=self.gate.state)
            self.receipts.append(receipt)
            return released, receipt

        limit = max_beats if max_beats is not None else len(thought.beats)
        for beat in [beat for beat in thought.beats if not beat.released][:limit]:
            beat.released = True
            released.append(beat)

        receipt = DeliveryReceipt(
            action="released",
            thought_id=thought.thought_id,
            released_count=len(released),
            cached_count=len([beat for beat in thought.beats if not beat.released]),
            gate_state=self.gate.state,
        )
        self.receipts.append(receipt)
        return released, receipt

    def interrupt(
        self,
        *,
        thought: DeliveryThought,
        priority: InterruptionPriority = InterruptionPriority.NORMAL,
        reason: str = "user_interruption",
        resume_hint: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> DeliveryReceipt:
        self.gate.close()
        released = [beat for beat in thought.beats if beat.released]
        remaining = [beat for beat in thought.beats if not beat.released]
        cache_entry = self.cache.cache(
            thought=thought,
            reason=reason,
            released_beats=released,
            remaining_beats=remaining,
            resume_hint=resume_hint,
            metadata={"priority": priority.value, **(metadata or {})},
        )

        sideplate_count = 0
        if priority in {InterruptionPriority.IMMEDIATE, InterruptionPriority.EMERGENCY}:
            self.sideplate.defer(
                cache_entry=cache_entry,
                reason=f"deferred_due_to_{priority.value}_interruption",
                reentry_hint=resume_hint or "return to cached thought when the new concern is resolved",
                metadata=metadata or {},
            )
            sideplate_count = len(remaining)

        receipt = DeliveryReceipt(
            action="interrupted_cached",
            thought_id=thought.thought_id,
            released_count=len(released),
            cached_count=len(remaining),
            sideplate_count=sideplate_count,
            gate_state=self.gate.state,
            metadata={"cache_id": cache_entry.cache_id, "priority": priority.value},
        )
        self.receipts.append(receipt)
        return receipt

    def resume_latest(self) -> tuple[list[DeliveryBeat], DeliveryReceipt]:
        entry = self.cache.latest()
        self.gate.open()
        if entry is None:
            receipt = DeliveryReceipt(action="resume_empty", gate_state=self.gate.state)
            self.receipts.append(receipt)
            return [], receipt

        for beat in entry.remaining_beats:
            beat.released = True

        receipt = DeliveryReceipt(
            action="resumed_cached",
            thought_id=entry.thought_id,
            released_count=len(entry.remaining_beats),
            gate_state=self.gate.state,
            metadata={"cache_id": entry.cache_id, "resume_hint": entry.resume_hint},
        )
        self.receipts.append(receipt)
        return entry.remaining_beats, receipt

    def get_receipts(self) -> list[dict[str, Any]]:
        return [receipt.as_dict() for receipt in self.receipts]
