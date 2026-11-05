import { ConsoleLogger, LogLevel } from '../src/index.js';

describe('ConsoleLogger', () => {
  beforeEach(() => {
    jest.restoreAllMocks();
  });

  it('defaults to INFO level', () => {
    const logger = new ConsoleLogger();
    expect(logger.isLevelEnabled(LogLevel.INFO)).toBe(true);
    expect(logger.isLevelEnabled(LogLevel.DEBUG)).toBe(false);
  });

  it('accepts custom level', () => {
    const logger = new ConsoleLogger({ level: LogLevel.DEBUG });
    expect(logger.isLevelEnabled(LogLevel.DEBUG)).toBe(true);
    expect(logger.isLevelEnabled(LogLevel.TRACE)).toBe(false);
  });

  it('writes formatted output to stdout', () => {
    const write = jest.fn();
    const originalWrite = process.stdout.write;
    process.stdout.write = write;

    const logger = new ConsoleLogger({ level: LogLevel.INFO });
    logger.info('test message');

    process.stdout.write = originalWrite;

    expect(write).toHaveBeenCalledTimes(1);
    const output = write.mock.calls[0]![0] as string;
    expect(output).toMatch(/^\[\d{4}-\d{2}-\d{2}T/);
    expect(output).toContain('[INFO]');
    expect(output).toContain('test message');
    expect(output.endsWith('\n')).toBe(true);
  });

  it('calls all log level methods', () => {
    const write = jest.fn();
    const originalWrite = process.stdout.write;
    process.stdout.write = write;

    const logger = new ConsoleLogger({ level: LogLevel.TRACE });
    logger.trace('t');
    logger.debug('d');
    logger.info('i');
    logger.warn('w');
    logger.error('e');
    logger.fatal('f');

    process.stdout.write = originalWrite;

    expect(write).toHaveBeenCalledTimes(6);
    const outputs = write.mock.calls.map((c: unknown[]) => c[0] as string);
    expect(outputs[0]).toContain('[TRACE]');
    expect(outputs[1]).toContain('[DEBUG]');
    expect(outputs[2]).toContain('[INFO]');
    expect(outputs[3]).toContain('[WARN]');
    expect(outputs[4]).toContain('[ERROR]');
    expect(outputs[5]).toContain('[FATAL]');
  });

  it('includes call-site context in output', () => {
    const write = jest.fn();
    const originalWrite = process.stdout.write;
    process.stdout.write = write;

    const logger = new ConsoleLogger({ level: LogLevel.INFO });
    logger.info('with ctx', { userId: 42 });

    process.stdout.write = originalWrite;

    const output = write.mock.calls[0]![0] as string;
    expect(output).toContain('"userId"');
    expect(output).toContain('42');
  });
});
