"""Compatibility facade for ARCHE meaning primitives.

Meaning primitives now live in ``backend.arche.meaning_primitives``.
This module preserves the historical public import path:

    from backend.arche.meaning import MeaningRecord

Do not add new meaning logic here. Add it to the appropriate module in
``backend/arche/meaning_primitives/`` and re-export it here if needed.
"""

from __future__ import annotations

from .meaning_primitives import (
    MEANING_VERSION,
    ImpressionRecord,
    MeaningPressure,
    MeaningPressureField,
    MeaningPressureKind,
    MeaningRecord,
    MeaningSource,
    MythRecord,
    create_impression_record,
    create_meaning_pressure,
    create_meaning_pressure_field,
    create_meaning_record,
    create_myth_record,
    now_utc_iso,
)

__all__ = [
    "MEANING_VERSION",
    "now_utc_iso",
    "MeaningSource",
    "MeaningPressureKind",
    "ImpressionRecord",
    "MythRecord",
    "MeaningRecord",
    "MeaningPressure",
    "MeaningPressureField",
    "create_impression_record",
    "create_myth_record",
    "create_meaning_record",
    "create_meaning_pressure",
    "create_meaning_pressure_field",
]
