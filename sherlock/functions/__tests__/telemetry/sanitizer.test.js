const { sanitizeEvent, sanitizePayload, sanitizeError } = require('../../telemetry/sanitizer');

describe('Telemetry Sanitizer', () => {
  test('sanitizePayload removes prohibited keys', () => {
    const payload = {
      jobId: 'job_001',
      status: 'complete',
      prompt: 'this should be removed',
      evidence: 'also removed',
      token: 'secret-token',
    };
    const result = sanitizePayload(payload);
    expect(result.jobId).toBe('job_001');
    expect(result.status).toBe('complete');
    expect(result.prompt).toBeUndefined();
    expect(result.evidence).toBeUndefined();
    expect(result.token).toBeUndefined();
  });

  test('sanitizePayload handles nested prohibited keys', () => {
    const payload = {
      jobId: 'job_001',
      nested: {
        finding: 'removed',
        validField: 'kept',
      },
    };
    const result = sanitizePayload(payload);
    expect(result.jobId).toBe('job_001');
    expect(result.nested.finding).toBeUndefined();
    expect(result.nested.validField).toBe('kept');
  });

  test('sanitizePayload strips oversized arrays', () => {
    const payload = { items: Array(150).fill('x') };
    const result = sanitizePayload(payload);
    expect(result.items).toBeUndefined();
  });

  test('sanitizePayload strips oversized strings', () => {
    const payload = { longField: 'x'.repeat(2000) };
    const result = sanitizePayload(payload);
    expect(result.longField).toBeUndefined();
  });

  test('sanitizeEvent allows only approved fields', () => {
    const event = {
      eventId: 'evt_001',
      eventType: 'test.event',
      maliciousField: 'should be stripped',
      producer: { application: 'SHERLOCK', secretKey: 'should-be-removed' },
      subject: { caseId: 'case_001', email: 'user@example.com' },
      payload: { jobId: 'job_001' },
    };
    const result = sanitizeEvent(event);
    expect(result.eventId).toBe('evt_001');
    expect(result.maliciousField).toBeUndefined();
    expect(result.producer.application).toBe('SHERLOCK');
    expect(result.producer.secretKey).toBeUndefined();
    expect(result.subject.caseId).toBe('case_001');
    expect(result.subject.email).toBeUndefined();
  });

  test('sanitizeError extracts safe fields', () => {
    const error = new Error('Something went wrong');
    error.code = 'INGESTION_FAILED';
    error.category = 'processing';
    const result = sanitizeError(error);
    expect(result.errorCode).toBe('INGESTION_FAILED');
    expect(result.errorCategory).toBe('processing');
  });

  test('sanitizeError handles non-object', () => {
    expect(sanitizeError(null).errorCode).toBe('UNKNOWN');
    expect(sanitizeError('string').errorCode).toBe('UNKNOWN');
  });
});
