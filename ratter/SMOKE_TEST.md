# RATTER Smoke Test

Verifies the combined Runtime Registry + SHERLOCK telemetry system end-to-end.

## Prerequisites

- Server is running on http://localhost:3000

```bash
npm run dev
# or
node dist/server.cjs   # if build already ran
```

## Run

```bash
node scripts/smoke-ratter.mjs
```

Or via npm:

```bash
npm run smoke
```

## What it checks

| # | Check | Endpoint | Expected |
|---|-------|----------|----------|
| 1 | Runtimes endpoint | `GET /api/v1/runtimes` | 200, array, no secrets |
| 2 | Telemetry overview | `GET /api/v1/telemetry/overview` | 200, has metrics |
| 3 | Valid telemetry envelope | `POST /api/v1/telemetry/events` | 202 |
| 4 | Idempotent repost | `POST /api/v1/telemetry/events` | 200 `duplicate` |
| 5 | Conflicting duplicate | `POST /api/v1/telemetry/events` | 409 `conflict` |
| 6 | Invalid signature | `POST /api/v1/telemetry/events` | 400 `SIGNATURE_INVALID` |
| 7 | Runtime Registry UI | `GET /runtimes` | 200 |
| 8 | Telemetry UI | `GET /telemetry` | 200 |
| 9 | Live Stream UI | `GET /live` | 200 |
| 10 | Sessions UI | `GET /sessions` | 200 |

## Manual curl equivalents

```bash
# 1. Runtimes (no secrets)
curl -s http://localhost:3000/api/v1/runtimes | jq '.[0] | del(.secret_key)'

# 2. Telemetry overview
curl -s http://localhost:3000/api/v1/telemetry/overview | jq

# 3. Register a key (for signature testing)
curl -s -X POST http://localhost:3000/api/v1/telemetry/runtimes/rt_sherlock_prod/keys \
  -H 'Content-Type: application/json' \
  -d '{"keyId":"key-smoke-01","publicKeyPem":"-----BEGIN PUBLIC KEY-----\n..."}'

# 4. Post a valid event envelope
curl -s -X POST http://localhost:3000/api/v1/telemetry/events \
  -H 'Content-Type: application/json' \
  -H 'x-ratter-runtime-id: rt_sherlock_prod' \
  -d '{"eventId":"evt-manual-01","eventType":"ingestion.started", ...}'
```
