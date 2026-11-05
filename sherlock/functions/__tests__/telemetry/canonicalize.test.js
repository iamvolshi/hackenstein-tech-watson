const { canonicalize } = require('../../telemetry/canonicalize');

describe('Telemetry Canonicalization', () => {
  test('canonicalizes string values', () => {
    expect(canonicalize('hello')).toBe('"hello"');
  });

  test('canonicalizes number values', () => {
    expect(canonicalize(42)).toBe('42');
    expect(canonicalize(3.14)).toBe('3.14');
  });

  test('canonicalizes boolean values', () => {
    expect(canonicalize(true)).toBe('true');
    expect(canonicalize(false)).toBe('false');
  });

  test('canonicalizes null', () => {
    expect(canonicalize(null)).toBe('null');
    expect(canonicalize(undefined)).toBe('null');
  });

  test('canonicalizes empty object', () => {
    expect(canonicalize({})).toBe('{}');
  });

  test('produces deterministic key ordering', () => {
    const obj = { b: 1, a: 2, c: 3 };
    expect(canonicalize(obj)).toBe('{"a":2,"b":1,"c":3}');
  });

  test('canonicalizes nested objects', () => {
    const obj = { outer: { z: 1, a: 2 }, name: 'test' };
    expect(canonicalize(obj)).toBe('{"name":"test","outer":{"a":2,"z":1}}');
  });

  test('canonicalizes arrays preserving order', () => {
    const obj = { items: [3, 1, 2] };
    expect(canonicalize(obj)).toBe('{"items":[3,1,2]}');
  });

  test('excludes signature and payloadHash fields', () => {
    const obj = { eventId: 'evt_1', signature: 'abc', payloadHash: 'sha256:xyz' };
    const result = canonicalize(obj);
    expect(result).not.toContain('signature');
    expect(result).not.toContain('payloadHash');
    expect(result).toContain('eventId');
  });

  test('handles complex event envelope', () => {
    const envelope = {
      eventId: 'evt_001',
      eventType: 'ingestion.completed',
      payload: { jobId: 'job_1', status: 'complete' },
      signature: 'sig123',
      payloadHash: 'sha256:abc',
    };
    const result = canonicalize(envelope);
    expect(result).not.toContain('sig123');
    expect(result).not.toContain('sha256:abc');
    expect(result).toContain('ingestion.completed');
  });
});
