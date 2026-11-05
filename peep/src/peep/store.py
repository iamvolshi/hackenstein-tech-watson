from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from peep.events import PeepEvent, validate_event


class EventStore:
    def __init__(self, database_path: Path | str) -> None:
        self._database_path = Path(database_path)
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self._database_path)
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY,
                sequence INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                source_type TEXT NOT NULL,
                source_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                schema_version INTEGER NOT NULL
            )
            """
        )
        self._connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_events_session_id
            ON events (session_id)
            """
        )
        self._connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_events_source_id
            ON events (source_id)
            """
        )
        self._connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_events_event_type
            ON events (event_type)
            """
        )
        self._connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_events_sequence
            ON events (sequence)
            """
        )
        self._connection.commit()

    def append_event(self, event: PeepEvent) -> None:
        validate_event(event)
        try:
            self._connection.execute(
                """
                INSERT INTO events (
                    event_id,
                    sequence,
                    event_type,
                    occurred_at,
                    source_type,
                    source_id,
                    session_id,
                    payload_json,
                    metadata_json,
                    schema_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.sequence,
                    event.event_type,
                    event.occurred_at.isoformat(),
                    event.source_type,
                    event.source_id,
                    event.session_id,
                    json.dumps(event.payload),
                    json.dumps(event.metadata),
                    event.schema_version,
                ),
            )
            self._connection.commit()
        except sqlite3.Error:
            self._connection.rollback()
            raise

    def get_event(self, event_id: str) -> PeepEvent | None:
        row = self._connection.execute(
            """
            SELECT event_id, sequence, event_type, occurred_at,
                   source_type, source_id, session_id,
                   payload_json, metadata_json, schema_version
            FROM events WHERE event_id = ?
            """,
            (event_id,),
        ).fetchone()
        if row is None:
            return None
        return _row_to_event(row)

    def read_session(self, session_id: str) -> list[PeepEvent]:
        rows = self._connection.execute(
            """
            SELECT event_id, sequence, event_type, occurred_at,
                   source_type, source_id, session_id,
                   payload_json, metadata_json, schema_version
            FROM events WHERE session_id = ?
            ORDER BY sequence ASC
            """,
            (session_id,),
        ).fetchall()
        return [_row_to_event(row) for row in rows]

    def read_since(self, session_id: str, sequence: int) -> list[PeepEvent]:
        rows = self._connection.execute(
            """
            SELECT event_id, sequence, event_type, occurred_at,
                   source_type, source_id, session_id,
                   payload_json, metadata_json, schema_version
            FROM events WHERE session_id = ? AND sequence > ?
            ORDER BY sequence ASC
            """,
            (session_id, sequence),
        ).fetchall()
        return [_row_to_event(row) for row in rows]

    def read_all(self) -> list[PeepEvent]:
        rows = self._connection.execute(
            """
            SELECT event_id, sequence, event_type, occurred_at,
                   source_type, source_id, session_id,
                   payload_json, metadata_json, schema_version
            FROM events
            ORDER BY rowid ASC
            """
        ).fetchall()
        return [_row_to_event(row) for row in rows]

    def event_count(self) -> int:
        row = self._connection.execute(
            "SELECT COUNT(*) FROM events"
        ).fetchone()
        assert row is not None
        return int(row[0])

    def read_from_position(
        self,
        position: int,
    ) -> list[PeepEvent]:
        if position < 0:
            raise ValueError("position must be greater than or equal to 0")
        count = self.event_count()
        if position > count:
            raise ValueError("position exceeds stored event count")
        rows = self._connection.execute(
            """
            SELECT event_id, sequence, event_type, occurred_at,
                   source_type, source_id, session_id,
                   payload_json, metadata_json, schema_version
            FROM events
            WHERE rowid > ?
            ORDER BY rowid ASC
            """,
            (position,),
        ).fetchall()
        return [_row_to_event(row) for row in rows]

    def query_events(
        self,
        *,
        session_id: str | None = None,
        source_id: str | None = None,
        event_type: str | None = None,
        first_sequence: int | None = None,
        last_sequence: int | None = None,
    ) -> list[PeepEvent]:
        conditions: list[str] = []
        params: list[Any] = []
        if session_id is not None:
            conditions.append("session_id = ?")
            params.append(session_id)
        if source_id is not None:
            conditions.append("source_id = ?")
            params.append(source_id)
        if event_type is not None:
            conditions.append("event_type = ?")
            params.append(event_type)
        if first_sequence is not None:
            conditions.append("sequence >= ?")
            params.append(first_sequence)
        if last_sequence is not None:
            conditions.append("sequence <= ?")
            params.append(last_sequence)
        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)
        rows = self._connection.execute(
            f"""
            SELECT event_id, sequence, event_type, occurred_at,
                   source_type, source_id, session_id,
                   payload_json, metadata_json, schema_version
            FROM events
            {where_clause}
            ORDER BY rowid ASC
            """,
            params,
        ).fetchall()
        return [_row_to_event(row) for row in rows]

    def close(self) -> None:
        self._connection.close()


def _row_to_event(row: tuple[Any, ...]) -> PeepEvent:
    (
        event_id,
        sequence,
        event_type,
        occurred_at,
        source_type,
        source_id,
        session_id,
        payload_json,
        metadata_json,
        schema_version,
    ) = row
    payload: dict[str, Any] = json.loads(payload_json)
    metadata: dict[str, Any] = json.loads(metadata_json)
    return PeepEvent(
        event_id=event_id,
        event_type=event_type,
        occurred_at=datetime.fromisoformat(occurred_at),
        source_type=source_type,
        source_id=source_id,
        session_id=session_id,
        sequence=sequence,
        payload=payload,
        metadata=metadata,
        schema_version=schema_version,
    )
