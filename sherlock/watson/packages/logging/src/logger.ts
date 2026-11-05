import type { LogLevel } from './log-level.js';

export interface Logger {
  trace(message: string, context?: Readonly<Record<string, unknown>>): void;
  debug(message: string, context?: Readonly<Record<string, unknown>>): void;
  info(message: string, context?: Readonly<Record<string, unknown>>): void;
  warn(message: string, context?: Readonly<Record<string, unknown>>): void;
  error(message: string, context?: Readonly<Record<string, unknown>>): void;
  fatal(message: string, context?: Readonly<Record<string, unknown>>): void;

  isLevelEnabled(level: LogLevel): boolean;

  withContext(context: Readonly<Record<string, unknown>>): Logger;
}
