from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from uuid import uuid4

from peep.adapter import ExecutionAdapter
from peep.builder import BuilderSession
from peep.builders import get_builder, is_builder_installed
from peep.factory import EventFactory
from peep.result import BuilderResult
from peep.session import SESSION_STATE_CREATED, PeepSession

__all__ = ["run_builder_contract", "run_builder_file"]

AdapterConstructor = Callable[[PeepSession, EventFactory], ExecutionAdapter]


def _create_session() -> PeepSession:
    created_at = datetime.now(UTC)
    return PeepSession(
        session_id=str(uuid4()),
        created_at=created_at,
        last_activity_at=created_at,
        state=SESSION_STATE_CREATED,
        metadata={},
    )


def run_builder_contract(
    builder_name: str,
    contract: str,
) -> BuilderResult:
    builder = get_builder(builder_name)
    if not is_builder_installed(builder):
        raise RuntimeError(f"builder not installed: {builder.name}")
    session = _create_session()
    event_factory = EventFactory(
        session_id=session.session_id,
        source_type="builder",
        source_id=builder.name,
    )
    adapter = cast(AdapterConstructor, builder.adapter_type)(session, event_factory)
    builder_session = BuilderSession(adapter)
    return builder_session.run_text(contract)


def run_builder_file(
    builder_name: str,
    path: Path,
) -> BuilderResult:
    builder = get_builder(builder_name)
    if not is_builder_installed(builder):
        raise RuntimeError(f"builder not installed: {builder.name}")
    session = _create_session()
    event_factory = EventFactory(
        session_id=session.session_id,
        source_type="builder",
        source_id=builder.name,
    )
    adapter = cast(AdapterConstructor, builder.adapter_type)(session, event_factory)
    builder_session = BuilderSession(adapter)
    return builder_session.run_file(path)

