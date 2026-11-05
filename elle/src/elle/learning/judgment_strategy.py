"""Pluggable judgment strategy for the slow-learning cognitive boundary.

Owns "what a cognitive response means": the policy mapping a CognitiveProvider's
output to a GossipState transition. Slow-path lifecycle orchestration stays in
``slow_path``; changing what CONCLUDED or REJECTED resolves to happens here and
only here. The default strategy is the historical inline keyword ladder with
one deliberate correction: rejection takes priority, so a response containing
both keywords can never form a Rule from a dismissed thesis.
"""

from __future__ import annotations

from dataclasses import dataclass

from elle.domain.gossip import GossipState
from elle.interfaces.cognitive import CognitiveResponse


@dataclass(frozen=True)
class JudgmentAction:
    """Resolved meaning of a cognitive response, fixed by policy.

    Attributes:
        state: The GossipState the coordinator must transition the gossip to.
        action: Stable label recorded in provenance metadata for the judgment.
        form_rule: Whether the coordinator forms a Rule from this judgment.
    """

    state: GossipState
    action: str
    form_rule: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.state, GossipState):
            object.__setattr__(self, "state", GossipState(self.state))
        if not isinstance(self.action, str) or not self.action.strip():
            raise ValueError("action must be a non-empty string")


class JudgmentStrategy:
    """Keyword ladder mapping a cognitive response to its resolved meaning.

    The response content is uppercased and substring-matched. REJECTED
    discards the thesis and is checked first, so an ambivalent response
    quoting both keywords resolves to DISCARDED; CONCLUDED resolves the
    gossip and authorizes rule formation; anything else maintains GRAY
    observation.
    """

    def judgment_vocabulary(self) -> str:
        """The judgment taxonomy the coordinator presents to the provider.

        Service-contract description of each verdict class; the wording is a
        byte-identical copy of the historical system prompt fragment so the
        rendered cognitive prompt is unchanged.
        """
        return (
            "CONCLUDED (form definitive rule), REJECTED (thesis dismissed), "
            "or GRAY (remain under developmental observation)."
        )

    def judge(self, response: CognitiveResponse) -> JudgmentAction:
        """Map a cognitive response to the action the coordinator must take."""
        if not isinstance(response, CognitiveResponse):
            raise TypeError("response must be a CognitiveResponse")
        raw_output = response.content.strip().upper()

        if "REJECTED" in raw_output:
            return JudgmentAction(
                state=GossipState.DISCARDED,
                action="REJECTED",
                form_rule=False,
            )
        if "CONCLUDED" in raw_output:
            return JudgmentAction(
                state=GossipState.RESOLVED,
                action="CONCLUDED",
                form_rule=True,
            )
        return JudgmentAction(
            state=GossipState.GRAY,
            action="GRAY_MAINTAINED",
            form_rule=False,
        )
