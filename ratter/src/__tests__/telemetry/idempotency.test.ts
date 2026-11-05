import { describe, test, expect } from 'vitest';
import { checkIdempotency } from '../../server/telemetry/idempotency.js';
import { computeEventHash } from '../../server/telemetry/verify.js';
import type { StoredEvent } from '../../types.js';

describe('RATTER Idempotency', () => {
  const baseEvent: StoredEvent = {
    eventId: 'evt_001',
    runtimeId: 'sherlock-local',
    eventType: 'test.event',
    eventVersion: 1,
    schemaVersion: 1,
    occurredAt: '',
    publishedAt: '',
    receivedAt: '',
    persistedAt: '',
    correlationId: 'case_001',
    causationId: null,
    orderingScope: 'case',
    orderingKey: 'case_001',
    sequence: 1,
    payloadHash: computeEventHash({ eventId: 'evt_001', payload: { status: 'ok' } }),
    signatureKeyId: 'key-1',
    verification: { authenticated: true, hashValid: true, signatureValid: true, schemaValid: true, sequenceStatus: 'first' },
    event: {} as any,
  };

  test('returns new for unknown event', () => {
    const result = checkIdempotency([], 'sherlock-local', 'evt_001', 'hash1');
    expect(result.status).toBe('new');
  });

  test('returns duplicate for same event ID and hash', () => {
    const result = checkIdempotency(
      [baseEvent],
      'sherlock-local',
      'evt_001',
      baseEvent.payloadHash
    );
    expect(result.status).toBe('duplicate');
  });

  test('returns conflict for same event ID and different hash', () => {
    const result = checkIdempotency(
      [baseEvent],
      'sherlock-local',
      'evt_001',
      'sha256:different_hash_value'
    );
    expect(result.status).toBe('conflict');
  });
});
