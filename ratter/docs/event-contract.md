# RATTER Versioned Telemetry Event Contract

## Event Schema (v1.0.0)

```json
{
  "schema_version": "1.0.0",
  "event_id": "evt_01JXYZ123",
  "event_type": "runtime.public_state.changed",
  "event_category": "state",
  "severity": "info",
  "occurred_at": "2026-07-21T19:30:00.000Z",
  "runtime": {
    "runtime_id": "runtime_demo",
    "instance_id": "instance_demo_01",
    "environment": "development",
    "public_version": "0.1.0"
  },
  "context": {
    "session_id": "session_123",
    "turn_id": "turn_047",
    "sequence_number": 288,
    "correlation_id": "corr_123",
    "causation_id": "evt_01JXYZ100",
    "trace_id": "trace_789"
  },
  "source": {
    "component_category": "state",
    "component_reference": "public-state-controller"
  },
  "subject": {
    "type": "runtime_session",
    "reference": "session_123"
  },
  "change": {
    "previous_public_value": "focused",
    "new_public_value": "guarded"
  },
  "explanation": {
    "reason_code": "PUBLIC_PRESSURE_CONDITION",
    "summary": "The runtime reported a public state transition.",
    "public_explanation": "A configured public condition was met.",
    "evidence_references": [
      "evt_01JXYZ090",
      "evt_01JXYZ095"
    ]
  },
  "payload": {},
  "integrity": {
    "payload_hash": "sha256:...",
    "previous_chain_hash": "sha256:...",
    "chain_hash": "sha256:...",
    "signature": "base64...",
    "signature_key_id": "runtime-demo-key-01"
  },
  "classification": {
    "sensitivity": "internal",
    "retention_class": "standard",
    "tags": ["evaluation", "demo"]
  }
}
```

## Mandatory Fields
- `schema_version`
- `event_id`
- `event_type`
- `occurred_at`
- `runtime.runtime_id`
- `runtime.instance_id`
- `context.sequence_number`
- `source.component_category`
- `integrity.payload_hash`
