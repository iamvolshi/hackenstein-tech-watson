const { isValidEventType, validatePayload, KNOWN_EVENT_TYPES } = require('../../telemetry/schemas');

describe('Telemetry Schemas', () => {
  test('KNOWN_EVENT_TYPES contains all required types', () => {
    const required = [
      'case.created',
      'ingestion.started', 'ingestion.completed', 'ingestion.failed',
      'reconstruction.started', 'reconstruction.completed', 'reconstruction.failed',
      'investigation.created', 'investigation.phase_changed', 'investigation.completed', 'investigation.failed',
      'export.started', 'export.completed', 'export.failed',
      'job.retry_scheduled', 'job.recovered', 'job.timed_out',
      'integrity.warning', 'access.denied',
    ];
    for (const type of required) {
      expect(KNOWN_EVENT_TYPES.has(type)).toBe(true);
    }
  });

  test('isValidEventType returns true for known types', () => {
    expect(isValidEventType('case.created')).toBe(true);
    expect(isValidEventType('ingestion.completed')).toBe(true);
  });

  test('isValidEventType returns false for unknown types', () => {
    expect(isValidEventType('unknown.event')).toBe(false);
  });

  test('validatePayload validates case.created', () => {
    expect(validatePayload('case.created', { caseVersion: 2, source: 'user' })).toBe(true);
    expect(validatePayload('case.created', {})).toBe(false);
  });

  test('validatePayload validates ingestion.completed', () => {
    expect(validatePayload('ingestion.completed', { jobId: 'job_1', status: 'complete' })).toBe(true);
    expect(validatePayload('ingestion.completed', {})).toBe(false);
  });

  test('validatePayload validates ingestion.failed', () => {
    expect(validatePayload('ingestion.failed', { jobId: 'job_1', status: 'failed', errorCode: 'ERR' })).toBe(true);
  });

  test('validatePayload validates access.denied', () => {
    expect(validatePayload('access.denied', { resourceType: 'case', action: 'export', reasonCode: 'DENIED' })).toBe(true);
    expect(validatePayload('access.denied', {})).toBe(false);
  });

  test('validatePayload returns false for unknown event types', () => {
    expect(validatePayload('unknown.event', {})).toBe(false);
  });
});
