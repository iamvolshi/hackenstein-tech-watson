"""
Quartermaster primitives for ARCHEngine.

Quartermaster sits before TRUST Balancer and decides resource posture.
It does not call models. It determines whether the request should remain
free-first, allow paid escalation, honor admin override, or conserve resources.

Core doctrine:
    Apply the minimum sufficient intelligence necessary to produce a trustworthy outcome.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


QUARTERMASTER_VERSION = "0.1.0"
DEFAULT_FREE_MODEL = "openrouter/free"
DEFAULT_POLICY = "free_first"
EMERGENCY_MODES = {"911", "emergency", "Emergency"}
PAID_UNLOCK_MODES = {"777", "888", "911", "research", "sentinel", "emergency"}


@dataclass(slots=True)
class ResourceBudget:
    """Operator-controlled resource budget posture."""

    policy: str = DEFAULT_POLICY
    free_first: bool = True
    paid_allowed: bool = False
    emergency_paid_allowed: bool = True
    daily_spend_limit_usd: float | None = None
    current_daily_spend_usd: float = 0.0
    latency_budget_ms: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class QuartermasterRequest:
    """Input to Quartermaster from Core / State / Mode layer."""

    request_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    state_id: str | None = None
    mode_id: str | None = None
    category: str = "conversation"
    consequence_weight: float = 0.0
    urgency_weight: float = 0.0
    admin_override_model: str | None = None
    is_admin: bool = False
    constraints: dict[str, Any] = field(default_factory=dict)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class QuartermasterDecision:
    """Resource posture decision sent onward to TRUST Balancer."""

    decision_id: str = field(default_factory=lambda: str(uuid4()))
    request_id: str | None = None
    category: str = "conversation"
    resource_posture: str = "free_first"
    preferred_model: str = DEFAULT_FREE_MODEL
    fallback_models: list[str] = field(default_factory=lambda: [DEFAULT_FREE_MODEL])
    paid_allowed: bool = False
    admin_override_applied: bool = False
    reason: str = "free-first default"
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def trust_constraints(self) -> dict[str, Any]:
        """Return constraints shaped for TRUST Balancer."""
        constraints = {
            "category": self.category,
            "resource_posture": self.resource_posture,
            "paid_allowed": self.paid_allowed,
            "preferred_model": self.preferred_model,
            "fallback_models": self.fallback_models,
        }
        if self.admin_override_applied:
            constraints["admin_model"] = self.preferred_model
        return constraints


@dataclass(slots=True)
class QuartermasterTrace:
    """Operator-visible Quartermaster trace."""

    request: QuartermasterRequest = field(default_factory=QuartermasterRequest)
    budget: ResourceBudget = field(default_factory=ResourceBudget)
    decision: QuartermasterDecision = field(default_factory=QuartermasterDecision)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def decide_resource_posture(
    request: QuartermasterRequest,
    budget: ResourceBudget | None = None,
) -> QuartermasterDecision:
    """Choose the minimum sufficient resource posture for a request."""
    active_budget = budget or ResourceBudget()
    notes: list[str] = []

    mode_key = str(request.mode_id or "").strip()
    category = str(request.category or "conversation").strip().lower() or "conversation"

    if request.is_admin and request.admin_override_model:
        return QuartermasterDecision(
            request_id=request.request_id,
            category=category,
            resource_posture="admin_override",
            preferred_model=request.admin_override_model,
            fallback_models=[DEFAULT_FREE_MODEL],
            paid_allowed=True,
            admin_override_applied=True,
            reason="admin override applied",
            metadata={
                "state_id": request.state_id,
                "mode_id": request.mode_id,
                "budget_policy": active_budget.policy,
                "notes": ["Admin model override accepted."],
            },
        )

    spend_blocked = False
    if active_budget.daily_spend_limit_usd is not None:
        spend_blocked = active_budget.current_daily_spend_usd >= active_budget.daily_spend_limit_usd
        if spend_blocked:
            notes.append("Daily spend limit reached; paid escalation blocked.")

    emergency = mode_key in EMERGENCY_MODES or request.urgency_weight >= 0.95
    paid_candidate = mode_key in PAID_UNLOCK_MODES or request.consequence_weight >= 0.85

    if emergency and active_budget.emergency_paid_allowed and not spend_blocked:
        return QuartermasterDecision(
            request_id=request.request_id,
            category=category,
            resource_posture="emergency_escalation_allowed",
            preferred_model=DEFAULT_FREE_MODEL,
            fallback_models=[DEFAULT_FREE_MODEL],
            paid_allowed=True,
            reason="emergency posture allows paid escalation if TRUST requires it",
            metadata={
                "state_id": request.state_id,
                "mode_id": request.mode_id,
                "budget_policy": active_budget.policy,
                "notes": notes,
            },
        )

    if paid_candidate and active_budget.paid_allowed and not spend_blocked:
        return QuartermasterDecision(
            request_id=request.request_id,
            category=category,
            resource_posture="paid_escalation_allowed",
            preferred_model=DEFAULT_FREE_MODEL,
            fallback_models=[DEFAULT_FREE_MODEL],
            paid_allowed=True,
            reason="mode/consequence permits paid escalation if TRUST requires it",
            metadata={
                "state_id": request.state_id,
                "mode_id": request.mode_id,
                "budget_policy": active_budget.policy,
                "notes": notes,
            },
        )

    notes.append("Free-first resource posture selected.")
    return QuartermasterDecision(
        request_id=request.request_id,
        category=category,
        resource_posture="free_first",
        preferred_model=DEFAULT_FREE_MODEL,
        fallback_models=[DEFAULT_FREE_MODEL],
        paid_allowed=False,
        reason="minimum sufficient intelligence defaults to free route",
        metadata={
            "state_id": request.state_id,
            "mode_id": request.mode_id,
            "budget_policy": active_budget.policy,
            "notes": notes,
        },
    )


def create_quartermaster_trace(
    request: QuartermasterRequest | None = None,
    budget: ResourceBudget | None = None,
) -> QuartermasterTrace:
    active_request = request or QuartermasterRequest()
    active_budget = budget or ResourceBudget()
    decision = decide_resource_posture(active_request, active_budget)
    return QuartermasterTrace(
        request=active_request,
        budget=active_budget,
        decision=decision,
        notes=list(decision.metadata.get("notes", [])),
        metadata={"quartermaster_version": QUARTERMASTER_VERSION},
    )
