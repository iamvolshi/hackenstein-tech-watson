import {
  HealthError,
  DuplicateHealthCheckError,
  InvalidHealthCheckError,
  InvalidHealthOptionsError,
  HealthRegistryDisposedError,
  HealthEvaluatorDisposedError,
  HealthClockError,
  HealthEvaluationError,
} from '../src/index.js';

describe('errors', () => {
  it('HealthError is base type', () => {
    const err = new HealthError('test');
    expect(err).toBeInstanceOf(Error);
    expect(err.name).toBe('HealthError');
  });

  it('DuplicateHealthCheckError includes checkId', () => {
    const err = new DuplicateHealthCheckError('my-check');
    expect(err.checkId).toBe('my-check');
    expect(err.message).toContain('my-check');
  });

  it('InvalidHealthCheckError has message', () => {
    const err = new InvalidHealthCheckError('bad id');
    expect(err.message).toBe('bad id');
  });

  it('InvalidHealthOptionsError has message', () => {
    const err = new InvalidHealthOptionsError('bad opts');
    expect(err.message).toBe('bad opts');
  });

  it('HealthRegistryDisposedError has message', () => {
    const err = new HealthRegistryDisposedError();
    expect(err.message).toContain('disposed');
  });

  it('HealthEvaluatorDisposedError has message', () => {
    const err = new HealthEvaluatorDisposedError();
    expect(err.message).toContain('disposed');
  });

  it('HealthClockError has message', () => {
    const err = new HealthClockError('negative time');
    expect(err.message).toContain('negative');
  });

  it('HealthEvaluationError includes evaluationId', () => {
    const err = new HealthEvaluationError('eval-1', 'failed');
    expect(err.evaluationId).toBe('eval-1');
  });
});
