# RATTER Administrative Command Contract

## Command Request Schema (v1.0.0)

```json
{
  "schema_version": "1.0.0",
  "command_id": "cmd_01JXYZ456",
  "command_type": "session.pause.requested",
  "requested_at": "2026-07-21T19:35:00Z",
  "expires_at": "2026-07-21T19:40:00Z",
  "runtime": {
    "runtime_id": "runtime_demo",
    "instance_id": "instance_demo_01"
  },
  "target": {
    "type": "session",
    "reference": "session_123"
  },
  "requester": {
    "user_id": "user_456",
    "tenant_id": "tenant_123"
  },
  "authorization": {
    "ratter_role": "operator",
    "approval_ids": ["approval_123"]
  },
  "request": {
    "parameters": {},
    "justification": "Operator observed an unresolved critical alert.",
    "idempotency_key": "pause-session-123-20260721"
  },
  "correlation": {
    "correlation_id": "corr_command_123"
  }
}
```

## Command Risk Levels
- **Low**: Status refresh, diagnostic bundles, snapshots.
- **Moderate**: Session pause, session resume, configuration refresh.
- **High**: Session terminate, safe mode, access revoke.
- **Critical**: Full runtime shutdown.
