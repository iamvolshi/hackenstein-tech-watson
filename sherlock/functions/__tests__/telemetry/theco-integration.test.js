/**
 * THECO Telemetry Integration Tests
 */

jest.mock('firebase-admin', () => {
  const docs = {};
  const c = (key) => { if (!docs[key]) docs[key] = { _data: {}, set: jest.fn((v) => { Object.assign(docs[key]._data, v); return Promise.resolve(); }), get: jest.fn(() => Promise.resolve({ exists: true, data: () => ({ ...docs[key]._data }) })), update: jest.fn((v) => { Object.assign(docs[key]._data, v); return Promise.resolve(); }) }; return docs[key]; };
  const chain = () => ({ doc: (id) => { const d = c(id); d.collection = jest.fn(() => ({ doc: (s) => c(id + '/' + (s || 'a')), get: jest.fn(), add: jest.fn((v) => { c(id + '/a').set(v); return { id: 'auto' }; }) })); return d; }, get: jest.fn(), where: jest.fn().mockReturnThis(), orderBy: jest.fn().mockReturnThis(), limit: jest.fn().mockReturnThis(), add: jest.fn() });
  return { initializeApp: jest.fn(), firestore: () => ({ collection: jest.fn(() => chain()), runTransaction: jest.fn((fn) => fn({ get: jest.fn(), update: jest.fn(), set: jest.fn() })), batch: jest.fn(() => ({ set: jest.fn(), update: jest.fn(), commit: jest.fn() })) }) };
});

jest.mock('firebase-admin/firestore', () => {
  const docs = {};
  const c = (key) => { if (!docs[key]) docs[key] = { _data: {}, set: jest.fn((v) => { Object.assign(docs[key]._data, v); return Promise.resolve(); }), get: jest.fn(() => Promise.resolve({ exists: true, data: () => ({ ...docs[key]._data }) })), update: jest.fn((v) => { Object.assign(docs[key]._data, v); return Promise.resolve(); }) }; return docs[key]; };
  const chain = () => ({ doc: (id) => { const d = c(id); d.collection = jest.fn(() => ({ doc: (s) => c(id + '/' + (s || 'a')), get: jest.fn(), add: jest.fn((v) => { c(id + '/a').set(v); return { id: 'auto' }; }) })); return d; }, get: jest.fn(), where: jest.fn().mockReturnThis(), orderBy: jest.fn().mockReturnThis(), limit: jest.fn().mockReturnThis(), add: jest.fn() });
  return { getFirestore: jest.fn(() => ({ collection: jest.fn(() => chain()), runTransaction: jest.fn((fn) => fn({ get: jest.fn(), update: jest.fn(), set: jest.fn() })), batch: jest.fn(() => ({ set: jest.fn(), update: jest.fn(), commit: jest.fn() })) })), FieldValue: { serverTimestamp: () => ({}) }, Timestamp: { now: () => ({ toDate: () => new Date() }) } };
});

jest.mock('firebase-functions', () => ({
  logger: { info: jest.fn(), warn: jest.fn(), error: jest.fn() },
}));

jest.mock('../../telemetryMirror');

const { emitTelemetry } = require('../../theco/telemetry');

describe('THECO Telemetry Integration', () => {
  const investigationId = 'investigation_test_001';

  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('PROGRESSIVE_STARTED stores code and detail', async () => {
    const { mirrorTelemetry } = require('../../telemetryMirror');
    await emitTelemetry(investigationId, 'PROGRESSIVE_STARTED', { phase: 'queued' });
    expect(mirrorTelemetry).toHaveBeenCalledWith(
      investigationId,
      expect.objectContaining({ agent: 'theco', code: 'PROGRESSIVE_STARTED', detail: { phase: 'queued' } })
    );
  });

  test('PHASE_TRANSITION stores code and detail', async () => {
    const { mirrorTelemetry } = require('../../telemetryMirror');
    await emitTelemetry(investigationId, 'PHASE_TRANSITION', { phase: 'running', previousPhase: 'queued' });
    expect(mirrorTelemetry).toHaveBeenCalledWith(
      investigationId,
      expect.objectContaining({ agent: 'theco', code: 'PHASE_TRANSITION', detail: { phase: 'running', previousPhase: 'queued' } })
    );
  });

  test('INVESTIGATION_COMPLETE stores code and detail', async () => {
    const { mirrorTelemetry } = require('../../telemetryMirror');
    await emitTelemetry(investigationId, 'INVESTIGATION_COMPLETE', { planId: 'plan_1' });
    expect(mirrorTelemetry).toHaveBeenCalledWith(
      investigationId,
      expect.objectContaining({ agent: 'theco', code: 'INVESTIGATION_COMPLETE', detail: { planId: 'plan_1' } })
    );
  });

  test('INVESTIGATION_FAILED stores code and detail', async () => {
    const { mirrorTelemetry } = require('../../telemetryMirror');
    await emitTelemetry(investigationId, 'INVESTIGATION_FAILED', { planId: 'plan_1' });
    expect(mirrorTelemetry).toHaveBeenCalledWith(
      investigationId,
      expect.objectContaining({ agent: 'theco', code: 'INVESTIGATION_FAILED', detail: { planId: 'plan_1' } })
    );
  });

  test('emitTelemetry does not throw', async () => {
    await expect(emitTelemetry(investigationId, 'PROGRESSIVE_STARTED', { phase: 'queued' })).resolves.not.toThrow();
  });

  test('all codes go through mirrorTelemetry', async () => {
    const { mirrorTelemetry } = require('../../telemetryMirror');
    await emitTelemetry(investigationId, 'PLAN_RECEIVED', {});
    expect(mirrorTelemetry).toHaveBeenCalledWith(
      investigationId,
      expect.objectContaining({ code: 'PLAN_RECEIVED' })
    );
  });

  test('handles call without detail', async () => {
    const { mirrorTelemetry } = require('../../telemetryMirror');
    await expect(emitTelemetry(investigationId, 'PROGRESSIVE_STARTED')).resolves.not.toThrow();
    expect(mirrorTelemetry).toHaveBeenCalledWith(
      investigationId,
      expect.objectContaining({ code: 'PROGRESSIVE_STARTED', detail: null })
    );
  });

  test('multiple emits each create separate entries', async () => {
    const { mirrorTelemetry } = require('../../telemetryMirror');
    await emitTelemetry(investigationId, 'PROGRESSIVE_STARTED', { phase: 'queued' });
    await emitTelemetry(investigationId, 'PHASE_TRANSITION', { phase: 'running' });
    expect(mirrorTelemetry).toHaveBeenCalledTimes(2);
  });
});
