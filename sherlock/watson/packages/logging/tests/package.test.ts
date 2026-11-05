import {
  LogLevel,
  Logger,
  ConsoleLogger,
  NoopLogger,
  LoggerFactory,
  LoggerOptions,
} from '../src/index.js';

describe('package exports', () => {
  it('exports LogLevel enum', () => {
    expect(LogLevel.INFO).toBe(2);
    expect(LogLevel.ERROR).toBe(4);
  });

  it('exports Logger type', () => {
    const logger: Logger = new NoopLogger();
    expect(logger).toBeDefined();
  });

  it('exports ConsoleLogger', () => {
    expect(ConsoleLogger).toBeDefined();
  });

  it('exports NoopLogger', () => {
    expect(NoopLogger).toBeDefined();
  });

  it('exports LoggerFactory', () => {
    expect(LoggerFactory.create).toBeInstanceOf(Function);
  });

  it('exports LoggerOptions type', () => {
    const opts: LoggerOptions = { level: LogLevel.DEBUG, enabled: true };
    expect(opts.level).toBe(LogLevel.DEBUG);
  });
});
