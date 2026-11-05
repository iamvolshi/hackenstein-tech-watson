import type { Logger } from './logger.js';
import { ConsoleLogger } from './console-logger.js';
import { NoopLogger } from './noop-logger.js';
import type { LogLevel } from './log-level.js';

export interface LoggerOptions {
  readonly level?: LogLevel;
  readonly context?: Readonly<Record<string, unknown>>;
  readonly enabled?: boolean;
}

export const LoggerFactory = {
  create(options?: LoggerOptions): Logger {
    if (options?.enabled === false) {
      return new NoopLogger();
    }
    const level = options?.level;
    const context = options?.context;
    return new ConsoleLogger({
      ...(level !== undefined ? { level } : {}),
      ...(context !== undefined ? { context } : {}),
    });
  },
};
