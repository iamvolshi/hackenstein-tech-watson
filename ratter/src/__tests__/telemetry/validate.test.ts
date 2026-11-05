import { describe, test, expect } from 'vitest';
import {
  validateEnvelopeShape,
  validatePayloadSize,
  checkProhibitedFields,
  validatePayloadSchema,
} from '../../server/telemetry/validate.js';

describe('RATTER Telemetry Validation', () => {
  const validEvent = {
    eventId: 'evt_001',
    eventType: 'case.created',
    eventVersion: 1,
    schemaVersion: 1,
    runtimeId: 'sherlock-local',
    service: 'sherlock',
    environment: 'development',
    occurredAt: '2026-07-22T12:00:00.000Z',
    publishedAt: '2026-07-22T12:00:00.250Z',
    correlationId: 'case_001',
    causationId: null,
    orderingScope: 'case',
    orderingKey: 'case_001',
    sequence: 1,
    producer: { application: 'SHERLOCK', version: '1.0.0' },
    subject: { caseId: 'case_001', investigationId: null, jobId: null, exportId: null },
    payload: { caseVersion: 2, source: 'user' },
    payloadHash: 'sha256:abc',
    signatureAlgorithm: 'Ed25519',
    signatureKeyId: 'sherlock-local-2026-01',
    signature: 'base64sig',
  };

  test('validates correct envelope shape', () => {
    const result = validateEnvelopeShape({ event: validEvent });
    expect(result.valid).toBe(true);
  });

  test('rejects missing required fields', () => {
    const result = validateEnvelopeShape({ event: { ...validEvent, eventId: undefined } });
    expect(result.valid).toBe(false);
    expect(result.code).toBe('MISSING_FIELD');
  });

  test('rejects unknown event types', () => {
    const result = validateEnvelopeShape({ event: { ...validEvent, eventType: 'unknown.event' } });
    expect(result.valid).toBe(false);
    expect(result.code).toBe('UNKNOWN_EVENT_TYPE');
  });

  test('rejects invalid eventVersion', () => {
    const result = validateEnvelopeShape({ event: { ...validEvent, eventVersion: 0 } });
    expect(result.valid).toBe(false);
  });

  test('checkProhibitedFields detects prohibited keys', () => {
    const result = checkProhibitedFields({ prompt: 'secret prompt' });
    expect(result.valid).toBe(false);
    expect(result.code).toBe('PROHIBITED_FIELD');
  });

  test('checkProhibitedFields allows safe payloads', () => {
    const result = checkProhibitedFields({ jobId: 'job_001', status: 'complete' });
    expect(result.valid).toBe(true);
  });

  test('checkProhibitedFields detects prohibited nested keys', () => {
    const result = checkProhibitedFields({ nested: { evidence: 'sensitive' } });
    expect(result.valid).toBe(false);
  });

  test('validatePayloadSchema validates ingestion.started', () => {
    expect(validatePayloadSchema('ingestion.started', { jobId: 'j1', status: 'building' }).valid).toBe(true);
    expect(validatePayloadSchema('ingestion.started', {}).valid).toBe(false);
  });

  test('validatePayloadSchema validates access.denied', () => {
    expect(validatePayloadSchema('access.denied', { resourceType: 'case', action: 'export' }).valid).toBe(true);
  });

  // Investigation telemetry validation tests
  test('validatePayloadSchema validates investigation.created', () => {
    expect(validatePayloadSchema('investigation.created', { investigationId: 'inv_001', initialPhase: 'queued' }).valid).toBe(true);
    expect(validatePayloadSchema('investigation.created', {}).valid).toBe(false);
  });

  test('validatePayloadSchema validates investigation.phase_changed', () => {
    expect(validatePayloadSchema('investigation.phase_changed', { investigationId: 'inv_001', previousPhase: 'queued', nextPhase: 'running' }).valid).toBe(true);
    expect(validatePayloadSchema('investigation.phase_changed', { investigationId: 'inv_001' }).valid).toBe(false);
  });

  test('validatePayloadSchema validates investigation.completed', () => {
    expect(validatePayloadSchema('investigation.completed', { investigationId: 'inv_001' }).valid).toBe(true);
  });

  test('validatePayloadSchema validates investigation.failed', () => {
    expect(validatePayloadSchema('investigation.failed', { investigationId: 'inv_001', errorCode: 'ERR' }).valid).toBe(true);
    expect(validatePayloadSchema('investigation.failed', {}).valid).toBe(false);
  });

  test('envelope shape validates investigation events', () => {
    const result = validateEnvelopeShape({ event: { ...validEvent, eventType: 'investigation.phase_changed', payload: { investigationId: 'inv_001', previousPhase: 'queued', nextPhase: 'running' } } });
    expect(result.valid).toBe(true);
  });
});
