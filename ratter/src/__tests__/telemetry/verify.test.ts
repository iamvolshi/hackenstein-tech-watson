import { describe, test, expect } from 'vitest';
import {
  canonicalize,
  computePayloadHash,
  classifySequence,
} from '../../server/telemetry/verify.js';
import type { StoredEvent } from '../../types.js';

describe('RATTER Telemetry Verification', () => {
  test('canonicalize produces deterministic output', () => {
    const obj1 = { b: 1, a: 2 };
    const obj2 = { a: 2, b: 1 };
    expect(canonicalize(obj1)).toBe(canonicalize(obj2));
  });

  test('canonicalize excludes signature and payloadHash', () => {
    const obj = { eventId: 'e1', signature: 'sig', payloadHash: 'hash' };
    const result = canonicalize(obj);
    expect(result).not.toContain('signature');
    expect(result).not.toContain('payloadHash');
  });

  test('computePayloadHash produces sha256: prefixed hex', () => {
    const hash = computePayloadHash({ jobId: 'j1' });
    expect(hash).toMatch(/^sha256:[a-f0-9]{64}$/);
  });

  test('classifySequence returns first for empty store', () => {
    const result = classifySequence([], 'case', 'case_001', 1, 'evt_1');
    expect(result).toBe('first');
  });

  test('classifySequence returns in_order for sequential events', () => {
    const existing: StoredEvent[] = [
      {
        eventId: 'evt_1',
        runtimeId: 'test',
        eventType: 'test',
        eventVersion: 1,
        schemaVersion: 1,
        occurredAt: '',
        publishedAt: '',
        receivedAt: '',
        persistedAt: '',
        correlationId: '',
        causationId: null,
        orderingScope: 'case',
        orderingKey: 'case_001',
        sequence: 1,
        payloadHash: '',
        signatureKeyId: '',
        verification: { authenticated: true, hashValid: true, signatureValid: true, schemaValid: true, sequenceStatus: 'in_order' },
        event: {} as any,
      },
    ];
    const result = classifySequence(existing, 'case', 'case_001', 2, 'evt_2');
    expect(result).toBe('in_order');
  });

  test('classifySequence returns gap for missing intermediate', () => {
    const existing: StoredEvent[] = [
      {
        eventId: 'evt_1',
        runtimeId: 'test',
        eventType: 'test',
        eventVersion: 1,
        schemaVersion: 1,
        occurredAt: '',
        publishedAt: '',
        receivedAt: '',
        persistedAt: '',
        correlationId: '',
        causationId: null,
        orderingScope: 'case',
        orderingKey: 'case_001',
        sequence: 1,
        payloadHash: '',
        signatureKeyId: '',
        verification: { authenticated: true, hashValid: true, signatureValid: true, schemaValid: true, sequenceStatus: 'in_order' },
        event: {} as any,
      },
    ];
    const result = classifySequence(existing, 'case', 'case_001', 5, 'evt_5');
    expect(result).toBe('gap');
  });

  test('classifySequence returns duplicate for same eventId and sequence', () => {
    const existing: StoredEvent[] = [
      {
        eventId: 'evt_1',
        runtimeId: 'test',
        eventType: 'test',
        eventVersion: 1,
        schemaVersion: 1,
        occurredAt: '',
        publishedAt: '',
        receivedAt: '',
        persistedAt: '',
        correlationId: '',
        causationId: null,
        orderingScope: 'case',
        orderingKey: 'case_001',
        sequence: 1,
        payloadHash: '',
        signatureKeyId: '',
        verification: { authenticated: true, hashValid: true, signatureValid: true, schemaValid: true, sequenceStatus: 'first' },
        event: {} as any,
      },
    ];
    const result = classifySequence(existing, 'case', 'case_001', 1, 'evt_1');
    expect(result).toBe('duplicate');
  });
});
