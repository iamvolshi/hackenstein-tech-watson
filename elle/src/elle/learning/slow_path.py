"""Slow Learning progression coordinator and cognitive judgment boundary for ELLE.

Turn sequence: Event -> Parcel -> gated Procedure assessments -> Gossip
(GRAY default) -> deterministic signal computation -> optional CognitiveProvider
judgment. Deterministic mechanics stay separate from semantic model judgment.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence

from elle._internal import _freeze, _sequence
from elle.domain.ancestry import ProvenanceTrace
from elle.domain.assessment import Assessment
from elle.domain.concern import Concern
from elle.domain.event import Event
from elle.domain.gossip import Gossip, GossipState
from elle.domain.observation import DevelopmentalObservation
from elle.domain.parcel import Parcel
from elle.domain.procedure import Procedure
from elle.domain.rule import Rule
from elle.domain.scope import RuleScope
from elle.interfaces.cognitive import (
    CognitiveProvider,
    CognitiveRequest,
    CognitiveResponse,
)
from elle.interfaces.epistemic import EpistemicEvidence
from elle.learning.epistemic_trigger import EpistemicTriggerPolicy
from elle.learning.judgment_strategy import JudgmentAction, JudgmentStrategy
from elle.learning.maturity_policy import MaturityPolicy
from elle.maturity.signals import DevelopmentalSignalProfile


def _is_async_callable(func: Any) -> bool:
    """True for coroutine functions and callables whose ``__call__`` is one."""
    if inspect.iscoroutinefunction(func):
        return True
    return callable(func) and inspect.iscoroutinefunction(func.__call__)


@dataclass(frozen=True)
class SlowPathProgressionResult:
    """Immutable result produced by one progression turn through the Slow Learning pathway."""

    parcel: Parcel
    assessments: tuple[Assessment, ...]
    gossip: Gossip
    signal_profile: DevelopmentalSignalProfile
    provenance_trace: ProvenanceTrace
    rule: Optional[Rule] = None
    cognitive_response: Optional[CognitiveResponse] = None
    epistemic_inquiry_requested: bool = False
    epistemic_inquiry_token: Optional[str] = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "assessments", _sequence(self.assessments, "assessments"))
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze(self.metadata))
        if not isinstance(self.epistemic_inquiry_requested, bool):
            raise TypeError("epistemic_inquiry_requested must be a bool")
        if self.epistemic_inquiry_token is not None and not isinstance(
            self.epistemic_inquiry_token, str
        ):
            raise TypeError("epistemic_inquiry_token must be a string or None")
        if self.epistemic_inquiry_token is not None and not self.epistemic_inquiry_requested:
            raise ValueError("epistemic_inquiry_token requires epistemic_inquiry_requested")


class SlowPathCoordinator:
    """Orchestrates the slow-learning developmental progression and cognitive boundary.

    Maintains strict separation between deterministic assessment/signal computation
    and non-deterministic / bounded cognitive judgment.
    """

    def __init__(
        self,
        concerns: Optional[Sequence[Concern]] = None,
        procedures: Optional[Sequence[Procedure]] = None,
        cognitive_provider: Optional[CognitiveProvider] = None,
        strategy: Optional[JudgmentStrategy] = None,
        maturity_policy: Optional[MaturityPolicy] = None,
        epistemic_trigger_policy: Optional[EpistemicTriggerPolicy] = None,
    ) -> None:
        if concerns is not None and any(not isinstance(item, Concern) for item in concerns):
            raise TypeError("concerns must contain only Concern instances")
        if procedures is not None and any(not isinstance(item, Procedure) for item in procedures):
            raise TypeError("procedures must contain only Procedure instances")
        self._concerns: tuple[Concern, ...] = tuple(() if concerns is None else concerns)
        self._procedures: tuple[Procedure, ...] = tuple(() if procedures is None else procedures)
        self._cognitive_provider = cognitive_provider
        # The judgment policy is pluggable; the keyword ladder stays the
        # default so existing callers see identical behavior.
        self._strategy = strategy if strategy is not None else JudgmentStrategy()
        # The scheduling policy is pluggable and manual-only by default:
        # with no policy wired, judgment never fires automatically. The
        # pressure formula/weights/thresholds GRAYs live in policy
        # implementations, never here (OCME-005).
        self._maturity_policy = maturity_policy
        # The ERIE trigger policy is pluggable and manual-only by default:
        # with no policy wired, scheduling never fires automatically. A
        # trigger records attention only — never an inquiry, never evidence
        # (OCME-008).
        self._epistemic_trigger_policy = epistemic_trigger_policy

    @property
    def concerns(self) -> tuple[Concern, ...]:
        return self._concerns

    @property
    def procedures(self) -> tuple[Procedure, ...]:
        return self._procedures

    @property
    def cognitive_provider(self) -> Optional[CognitiveProvider]:
        return self._cognitive_provider

    @property
    def maturity_policy(self) -> Optional[MaturityPolicy]:
        return self._maturity_policy

    @property
    def epistemic_trigger_policy(self) -> Optional[EpistemicTriggerPolicy]:
        return self._epistemic_trigger_policy

    def _require_sync_provider(self) -> None:
        """Reject an async provider on the synchronous entry points."""
        selected_provider = self._cognitive_provider
        if selected_provider is not None and _is_async_callable(selected_provider.complete):
            raise TypeError(
                "CognitiveProvider.complete is asynchronous; use run_progression_turn_async"
            )

    def _policy_requests_judgment(
        self, signal_profile: DevelopmentalSignalProfile, schedule_judgment: bool
    ) -> bool:
        """Ask the wired policy whether this turn's pressure warrants cognition.

        Manual-only by default: without a policy (or without the scheduling
        flag), automatic judgment never fires.
        """
        if not schedule_judgment or self._maturity_policy is None:
            return False
        return self._maturity_policy.should_schedule_judgment(signal_profile)

    def filter_applicable_procedures(
        self,
        parcel: Parcel,
        concerns: Optional[Sequence[Concern]] = None,
        procedures: Optional[Sequence[Procedure]] = None,
    ) -> tuple[Procedure, ...]:
        """Determines active procedures gated by enabled concerns applicable to the parcel."""
        from elle.learning.stages import filter_procedures

        candidate_concerns = concerns if concerns is not None else self._concerns
        procs = procedures if procedures is not None else self._procedures
        return filter_procedures(parcel, candidate_concerns, procs)

    def process_event_to_parcel(
        self,
        event: Event,
        observations: Optional[Sequence[DevelopmentalObservation]] = None,
        initial_trace: Optional[ProvenanceTrace] = None,
        context: Optional[Mapping[str, Any]] = None,
    ) -> tuple[Parcel, tuple[Assessment, ...], ProvenanceTrace]:
        """Accumulates Event into Parcel, executes gated procedures, and generates Assessments."""
        from elle.learning.stages import accumulate_parcel

        return accumulate_parcel(
            event,
            self._concerns,
            self._procedures,
            observations=observations,
            initial_trace=initial_trace,
            context=context,
        )

    def compute_signals(
        self,
        parcel: Parcel,
        observations: Optional[Sequence[DevelopmentalObservation]] = None,
        assessments: Optional[Sequence[Assessment]] = None,
    ) -> DevelopmentalSignalProfile:
        """Deterministic calculation of developmental signal profiles."""
        obs = tuple(observations if observations is not None else parcel.observations)
        asms = tuple(assessments if assessments is not None else parcel.assessments)
        return DevelopmentalSignalProfile.compute(
            events_or_parcels=(parcel.event,),
            observations=obs,
            assessments=asms,
        )

    def update_or_create_gossip(
        self,
        thesis: str,
        parcel: Parcel,
        existing_gossip: Optional[Gossip] = None,
        observations: Optional[Sequence[DevelopmentalObservation]] = None,
        state: GossipState | str | None = None,
        trace: Optional[ProvenanceTrace] = None,
    ) -> tuple[Gossip, Parcel, ProvenanceTrace]:
        """Maintains Gossip state, ensuring GossipState.GRAY default and recording history.

        When ``state`` is None the existing gossip keeps its current state and a
        newly created gossip defaults to GRAY; an explicit ``state`` forces it.
        """
        from elle.learning.stages import maintain_gossip

        return maintain_gossip(
            thesis,
            parcel,
            existing_gossip=existing_gossip,
            observations=observations,
            state=state,
            trace=trace,
        )

    def _prepare_cognitive_judgment(
        self,
        gossip: Gossip,
        signal_profile: DevelopmentalSignalProfile,
        scope: RuleScope,
        prompt_directive: Optional[str],
        provider: Optional[CognitiveProvider],
        provenance_trace: Optional[ProvenanceTrace],
        evidence: Optional[Sequence[EpistemicEvidence]] = None,
    ) -> tuple[Optional[CognitiveProvider], ProvenanceTrace, Optional[CognitiveRequest]]:
        """Shared judgment pre-work: guards, skip path, and request assembly.

        Returns the active provider, the working trace, and the assembled
        request. With no provider configured, the trace carries a
        ``cognitive_judgment_skipped`` node and provider/request are None.
        """
        active_provider = provider if provider is not None else self._cognitive_provider
        if provenance_trace is not None and not provenance_trace.verify_integrity():
            raise ValueError("provenance_trace must be a valid provenance trace")
        trace = (
            provenance_trace
            if provenance_trace is not None
            else ProvenanceTrace.create_root(
                "cognitive_judgment",
                metadata={"gossip_id": gossip.gossip_id},
            )
        )
        if active_provider is None:
            # Without model judgment, preserve the current unresolved state.
            trace = trace.extend(
                "cognitive_judgment_skipped",
                metadata={"reason": "no_provider_configured", "state": gossip.state.value},
            )
            return None, trace, None
        if gossip.state in (GossipState.RESOLVED, GossipState.DISCARDED):
            # Terminal lifecycle states are final: re-judging a concluded or
            # discarded thesis could silently demote it (e.g. an ambiguous
            # response mapping to GRAY), contradicting the store's own
            # terminal-transition guard.
            raise ValueError(
                f"cannot request cognitive judgment on a gossip in terminal "
                f"state {gossip.state.value}"
            )
        from elle.learning.stages import build_judgment_request

        req = build_judgment_request(
            gossip, signal_profile, scope, prompt_directive, self._strategy, evidence
        )
        return active_provider, trace, req

    def _apply_cognitive_judgment(
        self,
        gossip: Gossip,
        signal_profile: DevelopmentalSignalProfile,
        scope: RuleScope,
        prompt_directive: Optional[str],
        response: CognitiveResponse,
        judgment: JudgmentAction,
        trace: ProvenanceTrace,
        provider_id: str,
    ) -> tuple[Gossip, Optional[Rule], ProvenanceTrace]:
        """Shared judgment post-work: conditional Rule formation and the
        ``cognitive_resolution`` provenance node."""
        from elle.learning.stages import apply_judgment

        return apply_judgment(
            gossip,
            signal_profile,
            scope,
            prompt_directive,
            response,
            judgment,
            trace,
            provider_id,
        )

    def perform_cognitive_judgment(
        self,
        gossip: Gossip,
        signal_profile: DevelopmentalSignalProfile,
        scope: RuleScope,
        prompt_directive: Optional[str] = None,
        provider: Optional[CognitiveProvider] = None,
        provenance_trace: Optional[ProvenanceTrace] = None,
        epistemic_evidence: Optional[Sequence[EpistemicEvidence]] = None,
    ) -> tuple[Gossip, Optional[Rule], Optional[CognitiveResponse], ProvenanceTrace]:
        """Delegates bounded semantic judgment to a synchronous CognitiveProvider.

        Deterministic mechanics calculate signals; the pluggable strategy owns
        what the response means and conditional Rule formation executes here.
        Preserves all intermediate ancestral nodes.
        """
        active_provider, trace, req = self._prepare_cognitive_judgment(
            gossip,
            signal_profile,
            scope,
            prompt_directive,
            provider,
            provenance_trace,
            epistemic_evidence,
        )
        if active_provider is None or req is None:
            return gossip, None, None, trace
        if _is_async_callable(active_provider.complete):
            raise TypeError(
                "CognitiveProvider.complete is asynchronous; use "
                "perform_cognitive_judgment_async or run_progression_turn_async"
            )
        response = active_provider.complete(req)
        if inspect.isawaitable(response):
            close = getattr(response, "close", None)
            if callable(close):
                close()
            raise TypeError(
                "CognitiveProvider.complete is asynchronous; use "
                "perform_cognitive_judgment_async or run_progression_turn_async"
            )
        if not isinstance(response, CognitiveResponse):
            raise TypeError("CognitiveProvider.complete must return CognitiveResponse")
        judgment = self._strategy.judge(response)
        updated_gossip, rule, trace = self._apply_cognitive_judgment(
            gossip,
            signal_profile,
            scope,
            prompt_directive,
            response,
            judgment,
            trace,
            active_provider.provider_id(),
        )
        return updated_gossip, rule, response, trace

    async def perform_cognitive_judgment_async(
        self,
        gossip: Gossip,
        signal_profile: DevelopmentalSignalProfile,
        scope: RuleScope,
        prompt_directive: Optional[str] = None,
        provider: Optional[CognitiveProvider] = None,
        provenance_trace: Optional[ProvenanceTrace] = None,
        epistemic_evidence: Optional[Sequence[EpistemicEvidence]] = None,
    ) -> tuple[Gossip, Optional[Rule], Optional[CognitiveResponse], ProvenanceTrace]:
        """Perform judgment through the asynchronous provider protocol."""
        active_provider, trace, req = self._prepare_cognitive_judgment(
            gossip,
            signal_profile,
            scope,
            prompt_directive,
            provider,
            provenance_trace,
            epistemic_evidence,
        )
        if active_provider is None or req is None:
            return gossip, None, None, trace
        if not _is_async_callable(active_provider.complete):
            raise TypeError(
                "CognitiveProvider.complete is synchronous; use "
                "perform_cognitive_judgment or run_progression_turn"
            )
        response = await active_provider.complete(req)
        if not isinstance(response, CognitiveResponse):
            raise TypeError("CognitiveProvider.complete must return CognitiveResponse")
        judgment = self._strategy.judge(response)
        updated_gossip, rule, result_trace = self._apply_cognitive_judgment(
            gossip,
            signal_profile,
            scope,
            prompt_directive,
            response,
            judgment,
            trace,
            active_provider.provider_id(),
        )
        return updated_gossip, rule, response, result_trace

    def _policy_requests_epistemic(
        self, gossip: Gossip, signal_profile: DevelopmentalSignalProfile, schedule: bool
    ) -> bool:
        """Ask the wired trigger policy whether this turn should ask ERIE.

        Manual-only by default: without a policy (or without the scheduling
        flag), the trigger never fires automatically. An explicit manual
        request is handled by the caller, not here.
        """
        if not schedule or self._epistemic_trigger_policy is None:
            return False
        return self._epistemic_trigger_policy.should_query_grounding(gossip, signal_profile)

    def _maybe_trigger_epistemic(
        self, gossip: Gossip, trace: ProvenanceTrace
    ) -> tuple[bool, ProvenanceTrace, Optional[str]]:
        """Record ERIE attention: an ``epistemic_inquiry_requested`` node.

        Returns (triggered, trace, token). The token is the new node's id —
        an opaque handoff placeholder, not an ``EpistemicInquiry``: the
        question-representation GRAY stays unresolved.
        """
        extended = trace.extend(
            "epistemic_inquiry_requested",
            metadata={"gossip_id": gossip.gossip_id, "state": gossip.state.value},
        )
        return True, extended, extended.current_node_id

    def _progress_turn_prefix(
        self,
        event: Event,
        thesis: str,
        observations: Optional[Sequence[DevelopmentalObservation]],
        existing_gossip: Optional[Gossip],
        context: Optional[Mapping[str, Any]],
    ) -> tuple[Parcel, tuple[Assessment, ...], Gossip, DevelopmentalSignalProfile, ProvenanceTrace]:
        """Shared turn pre-work: parcel accumulation, gossip maintenance, signals."""
        parcel, assessments, trace = self.process_event_to_parcel(
            event=event,
            observations=observations,
            context=context,
        )
        # Gossip state maintenance (defaults to GRAY)
        gossip, parcel, trace = self.update_or_create_gossip(
            thesis=thesis,
            parcel=parcel,
            existing_gossip=existing_gossip,
            observations=observations,
            trace=trace,
        )
        signal_profile = self.compute_signals(
            parcel=parcel,
            observations=observations,
            assessments=assessments,
        )
        return parcel, assessments, gossip, signal_profile, trace

    def _progress_turn_result(
        self,
        parcel: Parcel,
        assessments: tuple[Assessment, ...],
        gossip: Gossip,
        signal_profile: DevelopmentalSignalProfile,
        trace: ProvenanceTrace,
        rule: Optional[Rule],
        response: Optional[CognitiveResponse],
        context: Optional[Mapping[str, Any]],
        epistemic_inquiry_requested: bool = False,
        epistemic_inquiry_token: Optional[str] = None,
    ) -> SlowPathProgressionResult:
        """Assemble the immutable turn result."""
        return SlowPathProgressionResult(
            parcel=parcel,
            assessments=assessments,
            gossip=gossip,
            signal_profile=signal_profile,
            provenance_trace=trace,
            rule=rule,
            cognitive_response=response,
            epistemic_inquiry_requested=epistemic_inquiry_requested,
            epistemic_inquiry_token=epistemic_inquiry_token,
            metadata=dict(context or {}),
        )

    def run_progression_turn(
        self,
        event: Event,
        scope: RuleScope,
        thesis: str,
        observations: Optional[Sequence[DevelopmentalObservation]] = None,
        existing_gossip: Optional[Gossip] = None,
        trigger_cognitive_judgment: bool = False,
        schedule_judgment: bool = False,
        request_epistemic_grounding: bool = False,
        schedule_epistemic_grounding: bool = False,
        prompt_directive: Optional[str] = None,
        context: Optional[Mapping[str, Any]] = None,
        epistemic_evidence: Optional[Sequence[EpistemicEvidence]] = None,
    ) -> SlowPathProgressionResult:
        """Executes a full turn of the slow learning developmental sequence.

        ``trigger_cognitive_judgment`` forces judgment this turn (manual).
        ``schedule_judgment`` asks the wired ``MaturityPolicy`` whether the
        measured pressure warrants it; with no policy wired, scheduling is
        manual-only and the flag has no effect.

        ``request_epistemic_grounding`` forces an ERIE attention record this
        turn (manual). ``schedule_epistemic_grounding`` asks the wired
        ``EpistemicTriggerPolicy``; with no policy wired it has no effect.
        A trigger records attention only — no inquiry is built, no provider
        is called.
        """
        if trigger_cognitive_judgment:
            self._require_sync_provider()
        parcel, assessments, gossip, signal_profile, trace = self._progress_turn_prefix(
            event, thesis, observations, existing_gossip, context
        )
        judgment_requested = trigger_cognitive_judgment or self._policy_requests_judgment(
            signal_profile, schedule_judgment
        )
        if judgment_requested and not trigger_cognitive_judgment:
            self._require_sync_provider()
        rule: Optional[Rule] = None
        cog_response: Optional[CognitiveResponse] = None
        if judgment_requested:
            gossip, rule, cog_response, trace = self.perform_cognitive_judgment(
                gossip=gossip,
                signal_profile=signal_profile,
                scope=scope,
                prompt_directive=prompt_directive,
                provenance_trace=trace,
                epistemic_evidence=epistemic_evidence,
            )
        epistemic_requested = request_epistemic_grounding or self._policy_requests_epistemic(
            gossip, signal_profile, schedule_epistemic_grounding
        )
        epistemic_token: Optional[str] = None
        if epistemic_requested:
            _, trace, epistemic_token = self._maybe_trigger_epistemic(gossip, trace)
        return self._progress_turn_result(
            parcel,
            assessments,
            gossip,
            signal_profile,
            trace,
            rule,
            cog_response,
            context,
            epistemic_requested,
            epistemic_token,
        )

    async def run_progression_turn_async(
        self,
        event: Event,
        scope: RuleScope,
        thesis: str,
        observations: Optional[Sequence[DevelopmentalObservation]] = None,
        existing_gossip: Optional[Gossip] = None,
        trigger_cognitive_judgment: bool = False,
        schedule_judgment: bool = False,
        request_epistemic_grounding: bool = False,
        schedule_epistemic_grounding: bool = False,
        prompt_directive: Optional[str] = None,
        context: Optional[Mapping[str, Any]] = None,
        epistemic_evidence: Optional[Sequence[EpistemicEvidence]] = None,
    ) -> SlowPathProgressionResult:
        """Asynchronous progression entry point for async cognitive providers.

        ``schedule_judgment`` asks the wired ``MaturityPolicy`` whether the
        measured pressure warrants judgment; manual-only by default.
        ``request_epistemic_grounding`` / ``schedule_epistemic_grounding``
        behave as in :meth:`run_progression_turn`.
        """
        parcel, assessments, gossip, signal_profile, trace = self._progress_turn_prefix(
            event, thesis, observations, existing_gossip, context
        )
        judgment_requested = trigger_cognitive_judgment or self._policy_requests_judgment(
            signal_profile, schedule_judgment
        )
        rule: Optional[Rule] = None
        response: Optional[CognitiveResponse] = None
        if judgment_requested:
            gossip, rule, response, trace = await self.perform_cognitive_judgment_async(
                gossip=gossip,
                signal_profile=signal_profile,
                scope=scope,
                prompt_directive=prompt_directive,
                provenance_trace=trace,
                epistemic_evidence=epistemic_evidence,
            )
        epistemic_requested = request_epistemic_grounding or self._policy_requests_epistemic(
            gossip, signal_profile, schedule_epistemic_grounding
        )
        epistemic_token: Optional[str] = None
        if epistemic_requested:
            _, trace, epistemic_token = self._maybe_trigger_epistemic(gossip, trace)
        return self._progress_turn_result(
            parcel,
            assessments,
            gossip,
            signal_profile,
            trace,
            rule,
            response,
            context,
            epistemic_requested,
            epistemic_token,
        )
