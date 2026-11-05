"""
TRUST Balancer primitives for ARCHEngine.

TRUST Balancer decides cognition routing before model generation.
It manages cost, latency, consequence, attention load, and trust tempo.

It does not generate language, deliver responses, enforce Tribunal authority, or
execute behavior. It may select a provider/model route from operator-owned policy.

Normal users do not select or see models. Admin policy owns model bindings.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


TRUST_BALANCER_VERSION = "0.2.0"
DEFAULT_FREE_MODEL = "auto"
DEFAULT_PROVIDER = "openrouter"
PUBLIC_MODEL_REDACTION = "admin_selected"


@dataclass(slots=True)
class CognitionRoute:
    """Candidate cognition route.

    Route examples may include no_model, local_small, remote_large, specialist,
    delayed, cached, or escalated.
    """

    route_id: str = field(default_factory=lambda: str(uuid4()))
    route_type: str = "unselected"
    model_class: str | None = None
    cost_weight: float = 0.0
    latency_weight: float = 0.0
    consequence_weight: float = 0.0
    attention_load: float = 0.0
    trust_tempo: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable cognition route."""
        return asdict(self)

    def public_dict(self) -> dict[str, Any]:
        """Return a user-safe route snapshot with provider/model details hidden."""
        payload = self.as_dict()
        metadata = dict(payload.get("metadata") or {})
        for key in ("provider", "model", "fallback_models", "admin_policy_source"):
            if key in metadata:
                metadata[key] = PUBLIC_MODEL_REDACTION
        payload["model_class"] = PUBLIC_MODEL_REDACTION if self.model_class else None
        payload["metadata"] = metadata
        return payload


@dataclass(slots=True)
class ModelBinding:
    """Admin-owned provider/model binding.

    These bindings are operator controls. They are not user preferences and should
    not be exposed in public payloads.
    """

    provider: str = DEFAULT_PROVIDER
    model: str = DEFAULT_FREE_MODEL
    route_type: str = "remote_free"
    model_class: str = "free_general"
    cost_weight: float = 0.0
    latency_weight: float = 0.25
    consequence_weight: float = 0.0
    attention_load: float = 0.2
    trust_tempo: float = 0.5
    fallback_models: tuple[str, ...] = (DEFAULT_FREE_MODEL,)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a serializable admin binding."""
        return asdict(self)

    def to_route(self, *, policy_source: str) -> CognitionRoute:
        """Convert an admin binding into a TRUST route."""
        return CognitionRoute(
            route_type=self.route_type,
            model_class=self.model_class,
            cost_weight=self.cost_weight,
            latency_weight=self.latency_weight,
            consequence_weight=self.consequence_weight,
            attention_load=self.attention_load,
            trust_tempo=self.trust_tempo,
            metadata={
                "provider": self.provider,
                "model": self.model,
                "fallback_models": list(self.fallback_models),
                "admin_policy_source": policy_source,
                **self.metadata,
            },
        )


@dataclass(slots=True)
class AdminModelPolicy:
    """Operator-owned model policy used by TRUST Balancer.

    Normal users inherit this policy. User-supplied model names are ignored unless
    the caller is explicitly marked as admin in the TRUST balance request.
    """

    default_binding: ModelBinding = field(default_factory=ModelBinding)
    state_bindings: dict[str, ModelBinding] = field(default_factory=dict)
    mode_overrides: dict[str, ModelBinding] = field(default_factory=dict)
    allow_user_model_override: bool = False
    reveal_model_to_public: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return the admin-visible model policy."""
        return asdict(self)


@dataclass(slots=True)
class TrustBalanceRequest:
    """Input request to TRUST Balancer.

    This carries the core seed, authority context, and constraints used to choose
    a cognition route. User-level model requests are treated as hints to ignore by
    default, not authority.
    """

    request_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    core_seed: dict[str, Any] = field(default_factory=dict)
    authority_context: dict[str, Any] = field(default_factory=dict)
    constraints: dict[str, Any] = field(default_factory=dict)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable TRUST balance request."""
        return asdict(self)


@dataclass(slots=True)
class TrustBalanceDecision:
    """TRUST Balancer routing decision.

    The decision selects a route only. It does not execute model calls.
    """

    decision_id: str = field(default_factory=lambda: str(uuid4()))
    request_id: str | None = None
    selected_route: CognitionRoute = field(default_factory=CognitionRoute)
    authorized: bool = False
    reason: str | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable TRUST balance decision."""
        return asdict(self)

    def public_dict(self) -> dict[str, Any]:
        """Return a user-safe decision with provider/model details hidden."""
        payload = self.as_dict()
        payload["selected_route"] = self.selected_route.public_dict()
        return payload


@dataclass(slots=True)
class TrustBalanceTrace:
    """Operator-visible TRUST Balancer trace."""

    packet_id: str | None = None
    request: TrustBalanceRequest = field(default_factory=TrustBalanceRequest)
    decision: TrustBalanceDecision = field(default_factory=TrustBalanceDecision)
    candidate_routes: list[CognitionRoute] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable TRUST balance trace."""
        return asdict(self)

    def public_dict(self) -> dict[str, Any]:
        """Return a user-safe trace with model/provider details hidden."""
        payload = self.as_dict()
        payload["decision"] = self.decision.public_dict()
        payload["candidate_routes"] = [route.public_dict() for route in self.candidate_routes]
        return payload


def default_admin_model_policy() -> AdminModelPolicy:
    """Create the safe default policy: free OpenRouter everywhere.

    This keeps credits protected until the operator binds paid models to specific
    states or modes.
    """
    free_general = ModelBinding(
        model=DEFAULT_FREE_MODEL,
        route_type="remote_free",
        model_class="free_general",
        cost_weight=0.0,
        latency_weight=0.3,
        attention_load=0.2,
        trust_tempo=0.45,
    )
    free_technical = ModelBinding(
        model=DEFAULT_FREE_MODEL,
        route_type="remote_free",
        model_class="free_technical",
        cost_weight=0.0,
        latency_weight=0.35,
        attention_load=0.45,
        trust_tempo=0.6,
        metadata={"routing_intent": "technical_free_first"},
    )
    free_research = ModelBinding(
        model=DEFAULT_FREE_MODEL,
        route_type="remote_free",
        model_class="free_research",
        cost_weight=0.0,
        latency_weight=0.45,
        attention_load=0.6,
        trust_tempo=0.7,
        metadata={"routing_intent": "research_free_first"},
    )
    free_reasoning = ModelBinding(
        model="nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        route_type="remote_free",
        model_class="free_reasoning",
        cost_weight=0.0,
        latency_weight=0.45,
        consequence_weight=0.0,
        attention_load=0.6,
        trust_tempo=0.7,
        metadata={"routing_intent": "reasoning_free_first"},
    )
    free_research_ultra = ModelBinding(
        model="nvidia/nemotron-3-ultra-550b-a55b:free",
        route_type="remote_free",
        model_class="free_research_ultra",
        cost_weight=0.0,
        latency_weight=0.6,
        consequence_weight=0.0,
        attention_load=0.7,
        trust_tempo=0.8,
        metadata={"routing_intent": "research_ultra_free"},
    )
    free_technical_super = ModelBinding(
        model="nvidia/nemotron-3-super-120b-a12b:free",
        route_type="remote_free",
        model_class="free_technical_super",
        cost_weight=0.0,
        latency_weight=0.5,
        consequence_weight=0.0,
        attention_load=0.65,
        trust_tempo=0.75,
        metadata={"routing_intent": "technical_super_free"},
    )
    free_fast = ModelBinding(
        model="nvidia/nemotron-nano-9b-v2:free",
        route_type="remote_free",
        model_class="free_fast",
        cost_weight=0.0,
        latency_weight=0.1,
        consequence_weight=0.6,
        attention_load=0.3,
        trust_tempo=0.3,
        metadata={"routing_intent": "fast_free_first"},
    )
    free_sentinel = ModelBinding(
        model=DEFAULT_FREE_MODEL,
        route_type="remote_free",
        model_class="free_guarded",
        cost_weight=0.0,
        latency_weight=0.35,
        consequence_weight=0.75,
        attention_load=0.55,
        trust_tempo=0.8,
        metadata={"routing_intent": "sentinel_free_first"},
    )

    return AdminModelPolicy(
        default_binding=free_general,
        state_bindings={
            "St0": free_general,
            "St1": free_general,
            "St2": free_general,
            "St3": free_technical_super,
            "St4": free_research_ultra,
            "St5": free_general,
            "St6": free_fast,
            "St7": free_fast,
            "St8": free_general,
            "St9": free_technical_super,
        },
        mode_overrides={
            "000": free_general,
            "111": free_general,
            "211": free_general,
            "311": free_general,
            "411": free_reasoning,
            "511": free_reasoning,
            "611": free_research_ultra,
            "711": free_technical_super,
            "811": free_fast,
            "911": free_fast,
        },
        allow_user_model_override=False,
        reveal_model_to_public=False,
        metadata={"policy": "admin_selected_user_inherited_free_first"},
    )


def resolve_cognition_route(
    request: TrustBalanceRequest,
    policy: AdminModelPolicy | None = None,
) -> TrustBalanceDecision:
    """Resolve the cognition route from admin policy, state, and mode.

    Precedence:
    1. Admin override, only when the authority context marks the caller as admin.
    2. Mode override, because mode controls authorized work context.
    3. State binding, because state controls posture/resource posture.
    4. Default binding, currently openrouter/free.
    """
    active_policy = policy or default_admin_model_policy()
    authority_context = request.authority_context or {}
    constraints = request.constraints or {}
    state_id = _read_first_string(
        authority_context,
        constraints,
        request.core_seed,
        keys=("state", "state_id"),
    )
    mode_id = _read_first_string(
        authority_context,
        constraints,
        request.core_seed,
        keys=("mode", "mode_id"),
    )

    is_admin = bool(authority_context.get("is_admin") or authority_context.get("admin"))
    admin_model = constraints.get("admin_model") or authority_context.get("admin_model")
    user_model = constraints.get("model") or constraints.get("user_requested_model")

    notes: list[str] = []
    binding: ModelBinding
    policy_source: str

    if is_admin and admin_model:
        binding = ModelBinding(
            model=str(admin_model),
            route_type="remote_admin_selected",
            model_class=str(constraints.get("admin_model_class") or "admin_selected"),
            cost_weight=float(constraints.get("admin_cost_weight", 1.0)),
            latency_weight=float(constraints.get("admin_latency_weight", 0.7)),
            attention_load=float(constraints.get("admin_attention_load", 0.7)),
            trust_tempo=float(constraints.get("admin_trust_tempo", 0.8)),
            fallback_models=tuple(constraints.get("admin_fallback_models") or (DEFAULT_FREE_MODEL,)),
        )
        policy_source = "admin_override"
        notes.append("Admin override accepted.")
    elif mode_id and mode_id in active_policy.mode_overrides:
        binding = active_policy.mode_overrides[mode_id]
        policy_source = f"mode:{mode_id}"
    elif state_id and state_id in active_policy.state_bindings:
        binding = active_policy.state_bindings[state_id]
        policy_source = f"state:{state_id}"
    else:
        binding = active_policy.default_binding
        policy_source = "default"

    if user_model and not (is_admin and active_policy.allow_user_model_override):
        notes.append("User-requested model ignored; normal users inherit admin policy.")

    route = binding.to_route(policy_source=policy_source)
    route.metadata["state"] = state_id
    route.metadata["mode"] = mode_id
    route.metadata["user_model_override_allowed"] = bool(
        is_admin and active_policy.allow_user_model_override
    )

    return TrustBalanceDecision(
        request_id=request.request_id,
        selected_route=route,
        authorized=True,
        reason=f"Resolved by {policy_source}; normal users inherit admin-selected routing.",
        metadata={
            "state": state_id,
            "mode": mode_id,
            "policy_source": policy_source,
            "notes": notes,
            "public_reveal_model": active_policy.reveal_model_to_public,
        },
    )


def create_trust_balance_trace(
    request: TrustBalanceRequest | None = None,
    policy: AdminModelPolicy | None = None,
) -> TrustBalanceTrace:
    """Create an operator-visible TRUST Balancer trace for a request."""
    active_request = request or TrustBalanceRequest()
    active_policy = policy or default_admin_model_policy()
    decision = resolve_cognition_route(active_request, active_policy)
    trace = TrustBalanceTrace(
        packet_id=active_request.packet_id,
        request=active_request,
        decision=decision,
        candidate_routes=[decision.selected_route],
        notes=list(decision.metadata.get("notes", [])),
        metadata={"policy": active_policy.metadata},
    )
    return trace


def _read_first_string(*sources: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    """Read the first non-empty string value from a sequence of mappings."""
    for source in sources:
        for key in keys:
            value = source.get(key)
            if value is not None and str(value).strip():
                return str(value)
    return None
