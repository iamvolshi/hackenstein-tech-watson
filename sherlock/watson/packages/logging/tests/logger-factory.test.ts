import { LoggerFactory, LogLevel, ConsoleLogger, NoopLogger } from '../src/index.js';

describe('LoggerFactory', () => {
  it('creates an enabled ConsoleLogger by default', () => {
    const logger = LoggerFactory.create();
    expect(logger).toBeInstanceOf(ConsoleLogger);
    expect(logger.isLevelEnabled(LogLevel.INFO)).toBe(true);
    expect(logger.isLevelEnabled(LogLevel.DEBUG)).toBe(false);
  });

  it('creates a ConsoleLogger with custom level', () => {
    const logger = LoggerFactory.create({ level: LogLevel.DEBUG });
    expect(logger).toBeInstanceOf(ConsoleLogger);
    expect(logger.isLevelEnabled(LogLevel.DEBUG)).toBe(true);
  });

  it('creates a NoopLogger when disabled', () => {
    const logger = LoggerFactory.create({ enabled: false });
    expect(logger).toBeInstanceOf(NoopLogger);
  });

  it('NoopLogger has all methods no-op', () => {
    const write = jest.fn();
    const originalWrite = process.stdout.write;
    process.stdout.write = write;

    const logger = LoggerFactory.create({ enabled: false });
    logger.info('test');

    process.stdout.write = originalWrite;

    expect(write).not.toHaveBeenCalled();
  });

  it('creates a ConsoleLogger with context', () => {
    const logger = LoggerFactory.create({
      level: LogLevel.INFO,
      context: { app: 'test' },
    });
    expect(logger).toBeInstanceOf(ConsoleLogger);
    expect(logger.isLevelEnabled(LogLevel.INFO)).toBe(true);
  });
});
