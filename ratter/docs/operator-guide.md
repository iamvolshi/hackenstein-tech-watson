# RATTER Operator & Integration Guide

## Operator Instructions
1. **Live Monitoring**: Use the Live Stream tab to inspect incoming events in real time. Pause stream updating to freeze high-throughput feeds.
2. **Reviewing Session Evidence**: Navigate to Sessions to inspect event timelines, turn markers, public state changes, and chain verification badges.
3. **Submitting Commands**:
   - Go to Commands -> New Command.
   - Select target runtime and command type.
   - Provide explicit justification.
   - If approval is required, track status in the Approvals Center.
4. **Exporting Evidence**: Go to Exports, choose session or time range, select redaction rules, and download the signed `.zip` package.

## Integration Guide for External Runtimes
An external runtime connects to RATTER by streaming standard JSON payloads to `POST /api/v1/ingest/events` with an Authorization header (`Bearer <RUNTIME_KEY>`).

No internal code, private weights, proprietary prompts, or memory algorithms are ever submitted to RATTER.
