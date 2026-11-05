import { NoopLogger, LogLevel } from '../src/index.js';

describe('NoopLogger', () => {
  it('does not write to stdout', () => {
    const write = jest.fn();
    const originalWrite = process.stdout.write;
    process.stdout.write = write;

    const logger = new NoopLogger();
    logger.trace('test');
    logger.debug('test');
    logger.info('test');
    logger.warn('test');
    logger.error('test');
    logger.fatal('test');

    process.stdout.write = originalWrite;

    expect(write).not.toHaveBeenCalled();
  });

  it('returns false for isLevelEnabled', () => {
    const logger = new NoopLogger();
    expect(logger.isLevelEnabled(LogLevel.TRACE)).toBe(false);
    expect(logger.isLevelEnabled(LogLevel.INFO)).toBe(false);
    expect(logger.isLevelEnabled(LogLevel.FATAL)).toBe(false);
  });

  it('withContext returns a NoopLogger', () => {
    const logger = new NoopLogger();
    const child = logger.withContext({ key: 'value' });
    expect(child).toBeInstanceOf(NoopLogger);
  });

  it('accepts context parameter without error', () => {
    const logger = new NoopLogger();
    expect(() => logger.info('msg', { extra: 'data' })).not.toThrow();
    expect(() => logger.error('msg', { err: 'fail' })).not.toThrow();
  });
});
