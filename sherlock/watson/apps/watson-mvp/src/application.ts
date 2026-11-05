import { LoggerFactory, LogLevel } from '@archetron/watson-logging';
import type { Logger } from '@archetron/watson-logging';
import { buildServices } from './services.js';
import { bootstrap } from './bootstrap.js';
import { runCommandLoop } from './command-loop.js';

export interface ApplicationOptions {
  readonly logLevel?: LogLevel;
  readonly config?: Record<string, unknown>;
}

export async function runApplication(options?: ApplicationOptions): Promise<void> {
  const logLevel = options?.logLevel ?? LogLevel.INFO;
  const logger: Logger = LoggerFactory.create({ level: logLevel });
  const config: Readonly<Record<string, unknown>> = Object.freeze(options?.config ?? {});

  const services = buildServices(logger, config);

  await bootstrap(services);

  await runCommandLoop(services);

  logger.info('Application shutdown complete');
}
