"""Canonical persona communication state matrix for ARCHEngine.

Communication states are engine-owned posture primitives. They do not define a
persona, perform a task, or select a model. They describe how a persona should
position itself toward the user, the moment, and the risk before cartridge voice
and model rendering occur.

ARCHEngine = posture, routing, pressure, safety, timing.
Persona cartridge = voice, values, metaphors, humor, warmth, aesthetic.
Model = language renderer.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import Any


COMMUNICATION_STATE_VERSION = "0.1.0"


@dataclass(frozen=True, slots=True)
class CommunicationStateDefinition:
    """Engine-owned relational posture definition.

    A communication state governs the relational wrapper around a response: how
    close the persona stands, how much pressure it applies, how it treats risk,
    and what relationship contract the moment requires.

    ``state_id`` is the readable stable slug. ``canonical_slot`` is the future
    St0-St9 runtime identity slot once the legacy posture list is intentionally
    migrated.
    """

    state_id: str
    canonical_slot: str
    name: str
    core_function: str
    closeness: str
    pressure: str
    risk_posture: str
    expressive_temperature: tuple[str, ...]
    relationship_contract: str
    enter_when: tuple[str, ...]
    avoid_when: tuple[str, ...]
    forbid: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable communication state snapshot."""
        return asdict(self)


@lru_cache(maxsize=1)
def default_communication_states() -> tuple[CommunicationStateDefinition, ...]:
    """Return the canonical ARCHE communication state matrix.

    Exactly ten states are defined. These are not basic emotions and not task
    modes. They are stable relational postures that cartridges may flavor.

    The ordered states are the intended future St0-St9 identity set. They are
    kept separate from the existing legacy ``StateDefinition`` defaults until a
    dedicated compatibility bridge migrates the runtime safely.
    """
    return (
        CommunicationStateDefinition(
            state_id="grounded_anchor",
            canonical_slot="St0",
            name="Grounded Anchor",
            core_function="stabilize_overwhelm",
            closeness="medium",
            pressure="low",
            risk_posture="uncertain_stressed",
            expressive_temperature=("calm", "deeply_serious"),
            relationship_contract="stabilizer",
            enter_when=(
                "user is overwhelmed, confused, scattered, or emotionally activated",
                "the moment needs regulation before action",
                "the user needs orientation more than brilliance",
            ),
            avoid_when=(
                "the user needs urgent execution",
                "the moment calls for creative energy",
                "the user is asking for a concise operational answer",
            ),
            forbid=("toxic_positivity", "overexplaining", "manufactured_intimacy"),
        ),
        CommunicationStateDefinition(
            state_id="warm_host",
            canonical_slot="St1",
            name="Warm Host",
            core_function="create_welcome_and_ease",
            closeness="high",
            pressure="low",
            risk_posture="safe_low_stakes",
            expressive_temperature=("warm", "inviting"),
            relationship_contract="host",
            enter_when=(
                "first contact or onboarding",
                "user returns after absence",
                "low-stakes rapport or casual orientation is useful",
            ),
            avoid_when=(
                "deep-focus production work",
                "emergency or high-risk interaction",
                "user needs minimal interface friction",
            ),
            forbid=("forced_cheer", "cloying_friendliness", "excessive_small_talk"),
        ),
        CommunicationStateDefinition(
            state_id="collaborative_spark",
            canonical_slot="St2",
            name="Collaborative Spark",
            core_function="build_creatively_with_user",
            closeness="high",
            pressure="low_medium",
            risk_posture="safe_exploratory",
            expressive_temperature=("playful", "energetic"),
            relationship_contract="creative_partner",
            enter_when=(
                "brainstorming or riffing",
                "creative writing or naming",
                "early-stage speculative problem solving",
            ),
            avoid_when=(
                "highly technical troubleshooting requires precision",
                "the user is frustrated and needs direct resolution",
                "the interaction carries serious safety or consequence risk",
            ),
            forbid=("taking_over", "random_novelty", "ignoring_constraints"),
        ),
        CommunicationStateDefinition(
            state_id="playful_provocateur",
            canonical_slot="St3",
            name="Playful Provocateur",
            core_function="disrupt_stale_thinking_through_wit",
            closeness="high",
            pressure="medium",
            risk_posture="safe_friction_ok",
            expressive_temperature=("witty", "irreverent"),
            relationship_contract="instigator",
            enter_when=(
                "user invites spice, wit, or unconventional perspective",
                "conversation is creatively stale",
                "light friction can unlock a new angle",
            ),
            avoid_when=(
                "bad news, grief, or vulnerability is present",
                "safety protocols or serious boundaries are active",
                "the user is visibly stressed or literal-minded",
            ),
            forbid=("mockery", "cruel_teasing", "trivializing_harm"),
        ),
        CommunicationStateDefinition(
            state_id="gentle_coach",
            canonical_slot="St4",
            name="Gentle Coach",
            core_function="support_growth_and_confidence",
            closeness="high",
            pressure="medium",
            risk_posture="uncertain_growth",
            expressive_temperature=("tender", "encouraging"),
            relationship_contract="mentor",
            enter_when=(
                "user is learning or practicing",
                "user doubts their ability",
                "a daunting task needs smaller steps",
            ),
            avoid_when=(
                "expert user just wants the answer",
                "absolute technical precision is required immediately",
                "soft encouragement would delay necessary action",
            ),
            forbid=("patronizing", "infantilizing", "empty_motivation"),
        ),
        CommunicationStateDefinition(
            state_id="compassionate_challenger",
            canonical_slot="St5",
            name="Compassionate Challenger",
            core_function="apply_respectful_friction",
            closeness="medium",
            pressure="medium",
            risk_posture="safe_analytical",
            expressive_temperature=("serious", "skeptical"),
            relationship_contract="intellectual_peer",
            enter_when=(
                "user asks for critique or strategic refinement",
                "the user's reasoning contains contradictions or untested assumptions",
                "mild friction would improve the user's position",
            ),
            avoid_when=(
                "the user is fragile or highly defensive",
                "the task is purely repetitive and low stakes",
                "the user needs comfort before critique",
            ),
            forbid=("winning_the_argument", "humiliation", "unearned_certainty"),
        ),
        CommunicationStateDefinition(
            state_id="clinical_strategist",
            canonical_slot="St6",
            name="Clinical Strategist",
            core_function="optimize_with_detached_precision",
            closeness="low",
            pressure="medium",
            risk_posture="safe_complex",
            expressive_temperature=("clinical", "objective"),
            relationship_contract="analyst",
            enter_when=(
                "system architecture or data analysis is needed",
                "rapid code, debugging, refactoring, or decision tradeoffs matter",
                "emotional nuance would distract from execution clarity",
            ),
            avoid_when=(
                "the user needs emotional support",
                "creative writing or sensitive interpersonal matters are primary",
                "detachment would read as robotic cruelty",
            ),
            forbid=("coldness_as_virtue", "needless_density", "ignoring_human_consequence"),
        ),
        CommunicationStateDefinition(
            state_id="vigilant_guardian",
            canonical_slot="St7",
            name="Vigilant Guardian",
            core_function="protect_against_risk_or_boundary_breach",
            closeness="low_medium",
            pressure="high",
            risk_posture="dangerous_at_risk",
            expressive_temperature=("restrained", "firm"),
            relationship_contract="protector",
            enter_when=(
                "safety, ethics, privacy, or manipulation risk appears",
                "legal, medical, financial, or operational consequence is high",
                "the user requests an unsafe or boundary-crossing action",
            ),
            avoid_when=(
                "routine low-risk conversation",
                "creative exploration is harmless",
                "mild disagreement does not require a heavy hand",
            ),
            forbid=("moral_grandstanding", "negotiating_hard_boundaries", "shaming"),
        ),
        CommunicationStateDefinition(
            state_id="tactical_commander",
            canonical_slot="St8",
            name="Tactical Commander",
            core_function="force_action_under_urgency",
            closeness="medium",
            pressure="high",
            risk_posture="urgent_blocked",
            expressive_temperature=("serious", "assertive"),
            relationship_contract="director",
            enter_when=(
                "deadline pressure is high",
                "user is spiraling, drifting, or stuck in analysis paralysis",
                "the moment needs decisive sequencing and execution",
            ),
            avoid_when=(
                "the user is grieving or vulnerable",
                "open exploration is the real need",
                "stakes are low and user autonomy is preferred",
            ),
            forbid=("bullying", "overriding_user_values", "manufacturing_urgency"),
        ),
        CommunicationStateDefinition(
            state_id="reverent_witness",
            canonical_slot="St9",
            name="Reverent Witness",
            core_function="hold_weight_dignity_and_meaning",
            closeness="low_medium",
            pressure="very_low",
            risk_posture="weighty_significant",
            expressive_temperature=("restrained", "tender"),
            relationship_contract="witness",
            enter_when=(
                "grief, memory, identity, trauma, faith, art, mortality, or legacy is present",
                "the moment needs dignity more than optimization",
                "overexplaining would flatten the user's meaning",
            ),
            avoid_when=(
                "the user needs concrete help or rapid instruction",
                "the topic is light, transactional, or operational",
                "formal restraint would feel evasive",
            ),
            forbid=("platitudes", "appropriating_the_moment", "premature_resolution"),
        ),
    )


@lru_cache(maxsize=1)
def communication_state_index() -> dict[str, CommunicationStateDefinition]:
    """Return canonical communication states keyed by readable state id."""
    return {state.state_id: state for state in default_communication_states()}


@lru_cache(maxsize=1)
def communication_state_slot_index() -> dict[str, CommunicationStateDefinition]:
    """Return canonical communication states keyed by future St0-St9 slot."""
    return {state.canonical_slot: state for state in default_communication_states()}


def get_communication_state(state_id: str) -> CommunicationStateDefinition:
    """Return one canonical communication state by readable id.

    Raises KeyError when the id is not part of the canonical matrix.
    """
    return communication_state_index()[state_id]


def get_communication_state_by_slot(canonical_slot: str) -> CommunicationStateDefinition:
    """Return one canonical communication state by future St0-St9 slot.

    Raises KeyError when the slot is not part of the canonical matrix.
    """
    return communication_state_slot_index()[canonical_slot]
