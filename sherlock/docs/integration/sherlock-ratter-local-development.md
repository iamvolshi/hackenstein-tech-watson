# SHERLOCK → RATTER Integration - Local Development Guide

## Overview

This document provides comprehensive instructions for running the telemetry integration between SHERLOCK and RATTER in a local development environment.

## Prerequisites

### Required Software
- Node.js 18+
- Firebase CLI (latest version)
- MongoDB/Emulators (for local testing)
- Ensure both repositories are cloned locally

### Environment Setup

#### 1. Start RATTER Backend
```bash
# Navigate to RATTER directory
cd D:\RATTER

# Install dependencies
npm install

# Start development server
npm run dev

# Expected URL: http://localhost:3001
```

#### 2. Start SHERLOCK Functions Emulator
```bash
# Navigate to SHERLOCK functions directory
cd D:\Sherlock\functions

# Install dependencies
npm install

# Start Firebase emulators (functions only)
npm run serve

# Expected to expose telemetry adapter at:
# localhost:5001/<projectId>/telemetry-adapter
```

#### 3. Local Configuration

Create `.env` file in SHERLOCK functions directory:
```env
# Core Configuration
RATTER_TELEMETRY_ENABLED=true
RATTER_BASE_URL=http://localhost:3001
RATTER_RUNTIME_ID=sherlock-local
RATTER_TELEMETRY_AUTH_TOKEN=local-dev-token

# Signing Configuration (Development)
RATTER_TELEMETRY_SIGNING_KEY_ID=sherlock-local-2026-01

# Publisher Configuration
RATTER_TELEMETRY_REQUEST_TIMEOUT_MS=3000
RATTER_TELEMETRY_MAX_ATTEMPTS=8
RATTER_TELEMETRY_BATCH_SIZE=50
RATTER_TELEMETRY_LEASE_MS=30000

# Runtime Registration
# Note: First start RATTER to register runtime and get auth token
```

## Development Workflow

### 1. Initial Setup
```bash
# Create local development key pairs (executed automatically on startup)
# Generates signing key and registers public key in RATTER
```

### 2. Testing Event Flow
```bash
# 1. Start both applications
# - RATTER backend on localhost:3001
# - SHERLOCK functions on localhost:5001

# 2. Generate sample events using curl or Postman

# 3. Verify integration
# - SHERLOCK telemetry events appear in RATTER
# - Events passed validation and persistence
# - Live stream updates received
# - Causal graph updates visible
```

### 3. Event Testing Examples

#### Case Creation Event
```bash
curl -X POST http://localhost:3001/api/v1/telemetry/events \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer local-dev-token" \
  -d '{"event": {
    "eventId": "evt_01jabc123",
    "eventType": "case.created",
    "eventVersion": 1,
    "schemaVersion": 1,
    "runtimeId": "sherlock-local",
    "service": "sherlock",
    "environment": "development",
    "occurredAt": "2026-07-22T12:00:00.000Z",
    "publishedAt": "2026-07-22T12:00:00.250Z",
    "correlationId": "case_test_001",
    "causationId": null,
    "orderingScope": "case",
    "orderingKey": "case_test_001",
    "sequence": 1,
    "producer": {
      "application": "SHERLOCK",
      "version": "1.0.0",
      "gitCommit": "abc1234"
    },
    "subject": {
      "caseId": "case_test_001",
      "investigationId": null,
      "jobId": null,
      "exportId": null
    },
    "payload": {
      "caseVersion": 2,
      "source": "user"
    },
    "payloadHash": "sha256:...",
    "signatureAlgorithm": "Ed25519",
    "signatureKeyId": "sherlock-local-2026-01",
    "signature": "base64..."
  }}'
```

#### Ingestion Started Event
```bash
curl -X POST http://localhost:3001/api/v1/telemetry/events \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer local-dev-token" \
  -H "X-Ratter-Runtime-Id: sherlock-local" \
  -d '{"event": {
    "eventId": "evt_01jdef456",
    "eventType": "ingestion.started",
    "eventVersion": 1,
    "schemaVersion": 1,
    "runtimeId": "sherlock-local",
    "service": "sherlock",
    "environment": "development",
    "occurredAt": "2026-07-22T12:01:00.000Z",
    "publishedAt": "2026-07-22T12:01:00.250Z",
    "correlationId": "case_test_001",
    "causationId": "evt_01jabc123",
    "orderingScope": "case",
    "orderingKey": "case_test_001",
    "sequence": 2,
    "producer": {
      "application": "SHERLOCK",
      "version": "1.0.0",
      "gitCommit": "abc1234"
    },
    "subject": {
      "caseId": "case_test_001",
      "investigationId": null,
      "jobId": "job_ingestion_001",
      "exportId": null
    },
    "payload": {
      "jobId": "job_ingestion_001",
      "attempt": 1,
      "status": "building",
      "inputItemCount": 4,
      "inputByteCount": 204800
    },
    "payloadHash": "sha256:...",
    "signatureAlgorithm": "Ed25519",
    "signatureKeyId": "sherlock-local-2026-01",
    "signature": "base64..."
  }}'
```

## Testing Procedures

### 1. Basic Integration Test
```bash
# 1. Start both applications
# 2. Send case.created event to RATTER
# 3. Verify:
# - Event accepted (HTTP 202)
# - Event appears in RATTER events list
# - Event appears in live stream
# - Event appears in audit log
# - Event appears in causal graph
```

### 2. Sequence Testing
```bash
# Send events in sequence
# Verify sequence numbers match:
# - case.created -> sequence 1
# - ingestion.started -> sequence 2
# - ingestion.completed -> sequence 3
```

### 3. Duplicate Delivery Test
```bash
# Send same event twice
# Expected:
# - First: HTTP 202 Accepted
# - Second: HTTP 200 Duplicate
# - Only one event stored in RATTER
```

### 4. Failure Isolation Test
```bash
# Stop RATTER backend
# Trigger SHERLOCK telemetry event emission
# Verify:
# - Event stored in SHERLOCK outbox
# - Event marked for retry
# - SHERLOCK operation succeeds
# - Event delivered when RATTER restored
```

### 5. Security Test
```bash
# Send event with prohibited field
# Expected:
# - Event rejected (HTTP 400)
# - Prohibited field stripped/removed
# - Sanitized event persisted
```

## Monitoring Tools

### 1. Outbox Monitoring
```bash
# Monitor SHERLOCK outbox status
# View pending, leased, delivered, retry_scheduled, dead_lettered counts
# Check oldest pending event age
# Check delivery success rates
```

### 2. RATTER Monitoring
```bash
# View all accepted events
# Filter by runtime, event type, correlation ID
# View live stream events
# View audit log entries
# View causal graph relationships
```

## Troubleshooting

### Common Issues

#### 1. Event Not Delivered
```bash
# Check SHERLOCK logs:
# - Outbox creation failures
# - Publisher errors
# - Network connectivity

# Check RATTER logs:
# - Validation failures
# - Signature verification failures
# - Authentication failures
```

#### 2. Authentication Failures
```bash
# Verify runtime registration:
# 1. Event registration in RATTER (POST /api/v1/telemetry/runtimes/:runtimeId/keys)
# 2. Auth token in SHERLOCK configuration
# 3. Token consistency between SHERLOCK and RATTER
```

#### 3. Signature Verification Failures
```bash
# Verify key consistency:
# 1. Same key ID between SHERLOCK signing and RATTER verification
# 2. Valid Ed25519 key pair
# 3. Key active status in RATTER
```

## Production Deployment Notes

### Environment Variables (Production)
```env
# Core Configuration
RATTER_TELEMETRY_ENABLED=true
RATTER_BASE_URL=https://ratter.mycompany.com
RATTER_RUNTIME_ID=sherlock-prod

# Secrets (Use secure vault/secret manager)
RATTER_TELEMETRY_AUTH_TOKEN=<prod-auth-token>
RATTER_TELEMETRY_SIGNING_KEY=<prod-private-key>
RATTER_TELEMETRY_SIGNING_KEY_ID=sherlock-prod-2026-01
```

### Security Considerations
1. **HTTPS Only**: Use HTTPS in production
2. **Token Rotation**: Implement regular token rotation
3. **Key Rotation**: Support overlapping key rotation periods
4. **Audit Logging**: Comprehensive audit trail for security events
5. **Monitoring**: Active monitoring of delivery success/failure

## Cleanup

```bash
# Stop all processes
pkill -f "firebase emulators"
pkill -f "npm run dev"
pkill -f "npm run serve"

# Clear outbox (for testing)
# Note: Only clear delivered/dead-lettered events
```

## References

1. [SHERLOCK Telemetry Adapter](D:\Sherlock\functions\telemetry\adapter.js)
2. [RATTER Telemetry Ingestion](D:\RATTER\src\server\telemetry\routes.ts)
3. [SHERLOCK Event Schemas](D:\Sherlock\functions\telemetry\schemas.js)
4. [RATTER Validation](D:\RATTER\src\server\telemetry\validate.ts)

---

**Version**: 1.0.0
**Created**: 2026-07-22
**Last Updated**: 2026-07-22
**Author**: Integration Team
**Status**: Under Development