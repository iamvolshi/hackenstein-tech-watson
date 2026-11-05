import { LogLevel, ConsoleLogger, NoopLogger, type Logger } from '../src/index.js';

describe('Logger contract', () => {
  it('ConsoleLogger implements Logger', () => {
    const logger: Logger = new ConsoleLogger();
    expect(logger).toBeInstanceOf(ConsoleLogger);
  });

  it('NoopLogger implements Logger', () => {
    const logger: Logger = new NoopLogger();
    expect(logger).toBeInstanceOf(NoopLogger);
  });
});

describe('Logger level filtering', () => {
  it('filters messages below threshold', () => {
    const write = jest.fn();
    const originalWrite = process.stdout.write;
    process.stdout.write = write;

    const logger = new ConsoleLogger({ level: LogLevel.WARN });
    logger.info('should not appear');
    logger.warn('should appear');
    logger.error('should appear too');
    logger.debug('should not appear');

    process.stdout.write = originalWrite;

    expect(write).toHaveBeenCalledTimes(2);
    expect(write.mock.calls[0]![0]).toContain('should appear');
    expect(write.mock.calls[1]![0]).toContain('should appear too');
  });
});

describe('Logger withContext', () => {
  it('propagates context to output', () => {
    const write = jest.fn();
    const originalWrite = process.stdout.write;
    process.stdout.write = write;

    const logger = new ConsoleLogger({ level: LogLevel.INFO });
    const child = logger.withContext({ requestId: 'abc-123' });
    child.info('hello');

    process.stdout.write = originalWrite;

    expect(write).toHaveBeenCalledTimes(1);
    const output = write.mock.calls[0]![0] as string;
    expect(output).toContain('requestId');
    expect(output).toContain('abc-123');
    expect(output).toContain('hello');
  });

  it('merges parent and child contexts', () => {
    const write = jest.fn();
    const originalWrite = process.stdout.write;
    process.stdout.write = write;

    const logger = new ConsoleLogger({
      level: LogLevel.INFO,
      context: { app: 'myapp' },
    });
    const child = logger.withContext({ requestId: 'xyz' });
    child.info('merged');

    process.stdout.write = originalWrite;

    const output = write.mock.calls[0]![0] as string;
    expect(output).toContain('myapp');
    expect(output).toContain('xyz');
  });

  it('child context overrides parent on key conflict', () => {
    const write = jest.fn();
    const originalWrite = process.stdout.write;
    process.stdout.write = write;

    const logger = new ConsoleLogger({
      level: LogLevel.INFO,
      context: { id: 'parent' },
    });
    const child = logger.withContext({ id: 'child' });
    child.info('override');

    process.stdout.write = originalWrite;

    const output = write.mock.calls[0]![0] as string;
    expect(output).toContain('child');
    expect(output).not.toContain('parent');
  });
});

describe('Logger isLevelEnabled', () => {
  it('returns true for levels at or above threshold', () => {
    const logger = new ConsoleLogger({ level: LogLevel.INFO });
    expect(logger.isLevelEnabled(LogLevel.INFO)).toBe(true);
    expect(logger.isLevelEnabled(LogLevel.WARN)).toBe(true);
    expect(logger.isLevelEnabled(LogLevel.ERROR)).toBe(true);
    expect(logger.isLevelEnabled(LogLevel.FATAL)).toBe(true);
  });

  it('returns false for levels below threshold', () => {
    const logger = new ConsoleLogger({ level: LogLevel.INFO });
    expect(logger.isLevelEnabled(LogLevel.TRACE)).toBe(false);
    expect(logger.isLevelEnabled(LogLevel.DEBUG)).toBe(false);
  });

  it('NoopLogger always returns false', () => {
    const logger = new NoopLogger();
    expect(logger.isLevelEnabled(LogLevel.INFO)).toBe(false);
    expect(logger.isLevelEnabled(LogLevel.FATAL)).toBe(false);
  });
});
