"""Pure turn-pipeline stages for slow learning (extracted from SlowPathCoordinator).

Each function takes explicit inputs and owns one behavior, so a change to
one stage lands in one obvious place. The coordinator keeps its public API
and delegates here; tests may also target these stages directly.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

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
    CognitiveMessage,
    CognitiveRequest,
    CognitiveResponse,
    CognitiveRole,
)
from elle.interfaces.epistemic import EpistemicEvidence
from elle.learning.judgment_strategy import JudgmentAction, JudgmentStrategy
from elle.maturity.signals import DevelopmentalSignalProfile, stability_ratio


def filter_procedures(
    parcel: Parcel,
    concerns: Sequence[Concern],
    procedures: Sequence[Procedure],
) -> tuple[Procedure, ...]:
    """Active procedures gated by enabled concerns applicable to the parcel."""
    if not isinstance(parcel, Parcel):
        raise TypeError("parcel must be a Parcel")
    if any(not isinstance(concern, Concern) for concern in concerns):
        raise TypeError("concerns must contain only Concern instances")
    active_concerns = {c.concern_id for c in concerns if c.enabled}
    if any(not isinstance(proc, Procedure) for proc in procedures):
        raise TypeError("procedures must contain only Procedure instances")

    applicable: list[Procedure] = []
    for proc in procedures:
        # Concern gating: procedure must belong to an enabled concern
        if proc.concern_id not in active_concerns:
            continue
        if proc.is_applicable(parcel):
            applicable.append(proc)
    return tuple(applicable)


def accumulate_parcel(
    event: Event,
    concerns: Sequence[Concern],
    procedures: Sequence[Procedure],
    observations: Optional[Sequence[DevelopmentalObservation]] = None,
    initial_trace: Optional[ProvenanceTrace] = None,
    context: Optional[Mapping[str, Any]] = None,
) -> tuple[Parcel, tuple[Assessment, ...], ProvenanceTrace]:
    """Accumulate Event into Parcel and execute gated procedures."""
    if not isinstance(event, Event):
        raise TypeError("event must be an Event")
    if initial_trace is not None and not isinstance(initial_trace, ProvenanceTrace):
        raise TypeError("initial_trace must be a ProvenanceTrace or None")
    trace = (
        initial_trace
        if initial_trace is not None
        else ProvenanceTrace.create_root(
            "slow_learning_progression",
            metadata={"event_id": event.event_id, "event_type": event.event_type},
        )
    )
    if not trace.verify_integrity():
        raise ValueError("initial_trace must be a valid provenance trace")

    parcel = Parcel.create(
        event=event,
        observations=observations,
        provenance_traces=[trace],
        metadata=context,
    )

    applicable_procs = filter_procedures(parcel, concerns, procedures)
    assessments: list[Assessment] = []
    seen_assessment_ids: set[str] = set()
    eval_context = dict(context or {})

    for proc in applicable_procs:
        assessment = proc.evaluate(parcel, **eval_context)
        if not isinstance(assessment, Assessment):
            raise TypeError(
                f"Procedure {proc.procedure_id!r} returned "
                f"{type(assessment).__name__}, expected Assessment"
            )
        if (
            assessment.procedure_id != proc.procedure_id
            or assessment.concern_id != proc.concern_id
        ):
            raise ValueError(
                f"Procedure {proc.procedure_id!r} returned an Assessment with "
                "mismatched procedure_id or concern_id"
            )
        if assessment.assessment_id in seen_assessment_ids:
            # A duplicate ID would silently vanish from the parcel (its
            # accumulation is idempotent per ID) while remaining in the
            # returned tuple, desynchronizing the two.
            raise ValueError(
                f"Procedure {proc.procedure_id!r} returned duplicate "
                f"assessment_id {assessment.assessment_id!r}"
            )
        seen_assessment_ids.add(assessment.assessment_id)
        assessments.append(assessment)
        parcel = parcel.add_assessment(assessment)
        # Verdict was string-normalized by Assessment unless it fell outside
        # the enum, in which case it remains a plain str.
        raw_verdict = assessment.verdict
        trace = trace.extend(
            "procedure_assessment",
            metadata={
                "procedure_id": proc.procedure_id,
                "concern_id": proc.concern_id,
                "verdict": getattr(raw_verdict, "value", raw_verdict),
                "confidence": assessment.confidence,
            },
        )

    parcel = parcel.add_provenance_trace(trace)
    return parcel, tuple(assessments), trace


def maintain_gossip(
    thesis: str,
    parcel: Parcel,
    existing_gossip: Optional[Gossip] = None,
    observations: Optional[Sequence[DevelopmentalObservation]] = None,
    state: GossipState | str | None = None,
    trace: Optional[ProvenanceTrace] = None,
) -> tuple[Gossip, Parcel, ProvenanceTrace]:
    """Maintain Gossip state; new gossip defaults to GRAY, explicit state forces it."""
    current_trace = trace or ProvenanceTrace.create_root(
        "gossip_maintenance",
        metadata={"thesis": thesis},
    )

    obs_to_add = tuple(observations if observations is not None else parcel.observations)
    if any(not isinstance(obs, DevelopmentalObservation) for obs in obs_to_add):
        raise TypeError("observations must contain only DevelopmentalObservation instances")
    resolved_state = None if state is None else GossipState(state)
    if existing_gossip is None:
        gossip = Gossip.create(
            thesis=thesis,
            state=resolved_state or GossipState.GRAY,
            observations=obs_to_add,
            provenance_references=[current_trace.current_node_id],
        )
        current_trace = current_trace.extend(
            "gossip_created",
            metadata={"gossip_id": gossip.gossip_id, "state": gossip.state.value},
        )
    else:
        if not isinstance(existing_gossip, Gossip):
            raise TypeError("existing_gossip must be a Gossip or None")
        if existing_gossip.thesis != thesis:
            raise ValueError("existing_gossip thesis does not match the supplied thesis")
        gossip = existing_gossip
        for obs in obs_to_add:
            if not any(
                existing.observation_id == obs.observation_id
                for existing in gossip.observations
            ):
                gossip = gossip.add_observation(obs)
        if resolved_state is not None and gossip.state != resolved_state:
            if gossip.state in (GossipState.RESOLVED, GossipState.DISCARDED):
                raise ValueError(
                    f"cannot transition a gossip in terminal state "
                    f"{gossip.state.value} to {resolved_state.value}"
                )
            gossip = gossip.with_state(resolved_state)
        current_trace = current_trace.extend(
            "gossip_updated",
            metadata={"gossip_id": gossip.gossip_id, "state": gossip.state.value},
        )

    updated_parcel = parcel.attach_gossip(gossip.gossip_id)
    return gossip, updated_parcel, current_trace


def build_judgment_request(
    gossip: Gossip,
    signal_profile: DevelopmentalSignalProfile,
    scope: RuleScope,
    prompt_directive: Optional[str],
    strategy: JudgmentStrategy,
    evidence: Optional[Sequence[EpistemicEvidence]] = None,
) -> CognitiveRequest:
    """Assemble the provider-independent judgment request (no I/O).

    External evidence, when supplied, joins the prompt as context only:
    the strategy still owns what the response means, and evidence never
    becomes judgment directly. With no evidence the prompt is identical
    to the historical rendering.
    """
    if evidence is not None:
        evidence = tuple(evidence)
        if any(not isinstance(item, EpistemicEvidence) for item in evidence):
            raise TypeError("evidence must contain only EpistemicEvidence instances")
    system_prompt = (
        "You are the cognitive judgment engine for ELLE slow learning. "
        "Analyze developmental gossip, signal profiles, and observations to reach a judgment: "
        + strategy.judgment_vocabulary()
    )
    user_content = (
        f"Gossip Thesis: {gossip.thesis}\n"
        f"Current State: {gossip.state.value}\n"
        f"Observation Count: {len(gossip.observations)}\n"
        f"Contradiction Ratio: {signal_profile.contradiction_ratio}\n"
        f"Stability Ratio: {stability_ratio(signal_profile)}\n"
        f"Scope Level: {scope.level.value} (namespace={scope.namespace}, scope_id={scope.scope_id})\n"
        f"Directive Goal: {prompt_directive or 'Synthesize validated rule if warranted'}"
    )
    if evidence:
        lines = []
        for item in evidence:
            claims = "; ".join(item.claims) if item.claims else "(no claims)"
            lines.append(
                f"- [{item.status.value}] confidence={item.confidence}: {claims} "
                f"(evidence_id={item.evidence_id})"
            )
        user_content += "\nExternal Grounding Evidence:\n" + "\n".join(lines)
    return CognitiveRequest(
        messages=(
            CognitiveMessage(role=CognitiveRole.SYSTEM, content=system_prompt),
            CognitiveMessage(role=CognitiveRole.USER, content=user_content),
        ),
        temperature=0.0,
        extra_parameters={
            "gossip_id": gossip.gossip_id,
            "scope": {
                "level": scope.level.value,
                "scope_id": scope.scope_id,
                "namespace": scope.namespace,
            },
        },
    )


def apply_judgment(
    gossip: Gossip,
    signal_profile: DevelopmentalSignalProfile,
    scope: RuleScope,
    prompt_directive: Optional[str],
    response: CognitiveResponse,
    judgment: JudgmentAction,
    trace: ProvenanceTrace,
    provider_id: str,
) -> tuple[Gossip, Optional[Rule], ProvenanceTrace]:
    """Conditional Rule formation and the ``cognitive_resolution`` node."""
    rule_trace = trace
    rule: Optional[Rule] = None
    if judgment.form_rule:
        directive = prompt_directive if prompt_directive is not None else gossip.thesis
        if not directive.strip():
            raise ValueError("rule directive must be non-empty when forming a Rule")
        rule_trace = trace.extend(
            "rule_formed_from_judgment",
            metadata={
                "gossip_id": gossip.gossip_id,
                "provider_id": provider_id,
                "thesis": gossip.thesis,
            },
        )
        rule = Rule.create(
            directive=directive,
            scope=scope,
            provenance_trace=rule_trace,
            rationale=response.content,
            confidence=stability_ratio(signal_profile),
            metadata={"source_gossip_id": gossip.gossip_id},
        )
    updated_gossip = gossip.with_state(judgment.state)
    result_trace = rule_trace.extend(
        "cognitive_resolution",
        metadata={
            "action": judgment.action,
            "initial_state": gossip.state.value,
            "resolved_state": updated_gossip.state.value,
            "provider_id": provider_id,
            "response_length": len(response.content),
        },
    )
    return updated_gossip, rule, result_trace
