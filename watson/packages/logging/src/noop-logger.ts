import type { LogLevel } from './log-level.js';
import type { Logger } from './logger.js';

export class NoopLogger implements Logger {
  trace(_message: string, _context?: Readonly<Record<string, unknown>>): void {}
  debug(_message: string, _context?: Readonly<Record<string, unknown>>): void {}
  info(_message: string, _context?: Readonly<Record<string, unknown>>): void {}
  warn(_message: string, _context?: Readonly<Record<string, unknown>>): void {}
  error(_message: string, _context?: Readonly<Record<string, unknown>>): void {}
  fatal(_message: string, _context?: Readonly<Record<string, unknown>>): void {}

  isLevelEnabled(_level: LogLevel): boolean {
    return false;
  }

  withContext(_context: Readonly<Record<string, unknown>>): Logger {
    return new NoopLogger();
  }
}
