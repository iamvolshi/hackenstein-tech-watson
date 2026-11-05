"""
Quartermaster -> FREEMAP -> TRUST routing bridge.

This module connects the new resource posture layer to TRUST Balancer without
making model calls. It is the first structural path for:

    Quartermaster decides resource posture
        -> FREEMAP supplies category model preference
        -> TRUST Balancer emits a selected cognition route

Normal users still do not choose or see models.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from freemap.catalog_loader import CATALOG_PATH, load_catalog

from .quartermaster import (
    DEFAULT_FREE_MODEL,
    QuartermasterDecision,
    QuartermasterRequest,
    ResourceBudget,
    decide_resource_posture,
)
from .trust_balancer import (
    AdminModelPolicy,
    ModelBinding,
    TrustBalanceDecision,
    TrustBalanceRequest,
    resolve_cognition_route,
)


ROUTING_BRIDGE_VERSION = "0.1.1"
FREEMAP_CATALOG = CATALOG_PATH


@dataclass(slots=True)
class FreemapChoice:
    """Resolved FREEMAP model choice for a category."""

    category: str = "conversation"
    primary: str = DEFAULT_FREE_MODEL
    fallback: list[str] = field(default_factory=lambda: [DEFAULT_FREE_MODEL])
    avoid: list[str] = field(default_factory=list)
    source: str = "default_free"
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RoutingBridgeTrace:
    """Operator-visible trace across Quartermaster, FREEMAP, and TRUST."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    request_id: str | None = None
    quartermaster: QuartermasterDecision = field(default_factory=QuartermasterDecision)
    freemap: FreemapChoice = field(default_factory=FreemapChoice)
    trust: TrustBalanceDecision = field(default_factory=TrustBalanceDecision)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def public_dict(self) -> dict[str, Any]:
        payload = self.as_dict()
        payload["freemap"]["primary"] = "admin_selected"
        payload["freemap"]["fallback"] = ["admin_selected"]
        payload["freemap"]["avoid"] = []
        payload["trust"] = self.trust.public_dict()
        return payload


def load_freemap_choice(category: str, catalog_path: Path = FREEMAP_CATALOG) -> FreemapChoice:
    """Load the FREEMAP category choice, falling back to openrouter/free."""
    normalized = str(category or "conversation").strip().lower() or "conversation"
    catalog = load_catalog(catalog_path)
    route = catalog.lookup(normalized, default_model=DEFAULT_FREE_MODEL)

    missing_catalog = bool(catalog.metadata.get("missing_catalog"))
    category_known = normalized in catalog.categories

    if missing_catalog:
        source = "missing_catalog_default_free"
    elif category_known:
        source = "freemap_catalog"
    else:
        source = "category_default_free"

    return FreemapChoice(
        category=route.category,
        primary=route.primary,
        fallback=route.fallback,
        avoid=route.avoid,
        source=source,
        metadata={
            **route.metadata,
            "catalog_path": str(catalog_path),
            "selection_notes": route.selection_notes,
        },
    )


def policy_from_freemap(
    freemap_choice: FreemapChoice,
    quartermaster_decision: QuartermasterDecision,
) -> AdminModelPolicy:
    """Build a one-request TRUST policy from FREEMAP + Quartermaster."""
    model = quartermaster_decision.preferred_model
    fallback = list(quartermaster_decision.fallback_models or [DEFAULT_FREE_MODEL])
    policy_source = quartermaster_decision.resource_posture

    if not quartermaster_decision.admin_override_applied:
        model = freemap_choice.primary or DEFAULT_FREE_MODEL
        fallback = freemap_choice.fallback or [DEFAULT_FREE_MODEL]
        policy_source = f"freemap:{freemap_choice.category}"

    binding = ModelBinding(
        model=model,
        route_type="remote_free" if not quartermaster_decision.paid_allowed else "remote_escalation_allowed",
        model_class=f"freemap_{freemap_choice.category}",
        cost_weight=0.0 if not quartermaster_decision.paid_allowed else 0.5,
        latency_weight=0.35,
        consequence_weight=0.5 if quartermaster_decision.paid_allowed else 0.0,
        attention_load=0.45,
        trust_tempo=0.6,
        fallback_models=tuple(fallback),
        metadata={
            "routing_intent": policy_source,
            "resource_posture": quartermaster_decision.resource_posture,
            "paid_allowed": quartermaster_decision.paid_allowed,
            "freemap_category": freemap_choice.category,
            "freemap_source": freemap_choice.source,
        },
    )

    return AdminModelPolicy(
        default_binding=binding,
        state_bindings={},
        mode_overrides={},
        allow_user_model_override=False,
        reveal_model_to_public=False,
        metadata={
            "policy": "quartermaster_freemap_bridge",
            "resource_posture": quartermaster_decision.resource_posture,
            "freemap_category": freemap_choice.category,
        },
    )


def route_with_quartermaster(
    request: QuartermasterRequest,
    budget: ResourceBudget | None = None,
) -> RoutingBridgeTrace:
    """Resolve a full routing trace through Quartermaster, FREEMAP, and TRUST."""
    qm_decision = decide_resource_posture(request, budget)
    freemap_choice = load_freemap_choice(qm_decision.category)
    policy = policy_from_freemap(freemap_choice, qm_decision)

    trust_request = TrustBalanceRequest(
        request_id=request.request_id,
        packet_id=request.packet_id,
        core_seed={
            "state_id": request.state_id,
            "mode_id": request.mode_id,
            "category": qm_decision.category,
        },
        authority_context={
            "is_admin": request.is_admin,
            "admin_model": qm_decision.preferred_model if qm_decision.admin_override_applied else None,
        },
        constraints={
            **request.constraints,
            **qm_decision.trust_constraints(),
            "model": request.constraints.get("model"),
            "user_requested_model": request.constraints.get("user_requested_model"),
        },
        metadata={
            "quartermaster_decision_id": qm_decision.decision_id,
            "routing_bridge_version": ROUTING_BRIDGE_VERSION,
        },
    )

    trust_decision = resolve_cognition_route(trust_request, policy)

    return RoutingBridgeTrace(
        request_id=request.request_id,
        quartermaster=qm_decision,
        freemap=freemap_choice,
        trust=trust_decision,
        notes=[
            qm_decision.reason,
            f"FREEMAP category {freemap_choice.category} resolved from {freemap_choice.source}.",
            trust_decision.reason or "TRUST route resolved.",
        ],
        metadata={"routing_bridge_version": ROUTING_BRIDGE_VERSION},
    )
