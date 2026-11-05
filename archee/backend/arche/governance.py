"""
Compatibility facade for governance primitives.

The governance primitives live in backend.arche.governance_primitives.
This module preserves the original public import surface.
Do not add new governance domain logic here.
"""

from __future__ import annotations

from .governance_primitives import (
    MUNICIPAL_CODE_VERSION,
    TRIBUNAL_AUTHORITY_VERSION,
    BaseMunicipalCode,
    MunicipalCode,
    MunicipalCodeChapter,
    MunicipalCodeRule,
    MunicipalCodeStack,
    TribunalAuthority,
    TribunalMemberAuthority,
    TribunalVerdict,
    default_base_municipal_code,
    default_municipal_code,
)

__all__ = [
    "MUNICIPAL_CODE_VERSION",
    "TRIBUNAL_AUTHORITY_VERSION",
    "MunicipalCodeRule",
    "BaseMunicipalCode",
    "MunicipalCodeChapter",
    "MunicipalCodeStack",
    "MunicipalCode",
    "TribunalMemberAuthority",
    "TribunalAuthority",
    "TribunalVerdict",
    "default_base_municipal_code",
    "default_municipal_code",
]
