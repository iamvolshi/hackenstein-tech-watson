import { LogLevel } from './log-level.js';
import type { Logger } from './logger.js';

const LEVEL_LABELS: Record<LogLevel, string> = {
  [LogLevel.TRACE]: 'TRACE',
  [LogLevel.DEBUG]: 'DEBUG',
  [LogLevel.INFO]: 'INFO',
  [LogLevel.WARN]: 'WARN',
  [LogLevel.ERROR]: 'ERROR',
  [LogLevel.FATAL]: 'FATAL',
};

export class ConsoleLogger implements Logger {
  private readonly _level: LogLevel;
  private readonly _context: Readonly<Record<string, unknown>> | undefined;

  constructor(options?: {
    readonly level?: LogLevel;
    readonly context?: Readonly<Record<string, unknown>>;
  }) {
    this._level = options?.level ?? LogLevel.INFO;
    this._context = options?.context;
  }

  trace(message: string, context?: Readonly<Record<string, unknown>>): void {
    this.log(LogLevel.TRACE, message, context);
  }

  debug(message: string, context?: Readonly<Record<string, unknown>>): void {
    this.log(LogLevel.DEBUG, message, context);
  }

  info(message: string, context?: Readonly<Record<string, unknown>>): void {
    this.log(LogLevel.INFO, message, context);
  }

  warn(message: string, context?: Readonly<Record<string, unknown>>): void {
    this.log(LogLevel.WARN, message, context);
  }

  error(message: string, context?: Readonly<Record<string, unknown>>): void {
    this.log(LogLevel.ERROR, message, context);
  }

  fatal(message: string, context?: Readonly<Record<string, unknown>>): void {
    this.log(LogLevel.FATAL, message, context);
  }

  isLevelEnabled(level: LogLevel): boolean {
    return level >= this._level;
  }

  withContext(context: Readonly<Record<string, unknown>>): Logger {
    return new ConsoleLogger({
      level: this._level,
      context: { ...this._context, ...context },
    });
  }

  private log(
    level: LogLevel,
    message: string,
    callContext?: Readonly<Record<string, unknown>>,
  ): void {
    if (!this.isLevelEnabled(level)) {
      return;
    }

    const timestamp = new Date().toISOString();
    const label = LEVEL_LABELS[level];
    const mergedContext = this.mergeContext(callContext);
    const contextStr =
      mergedContext !== undefined ? ` ${JSON.stringify(mergedContext)}` : '';

    process.stdout.write(`[${timestamp}] [${label}] ${message}${contextStr}\n`);
  }

  private mergeContext(
    callContext?: Readonly<Record<string, unknown>>,
  ): Readonly<Record<string, unknown>> | undefined {
    if (this._context === undefined && callContext === undefined) {
      return undefined;
    }
    if (this._context === undefined) {
      return callContext;
    }
    if (callContext === undefined) {
      return this._context;
    }
    return { ...this._context, ...callContext };
  }
}
