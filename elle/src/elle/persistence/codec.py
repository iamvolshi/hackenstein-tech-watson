"""Explicit mapper layer between domain objects and durable storage (OCME-006).

The mappers ARE the "domain serialization technology" GRAY boundary: the
core never sees a storage format. Every record is a versioned envelope::

    {"v": 1, "type": <entity kind>, "data": <encoded>, "note": <str>}

Decoding is tolerant: unknown fields are ignored and envelope versions
``<= CURRENT`` load, so later schema decisions do not invalidate stored
history. Only the technology-specific store modules may import this codec.
"""

from __future__ import annotations

import dataclasses
import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from typing import Any, Mapping

from elle.domain.ancestry import AncestryNode, ProvenanceTrace
from elle.domain.assessment import Assessment, AssessmentVerdict
from elle.domain.bill import Bill
from elle.domain.concern import Concern
from elle.domain.event import Event
from elle.domain.gossip import Gossip, GossipState
from elle.domain.observation import DevelopmentalObservation
from elle.domain.parcel import Parcel
from elle.domain.procedure import ProcedureDescriptor
from elle.domain.rule import Rule
from elle.domain.scope import RuleScope, ScopeLevel
from elle.interfaces.cognitive import (
    CognitiveMessage,
    CognitiveRequest,
    CognitiveResponse,
    CognitiveRole,
    CognitiveUsage,
)
from elle.interfaces.epistemic import (
    EpistemicEvidence,
    EpistemicGroundingStatus,
    EpistemicInquiry,
)
from elle.interfaces.sharon import SharonHoldItem
from elle.legislative.bill_outcome import BillOutcome, BillOutcomeStatus
from elle.maturity.signals import ContradictionHistory, DevelopmentalSignalProfile

CURRENT_VERSION = 1

_DATACLASS_REGISTRY: dict[str, Any] = {}
for _cls in (
    AncestryNode,
    ProvenanceTrace,
    Assessment,
    Bill,
    BillOutcome,
    Concern,
    CognitiveMessage,
    CognitiveRequest,
    CognitiveResponse,
    CognitiveUsage,
    ContradictionHistory,
    DevelopmentalObservation,
    DevelopmentalSignalProfile,
    EpistemicEvidence,
    EpistemicInquiry,
    Event,
    Gossip,
    Parcel,
    ProcedureDescriptor,
    Rule,
    RuleScope,
    SharonHoldItem,
):
    _DATACLASS_REGISTRY[f"{_cls.__module__}.{_cls.__qualname__}"] = _cls

_ENUM_REGISTRY: dict[str, Any] = {}
for _enum in (
    AssessmentVerdict,
    BillOutcomeStatus,
    CognitiveRole,
    EpistemicGroundingStatus,
    GossipState,
    ScopeLevel,
):
    _ENUM_REGISTRY[f"{_enum.__module__}.{_enum.__qualname__}"] = _enum


def encode(value: Any) -> Any:
    """Encode a domain object graph into JSON-compatible primitives."""
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("non-finite floats cannot be persisted")
        return value
    if isinstance(value, datetime):
        return {"$datetime": value.isoformat()}
    if isinstance(value, date):
        return {"$date": value.isoformat()}
    if isinstance(value, time):
        return {"$time": value.isoformat()}
    if isinstance(value, timedelta):
        return {"$timedelta": value.total_seconds()}
    if isinstance(value, uuid.UUID):
        return {"$uuid": str(value)}
    if isinstance(value, Decimal):
        return {"$decimal": str(value)}
    if isinstance(value, Enum):
        return {
            "$enum": f"{type(value).__module__}.{type(value).__qualname__}",
            "value": value.value,
        }
    if isinstance(value, Mapping):
        items = {str(k): encode(v) for k, v in value.items()}
        if len(items) == 1:
            sole = next(iter(items))
            if sole.startswith("$"):
                return {"$mapping": items}
        return items
    if isinstance(value, tuple):
        return {"$tuple": [encode(v) for v in value]}
    if isinstance(value, list):
        return [encode(v) for v in value]
    if isinstance(value, set):
        return {"$set": [encode(v) for v in value]}
    if isinstance(value, frozenset):
        return {"$frozenset": [encode(v) for v in value]}
    if isinstance(value, (bytes, bytearray)):
        return {"$bytes": bytes(value).hex()}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        key = f"{type(value).__module__}.{type(value).__qualname__}"
        if key not in _DATACLASS_REGISTRY:
            raise TypeError(f"unregistered dataclass for persistence: {key}")
        return {
            "$dataclass": key,
            "fields": {
                f.name: encode(getattr(value, f.name))
                for f in dataclasses.fields(value)
            },
        }
    raise TypeError(f"unsupported value for persistence: {type(value).__name__}")


def _decode_wrapped_mapping(value: dict[str, Any]) -> Any:
    inner = value["$mapping"]
    if not isinstance(inner, dict):
        raise ValueError("malformed $mapping record")
    return {k: decode(v) for k, v in inner.items()}


def _decode_dataclass(value: dict[str, Any]) -> Any:
    cls = _DATACLASS_REGISTRY.get(value["$dataclass"])
    if cls is None:
        raise TypeError(f"unregistered dataclass for persistence: {value['$dataclass']}")
    known = {f.name for f in dataclasses.fields(cls)}
    raw = value["fields"]
    if not isinstance(raw, dict):
        raise ValueError("malformed $dataclass record")
    return cls(**{k: decode(v) for k, v in raw.items() if k in known})


def _decode_enum(value: dict[str, Any]) -> Any:
    cls = _ENUM_REGISTRY.get(value["$enum"])
    if cls is None:
        raise TypeError(f"unregistered enum for persistence: {value['$enum']}")
    return cls(value["value"])


# One mechanism for every tagged record: each entry maps the exact key set
# to (tag-key, value-decoder). A single-key entry decodes its payload;
# multi-key entries dispatch on the whole mapping. Adding a persisted type
# is one entry here.
_TAGGED_DECODERS: tuple[tuple[frozenset[str], str | None, Any], ...] = (
    (frozenset({"$mapping"}), None, _decode_wrapped_mapping),
    (frozenset({"$dataclass", "fields"}), None, _decode_dataclass),
    (frozenset({"$enum", "value"}), None, _decode_enum),
    (frozenset({"$tuple"}), "$tuple", lambda v: tuple(decode(x) for x in v)),
    (frozenset({"$set"}), "$set", lambda v: {decode(x) for x in v}),
    (frozenset({"$frozenset"}), "$frozenset", lambda v: frozenset(decode(x) for x in v)),
    (frozenset({"$datetime"}), "$datetime", datetime.fromisoformat),
    (frozenset({"$date"}), "$date", date.fromisoformat),
    (frozenset({"$time"}), "$time", time.fromisoformat),
    (frozenset({"$timedelta"}), "$timedelta", lambda v: timedelta(seconds=v)),
    (frozenset({"$uuid"}), "$uuid", uuid.UUID),
    (frozenset({"$decimal"}), "$decimal", Decimal),
    (frozenset({"$bytes"}), "$bytes", bytes.fromhex),
)


def decode(value: Any) -> Any:
    """Decode primitives back into domain objects. Unknown fields ignored."""
    if value is None or isinstance(value, (str, int, bool, float)):
        return value
    if isinstance(value, list):
        return [decode(v) for v in value]
    if not isinstance(value, dict):
        raise TypeError(f"unsupported persisted value: {type(value).__name__}")
    keys = frozenset(value)
    for key_set, tag, handler in _TAGGED_DECODERS:
        if keys == key_set:
            return handler(value) if tag is None else handler(value[tag])
    return {k: decode(v) for k, v in value.items()}


def encode_envelope(kind: str, item: Any, note: str = "") -> dict[str, Any]:
    """Wrap an entity in its versioned storage envelope."""
    return {"v": CURRENT_VERSION, "type": kind, "data": encode(item), "note": note}


def decode_envelope(envelope: Mapping[str, Any]) -> tuple[str, Any, str]:
    """Unwrap an envelope into (kind, entity, note). Rejects future versions."""
    try:
        version = envelope["v"]
        kind = envelope["type"]
        data = envelope["data"]
    except KeyError as exc:
        raise ValueError(f"malformed storage envelope: missing {exc}") from exc
    if not isinstance(version, int) or version > CURRENT_VERSION or version < 1:
        raise ValueError(f"unsupported storage envelope version: {version!r}")
    if not isinstance(kind, str):
        raise ValueError("malformed storage envelope: type must be a string")
    return kind, decode(data), str(envelope.get("note", ""))
