# Event Model

## Event Envelope

```python
@dataclass(frozen=True)
class PeepEvent:
    event_id: str
    event_type: str
    occurred_at: str
    source_type: str
    source_id: str
    session_id: str
    sequence: int
    payload: dict
    metadata: dict
    schema_version: int = 1
```

## Initial Events

- session.started
- session.ended
- process.started
- process.exited
- command.observed
- command.completed
- output.stdout
- output.stderr
- execution.warning
- execution.error
- execution.interrupted
- peep.output_truncated
- peep.event_dropped
- peep.adapter_failed
