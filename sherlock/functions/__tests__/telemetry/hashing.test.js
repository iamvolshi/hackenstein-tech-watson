const { computePayloadHash, timingSafeEqual, sha256 } = require('../../telemetry/hashing');

describe('Telemetry Hashing', () => {
  test('computePayloadHash returns sha256: prefixed hex', () => {
    const hash = computePayloadHash({ jobId: 'job_1' });
    expect(hash).toMatch(/^sha256:[a-f0-9]{64}$/);
  });

  test('same payload produces same hash', () => {
    const payload = { jobId: 'job_1', status: 'complete' };
    const hash1 = computePayloadHash(payload);
    const hash2 = computePayloadHash(payload);
    expect(hash1).toBe(hash2);
  });

  test('different payloads produce different hashes', () => {
    const hash1 = computePayloadHash({ jobId: 'job_1' });
    const hash2 = computePayloadHash({ jobId: 'job_2' });
    expect(hash1).not.toBe(hash2);
  });

  test('canonical ordering produces same hash for same data', () => {
    const hash1 = computePayloadHash({ b: 1, a: 2 });
    const hash2 = computePayloadHash({ a: 2, b: 1 });
    expect(hash1).toBe(hash2);
  });

  test('timingSafeEqual returns true for matching strings', () => {
    expect(timingSafeEqual('hello', 'hello')).toBe(true);
  });

  test('timingSafeEqual returns false for different strings', () => {
    expect(timingSafeEqual('hello', 'world')).toBe(false);
  });

  test('timingSafeEqual returns false for different length strings', () => {
    expect(timingSafeEqual('short', 'longer')).toBe(false);
  });

  test('sha256 produces consistent output', () => {
    const hash = sha256('test');
    expect(hash).toMatch(/^[a-f0-9]{64}$/);
    expect(sha256('test')).toBe(sha256('test'));
  });
});
