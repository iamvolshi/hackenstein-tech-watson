"""Canonical cartridge teaching version identifiers.

Workers remember exact versions, not vague ideas.
When a version changes, the worker must be refreshed.
"""

BRUNEL_ENDURANCE_V1 = "brunel.endurance.v1"
BRUNEL_PERSONA_V1 = "brunel.persona.v1"
BRUNEL_VOCABULARY_V1 = "brunel.vocabulary.v1"
BRUNEL_DEFINITIONS_V1 = "brunel.definitions.v1"

BRUNEL_BOOTSTRAP_V1 = "brunel.bootstrap.v1"

BRUNEL_REQUIRED_TEACHING_V1: tuple[str, ...] = (
    BRUNEL_ENDURANCE_V1,
    BRUNEL_PERSONA_V1,
    BRUNEL_VOCABULARY_V1,
    BRUNEL_DEFINITIONS_V1,
)
