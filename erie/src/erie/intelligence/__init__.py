"""Intelligence subsystem boundary.

Reasoning over evidence will live here, behind the contracts in
``erie.api.intelligence``. Reasoning operates strictly on evidence sets and
never invents evidence; generation, where it exists, is grounded and cited.
"""

from erie.api.intelligence import (
    InferenceRequest,
    InferenceResult,
    ReasoningEngine,
)

__all__ = ["InferenceRequest", "InferenceResult", "ReasoningEngine"]
