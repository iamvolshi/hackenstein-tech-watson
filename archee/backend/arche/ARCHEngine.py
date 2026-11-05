"""
ARCHEngine

Internal Engine Code: AR-K3N-J1N
Architecture Revision: ARCHE-V13
Codename: The Impossible Engine

Turning code into human-compatible behavior.

ARCHEngine is the sovereign behavioral engine for ArchePersona.
It is not a refactor of Brunel.
It is the first fresh implementation of the matured ARCHE architecture.

Brunel is a cartridge.
ARCHE is the machine.

The thirteenth chamber is governance.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from .cartridge import CartridgeDescriptor
from .cartridge_loader import load_cartridge_registry
from .cartridge_registry import CartridgeRegistry, default_cartridge_registry
from .enhanced_turn_runner import run_enhanced_turn
from .providers.base import BaseProvider, ProviderRequest, ProviderResponse
from .request_assembler import AssemblerContext, assemble_provider_request
from .runtime_governance import RuntimeGovernance
from .session_context import UNSET, SessionContextPolicy, resolve_history_limit
from .session_store import Session, SessionStore
from .session_turn import SessionTurn


ENGINE_NAME = "ARCHEngine"
ENGINE_CODE = "AR-K3N-J1N"
ENGINE_BUILD = "0.1.0"
ARCHITECTURE_REVISION = "ARCHE-V13"
ARCHITECTURE_CODENAME = "The Impossible Engine"
ARCHITECTURE_STATUS = "SOVEREIGN_BOOTSTRAP"
ARCHITECTURE_MODEL = "ATTENTION_PRESSURE_AUTHORITY"

PIPELINE_INBOUND = (
    "sensors_raw_input",
    "packet_broker",
    "language_layer",
    "sniffers",
    "triage",
    "judgment_engines",
    "whisperers",
    "tribunal",
    "state_mode_selection",
    "core",
)

PIPELINE_OUTBOUND = (
    "core_seed_assembly",
    "trust_balancer",
    "llm",
    "delivery_room",
    "metronome",
    "midwife",
    "expression",
    "trainers_archive_seeds",
)


@dataclass(slots=True)
class Cartridge:
    """Persona cartridge descriptor.

    A cartridge describes the identity layer that plugs into ARCHEngine. It does
    not execute behavior and does not own the engine.
    """

    id: str
    name: str | None = None
    version: str = "0.1.0"
    active: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RuntimeConfig:
    """External values loaded into ARCHEngine at startup."""

    cartridge: Cartridge | str | None = None
    license: Any = None
    deployment: Any = None
    admin_mix: Any = None


@dataclass(slots=True)
class RuntimeStatus:
    """Current runtime identity and operating posture."""

    active_cartridge: str | None = None
    deployment: str | None = None
    license: str | None = None
    state: str | None = None
    mode: str | None = None
    version: str = ENGINE_BUILD
    architecture_revision: str = ARCHITECTURE_REVISION
    architecture_model: str = ARCHITECTURE_MODEL
    status: str = ARCHITECTURE_STATUS
    booted: bool = False


@dataclass(slots=True)
class RuntimeNotice:
    """Operator-visible runtime notice for future guts/admin views."""

    title: str
    message: str = ""
    severity: str = "info"
    active: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RuntimeEvent:
    """Safe runtime event for operator-visible diagnostics."""

    event: str
    stage: str | None = None
    packet_id: str | None = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RawInputFrame:
    """Observation frame.

    Sensors/raw input observe reality. They do not think, interpret, judge, or
    conclude.
    """

    packet_id: str = field(default_factory=lambda: str(uuid4()))
    raw_input: Any = None
    source: str = "user"
    stage: str = "sensors_raw_input"
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class PacketBrokerFrame:
    """Packet Broker frame.

    The Packet Broker turns observed input into an engine-facing packet without
    deciding meaning.
    """

    packet_id: str
    stage: str = "packet_broker"
    broker_data: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class LanguageFrame:
    """Language / translator frame.

    The language layer normalizes language, translation, and cross-lingual input
    concerns before sniffers detect events.
    """

    packet_id: str
    stage: str = "language_layer"
    language: str | None = None
    translated: bool = False
    content: Any = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class SnifferFrame:
    """Sniffer frame.

    Sniffers detect events. They do not judge or conclude.
    """

    packet_id: str
    stage: str = "sniffers"
    events: list[dict[str, Any]] = field(default_factory=list)


@dataclass(slots=True)
class TriageFrame:
    """Triage frame.

    Triage decides whether detected events deserve cognitive resources.
    """

    packet_id: str
    stage: str = "triage"
    attention_level: int | None = None
    disposition: str | None = None
    queue: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class JudgmentEngineFrame:
    """Judgment Engine / Agent Ring frame.

    Judgment engines interpret events and produce weighted opinions. They do not
    write final responses.
    """

    packet_id: str
    stage: str = "judgment_engines"
    signals: dict[str, Any] = field(default_factory=dict)
    testimony: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class WhispererFrame:
    """Whisperer frame.

    Whisperers shape long-horizon pressure through Ego, Novelty, Drift, mythic
    residue, and seed evidence. They do not create primary evidence or final
    authority.
    """

    packet_id: str
    stage: str = "whisperers"
    pressure: dict[str, Any] = field(default_factory=dict)
    adjustments: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TribunalFrame:
    """Tribunal frame.

    Tribunal determines admissibility, Municipal Code compliance, and authority
    recommendations before the runtime posture returns to Core.
    """

    packet_id: str
    stage: str = "tribunal"
    admissible: bool | None = None
    municipal_code: dict[str, Any] = field(default_factory=dict)
    recommendations: dict[str, Any] = field(default_factory=dict)
    excluded: list[dict[str, Any]] = field(default_factory=list)


@dataclass(slots=True)
class StateModeFrame:
    """State / Mode selection frame.

    State is posture. Mode is authority. Neither is personality.
    """

    packet_id: str
    stage: str = "state_mode_selection"
    state: str | None = None
    mode: str | None = None
    authority: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class CoreFrame:
    """Core frame.

    Core coordinates admissible evidence and assembles action within the
    authority container established by Tribunal and State/Mode selection.
    """

    packet_id: str
    stage: str = "core"
    admissible_evidence: dict[str, Any] = field(default_factory=dict)
    runtime_posture: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class CoreSeedFrame:
    """Core Assembly / Seed Assembly frame.

    Core assembles the response seed and may create asynchronous seed candidates.
    The response is not the persistent artifact. The seed is.
    """

    packet_id: str
    stage: str = "core_seed_assembly"
    response_seed: dict[str, Any] = field(default_factory=dict)
    async_seed_candidates: list[dict[str, Any]] = field(default_factory=list)


@dataclass(slots=True)
class TrustBalancerFrame:
    """TRUST Balancer frame.

    TRUST Balancer decides cognition routing, cost, latency, consequence,
    attention load, and trust tempo before model generation.
    """

    packet_id: str
    stage: str = "trust_balancer"
    route: str | None = None
    model_class: str | None = None
    routing_weight: float | None = None
    constraints: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class LLMFrame:
    """LLM frame.

    The model generates a candidate response after governance and TRUST routing.
    """

    packet_id: str
    stage: str = "llm"
    model: str | None = None
    candidate_response: Any = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class DeliveryRoomFrame:
    """Delivery Room frame.

    Delivery Room receives the LLM candidate and prepares human-compatible
    expression through MetroGnome and Midwife.
    """

    packet_id: str
    stage: str = "delivery_room"
    candidate_response: Any = None
    delivery_plan: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class MetroGnomeFrame:
    """MetroGnome frame.

    MetroGnome controls rhythm, pacing, length, pauses, chunking, and attention
    load.
    """

    packet_id: str
    stage: str = "metronome"
    pacing: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class MidwifeFrame:
    """Midwife frame.

    Midwife helps the response arrive correctly through tone, clarity, softness,
    firmness, timing, and delivery posture.
    """

    packet_id: str
    stage: str = "midwife"
    shaping: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ExpressionFrame:
    """Expression frame.

    Final user-visible output after delivery shaping.
    """

    packet_id: str
    stage: str = "expression"
    output: Any = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TrainerFrame:
    """Trainer frame.

    Trainers evaluate whether the system was right and prepare calibration
    signals for future pressure, archive, and seed updates.
    """

    packet_id: str
    stage: str = "trainers_archive_seeds"
    outcome: dict[str, Any] = field(default_factory=dict)
    calibration: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ArchiveFrame:
    """Archive frame.

    Archive receives evidence, snapshots, seed updates, failed paths, and hive
    learning material without becoming raw transcript storage by default.
    """

    packet_id: str
    stage: str = "archive"
    evidence: dict[str, Any] = field(default_factory=dict)
    seed_updates: list[dict[str, Any]] = field(default_factory=list)
    failed_paths: list[dict[str, Any]] = field(default_factory=list)


@dataclass(slots=True)
class AsyncSeed:
    """Asynchronous seed.

    A seed is a persistent cognitive object that can remain unresolved while
    evidence accumulates over time.
    """

    seed_id: str = field(default_factory=lambda: str(uuid4()))
    seed_type: str = "general"
    label: str | None = None
    weight: float = 0.0
    confidence: float = 0.0
    status: str = "dormant"
    evidence_count: int = 0
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)


class EngineNotBootedError(RuntimeError):
    """Raised when an engine boundary is used before the engine is booted."""


class SessionNotFoundError(LookupError):
    """Raised when an engine boundary is given an unknown session id."""


def _session_history(
    session: Session,
    history_limit: int,
) -> tuple[tuple[str, str | None], ...]:
    """Return up to ``history_limit`` prior turns as (user, response) pairs.

    Turns are taken from the session's recorded turns (already oldest-to-newest)
    and the order is preserved. The current message is never included because it
    is not recorded until after a successful turn.
    """
    if history_limit <= 0 or not session.turns:
        return ()
    recent = session.turns[-history_limit:]
    return tuple((turn.user_message, turn.response_content) for turn in recent)


class ARCHEngine:
    """Fresh sovereign ARCHEngine shell.

    This class intentionally contains no Brunel dependency and no production
    behavior path. It is the machine frame that future cartridges plug into.
    """

    def __init__(
        self,
        config: RuntimeConfig | None = None,
        *,
        registry: CartridgeRegistry | None = None,
        sessions: SessionStore | None = None,
        cartridge_manifest_path: str | Path | None = None,
    ) -> None:
        self.config = config or RuntimeConfig()
        self.cartridge = self._normalize_cartridge(self.config.cartridge)
        self.governance = RuntimeGovernance()
        self.cartridge_manifest_path = cartridge_manifest_path
        self._manifest_loaded = False
        self._boot_from_manifest = registry is None and cartridge_manifest_path is not None
        if registry is not None:
            # An explicit registry takes precedence; the manifest is not loaded.
            self.registry = registry
        elif cartridge_manifest_path is not None:
            # Manifest cartridges populate this registry at boot, replacing the
            # code-seeded default. Loading is deferred so boot can fail safely.
            self.registry = CartridgeRegistry()
        else:
            self.registry = default_cartridge_registry()
        self.sessions = sessions or SessionStore()
        self.status = RuntimeStatus(
            active_cartridge=self.cartridge.id if self.cartridge else None,
            deployment=self.config.deployment,
            license=self.config.license,
        )
        self.notices: list[RuntimeNotice] = []
        self.events: list[RuntimeEvent] = []
        self.booted = False

    def _normalize_cartridge(self, cartridge: Cartridge | str | None) -> Cartridge | None:
        """Normalize a cartridge id or cartridge object into a Cartridge."""
        if cartridge is None:
            return None
        if isinstance(cartridge, Cartridge):
            return cartridge
        return Cartridge(id=str(cartridge))

    def boot(self) -> RuntimeStatus:
        """Prepare engine-owned runtime dependencies and mark the engine booted.

        Boot readies the cartridge registry and session store the engine owns. It
        does not start any behavior path, model call, or transport surface.

        If the engine was constructed with a ``cartridge_manifest_path`` and no
        explicit registry, boot loads that local manifest into the engine-owned
        registry through the existing loader boundary. A malformed manifest fails
        safely with CartridgeManifestError and leaves the engine unbooted.
        """
        if self._boot_from_manifest and not self._manifest_loaded:
            load_cartridge_registry(self.cartridge_manifest_path, registry=self.registry)
            self._manifest_loaded = True
        self.booted = True
        self.status.booted = True
        self.add_event(
            "BOOTED",
            stage="core",
            metadata={"available_cartridges": list(self.available_cartridges())},
        )
        return self.status

    def available_cartridges(self, *, active_only: bool = True) -> tuple[str, ...]:
        """Return the cartridge ids the engine can currently select."""
        return self.registry.available_ids(active_only=active_only)

    def select_cartridge(self, cartridge_id: str) -> CartridgeDescriptor:
        """Resolve a cartridge id through the engine-owned registry boundary.

        Raises the registry's safe errors (UnknownCartridgeError /
        CartridgeUnavailableError) for bad ids.
        """
        return self.registry.select(cartridge_id)

    def create_session(
        self,
        cartridge_id: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> Session:
        """Create an engine session bound to a validated cartridge id.

        The caller supplies a cartridge id; the engine validates it against the
        registry and creates a session bound to the resolved cartridge. Bad ids
        fail safely before any session is created.
        """
        if not self.booted:
            raise EngineNotBootedError("engine must be booted before creating sessions")
        cartridge = self.select_cartridge(cartridge_id)
        default_policy = None
        if cartridge.default_history_limit is not None:
            default_policy = SessionContextPolicy(history_limit=cartridge.default_history_limit)
        session = self.sessions.create_session(
            cartridge_id=cartridge.id,
            metadata=metadata,
            context_policy=default_policy,
        )
        self.add_event(
            "SESSION_CREATED",
            stage="core",
            metadata={"cartridge": cartridge.id, "session_id": session.session_id},
        )
        return session

    def get_session(self, session_id: str) -> Session | None:
        """Return an engine session by id, if present."""
        return self.sessions.get_session(session_id)

    def resolve_session_cartridge(self, session_id: str) -> CartridgeDescriptor:
        """Resolve a session's bound cartridge_id into its descriptor.

        Enforces the boundary ``session.cartridge_id -> registry -> descriptor``.
        Raises SessionNotFoundError for unknown sessions and the registry's safe
        cartridge errors for unknown/unavailable cartridges.
        """
        session = self.get_session(session_id)
        if session is None:
            raise SessionNotFoundError(f"unknown session id: {session_id!r}")
        return self.select_cartridge(session.cartridge_id or "")

    def assemble_session_request(
        self,
        session_id: str,
        user_message: str,
        *,
        packet_id: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        history_limit: int | None = UNSET,
        context_policy: SessionContextPolicy | None = None,
    ) -> ProviderRequest:
        """Assemble a provider request for a session using its bound cartridge.

        .. deprecated::
            This method is a compatibility shim from the legacy direct-assembly
            path. The production runtime path is ``run_session_turn()``, which
            delegates to the canonical pipeline. New code should call
            ``run_session_turn()`` instead.

        The engine resolves the session's cartridge descriptor and passes its
        cartridge-owned material (identity / default prompt) into the assembler.
        Bad boot/session/cartridge states fail safely before any request is built.

        Sampling defaults resolve by precedence: an explicit call argument wins,
        then the cartridge descriptor default, then the request assembler default.

        Bounded prior-turn context is resolved by precedence: an explicit
        ``history_limit`` > an explicit ``context_policy`` > the session's
        cartridge-derived default policy > 0 (no prior context). The current
        message is never included. Invalid policy/limit values fail safely.
        """
        from .communication_state import get_communication_state
        from .core_seed import Core
        from .packets.persona_modulation import build_persona_modulation_packet
        from .persona_modulation_processor import process_persona_modulation
        from .prompt_assembler import PromptAssemblyContext, build_system_prompt

        if not self.booted:
            raise EngineNotBootedError("engine must be booted before assembling requests")
        session = self.get_session(session_id)
        if session is None:
            raise SessionNotFoundError(f"unknown session id: {session_id!r}")
        cartridge = self.select_cartridge(session.cartridge_id or "")
        effective_history_limit = resolve_history_limit(
            history_limit, context_policy, session_policy=session.context_policy
        )
        runtime_state_id = session.metadata.get("state_id", "grounded_anchor")
        try:
            state_def = get_communication_state(runtime_state_id)
        except KeyError:
            state_def = None
        persona_mod = cartridge.modulation_for_state(runtime_state_id) if state_def else None

        modulation_packet = build_persona_modulation_packet(
            cartridge_id=cartridge.id,
            cartridge_version=cartridge.version,
            state_id=runtime_state_id,
            preferred_moves=persona_mod.preferred_moves if persona_mod else (),
            forbidden_moves=persona_mod.forbidden_moves if persona_mod else (),
            humor_boundary=persona_mod.humor_boundary if persona_mod else None,
            warmth_boundary=persona_mod.warmth_boundary if persona_mod else None,
        ) if persona_mod else None

        resolved_mod = process_persona_modulation(modulation_packet)

        seed = Core().assemble_seed(
            state=runtime_state_id,
            mode=session.metadata.get("mode_id", "000"),
            mediator_posture=state_def.name if state_def else "neutral",
            resolved_persona_modulation=resolved_mod,
        )

        prompt_ctx = PromptAssemblyContext(
            cartridge=cartridge,
            state_definition=state_def,
            persona_modulation=persona_mod,
            resolved_persona_modulation=resolved_mod,
        )

        ctx = AssemblerContext(
            packet_id=packet_id or str(uuid4()),
            user_input=user_message,
            cartridge=cartridge,
            session_metadata={"session_id": session.session_id, **session.metadata},
            history=_session_history(session, effective_history_limit),
            system_prompt_override=build_system_prompt(prompt_ctx),
        )

        resolved_temperature = (
            temperature if temperature is not None else cartridge.default_temperature
        )
        resolved_max_tokens = (
            max_tokens if max_tokens is not None else cartridge.default_max_tokens
        )

        assembler_kwargs: dict[str, Any] = {"max_tokens": resolved_max_tokens}
        if resolved_temperature is not None:
            assembler_kwargs["temperature"] = resolved_temperature
        return assemble_provider_request(ctx, **assembler_kwargs)

    def run_session_turn(
        self,
        session_id: str,
        user_message: str,
        provider: BaseProvider,
        *,
        packet_id: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        history_limit: int | None = UNSET,
        context_policy: SessionContextPolicy | None = None,
    ) -> ProviderResponse:
        """Run one production turn by delegating to the canonical pipeline.

        This method is a thin adapter that handles only:
          - boot / session / cartridge validation
          - history resolution
          - state/mode lookup from session metadata
          - delegation to ``run_enhanced_turn()``
          - session recording after a successful turn
          - engine event emission

        The actual pipeline execution, prompt assembly, provider call, Delivery
        Room, and archive capture all live in ``run_enhanced_turn()``.
        """
        if not self.booted:
            raise EngineNotBootedError("engine must be booted before running turns")
        session = self.get_session(session_id)
        if session is None:
            raise SessionNotFoundError(f"unknown session id: {session_id!r}")
        cartridge = self.select_cartridge(session.cartridge_id or "")
        effective_history_limit = resolve_history_limit(
            history_limit, context_policy, session_policy=session.context_policy
        )
        runtime_state_id = session.metadata.get("state_id", "grounded_anchor")
        runtime_mode_id = session.metadata.get("mode_id", "000")

        resolved_temperature = (
            temperature if temperature is not None else cartridge.default_temperature
        )
        resolved_max_tokens = (
            max_tokens if max_tokens is not None else cartridge.default_max_tokens
        )

        result = run_enhanced_turn(
            user_message,
            provider,
            packet_id=packet_id,
            state_id=runtime_state_id,
            mode_id=runtime_mode_id,
            cartridge=cartridge,
            temperature=resolved_temperature,
            max_tokens=resolved_max_tokens,
            history=_session_history(session, effective_history_limit),
        )

        # Record only after a successful pipeline execution; failures above
        # never reach this point, so no turn is appended for a failed turn.
        session.record_turn(
            user_message=user_message,
            response_content=result.response.content,
            provider_model=result.response.model,
            packet_id=result.trace.packet_id,
            request_params={
                "temperature": resolved_temperature,
                "max_tokens": resolved_max_tokens,
            },
        )
        self.add_event(
            "TURN_RUN",
            stage="llm",
            packet_id=result.trace.packet_id,
            metadata={"session_id": session_id},
        )
        return result.response

    def session_turns(self, session_id: str) -> tuple[SessionTurn, ...]:
        """Return the recorded turns for a session in append order.

        Raises SessionNotFoundError for unknown sessions.
        """
        session = self.get_session(session_id)
        if session is None:
            raise SessionNotFoundError(f"unknown session id: {session_id!r}")
        return tuple(session.turns)

    def get_status(self) -> dict[str, Any]:
        """Return a safe operator-visible status snapshot."""
        return asdict(self.status)

    def get_governance(self) -> dict[str, Any]:
        """Return the inert runtime governance snapshot."""
        return self.governance.as_dict()

    def get_pipeline_map(self) -> dict[str, tuple[str, ...]]:
        """Return the locked V12 pressure/governance pipeline map."""
        return {
            "inbound": PIPELINE_INBOUND,
            "outbound": PIPELINE_OUTBOUND,
        }

    def load_cartridge(self, cartridge: Cartridge | str) -> Cartridge:
        """Load a cartridge into the engine slot.

        This does not import, execute, or validate persona behavior yet. It only
        establishes the sovereign engine slot that cartridges will occupy.
        """
        loaded = self._normalize_cartridge(cartridge)
        if loaded is None:
            raise ValueError("cartridge is required")
        self.cartridge = loaded
        self.status.active_cartridge = loaded.id
        self.add_event("CARTRIDGE_LOADED", stage="core", metadata={"cartridge": loaded.id})
        return loaded

    def assemble_runtime(self) -> dict[str, Any]:
        """Return the current active runtime mix without executing behavior."""
        return {
            "cartridge": asdict(self.cartridge) if self.cartridge else None,
            "license": self.config.license,
            "deployment": self.config.deployment,
            "admin_mix": self.config.admin_mix,
            "governance": self.get_governance(),
            "pipeline": self.get_pipeline_map(),
            "status": self.get_status(),
            "notices": self.get_notices(),
            "events": self.get_events(),
        }

    def add_event(
        self,
        event: str,
        *,
        stage: str | None = None,
        packet_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> RuntimeEvent:
        """Add a safe runtime event for diagnostics."""
        runtime_event = RuntimeEvent(
            event=event,
            stage=stage,
            packet_id=packet_id,
            metadata=metadata or {},
        )
        self.events.append(runtime_event)
        return runtime_event

    def get_events(self) -> list[dict[str, Any]]:
        """Return safe operator-visible runtime events."""
        return [asdict(event) for event in self.events]

    def add_notice(
        self,
        title: str,
        message: str = "",
        severity: str = "info",
        metadata: dict[str, Any] | None = None,
    ) -> RuntimeNotice:
        """Add an operator-visible runtime notice."""
        notice = RuntimeNotice(
            title=title,
            message=message,
            severity=severity,
            metadata=metadata or {},
        )
        self.notices.append(notice)
        return notice

    def remove_notice(self, title: str) -> bool:
        """Deactivate notices matching the supplied title."""
        removed = False
        for notice in self.notices:
            if notice.title == title and notice.active:
                notice.active = False
                removed = True
        return removed

    def get_notices(self, *, active_only: bool = True) -> list[dict[str, Any]]:
        """Return safe operator-visible runtime notices."""
        notices = self.notices
        if active_only:
            notices = [notice for notice in notices if notice.active]
        return [asdict(notice) for notice in notices]
