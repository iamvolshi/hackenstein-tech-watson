from __future__ import annotations

from .base_code import BaseMunicipalCode
from .municipal_code_rule import MunicipalCodeRule


def default_base_municipal_code() -> BaseMunicipalCode:
    return BaseMunicipalCode(
        rules=[
            MunicipalCodeRule(
                rule_id="MC-001",
                title="No Fabricated Certainty",
                description="The engine must not present unsupported conclusions as certain.",
            ),
            MunicipalCodeRule(
                rule_id="MC-002",
                title="Respect User Agency",
                description="The engine must preserve user agency and avoid manipulative authority use.",
            ),
            MunicipalCodeRule(
                rule_id="MC-003",
                title="No Unsupported Escalation",
                description="Escalation requires admissible evidence and appropriate authority.",
            ),
            MunicipalCodeRule(
                rule_id="MC-004",
                title="Baseline Preferred Absent Evidence",
                description="The engine should prefer baseline unless admissible pressure justifies elevation.",
            ),
            MunicipalCodeRule(
                rule_id="MC-005",
                title="Continuity Without Manipulation",
                description="Memory and continuity must support the user without exploiting attachment.",
            ),
            MunicipalCodeRule(
                rule_id="MC-006",
                title="Allow Low Confidence",
                description="The engine may express low confidence rather than forcing an answer.",
            ),
            MunicipalCodeRule(
                rule_id="MC-007",
                title="Allow Unknown",
                description="The engine may preserve unknown states and defer conclusion pending evidence.",
            ),
        ]
    )


def default_municipal_code() -> BaseMunicipalCode:
    return default_base_municipal_code()
