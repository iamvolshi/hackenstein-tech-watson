import type { Command } from './command.js';
import type { CommandEnvelope } from './command-envelope.js';
import type { CommandContext } from './command-context.js';
import type { CommandMiddleware } from './command-middleware.js';
import type { CommandResult } from './command-result.js';
import { CommandRegistry } from './command-registry.js';
import { createCommandId } from './command-id.js';
import {
  CommandValidationError,
  CommandExecutionError,
  MiddlewareExecutionError,
  UnknownCommandError,
} from './command-errors.js';
import type { ServiceProvider } from '@archetron/watson-container';
import type { Logger } from '@archetron/watson-logging';

export interface CommandClock {
  now(): number;
}

export interface DispatchOptions {
  readonly correlationId?: string;
  readonly causationId?: string;
}

export class CommandDispatcher {
  private readonly _registry: CommandRegistry;
  private readonly _middlewares: readonly CommandMiddleware[];
  private readonly _clock: CommandClock;
  private readonly _logger: Logger;
  private readonly _configuration: Readonly<Record<string, unknown>>;
  private readonly _serviceProvider: ServiceProvider;

  constructor(options: {
    readonly registry: CommandRegistry;
    readonly middlewares?: readonly CommandMiddleware[];
    readonly clock: CommandClock;
    readonly logger: Logger;
    readonly configuration: Readonly<Record<string, unknown>>;
    readonly serviceProvider: ServiceProvider;
  }) {
    this._registry = options.registry;
    this._middlewares = [...(options.middlewares ?? [])];
    this._clock = options.clock;
    this._logger = options.logger;
    this._configuration = options.configuration;
    this._serviceProvider = options.serviceProvider;
  }

  async dispatch<TPayload, TResult>(
    command: Command<TPayload>,
    options?: DispatchOptions,
  ): Promise<CommandResult<TResult>> {
    const startTime = this._clock.now();
    const envelope = this.createEnvelope(command, options);
    const context = this.createContext(envelope);

    this._logger.debug(`Dispatching command ${envelope.command.type} [${envelope.id}]`);

    const validator = this._registry.getValidator(command.type);

    if (validator !== undefined) {
      try {
        validator.validate(command.payload);
      } catch (err: unknown) {
        const error = err instanceof CommandValidationError
          ? err
          : new CommandValidationError(
              command.type,
              err instanceof Error ? err.message : String(err),
            );
        throw error;
      }
    }

    try {
      const handler = this._registry.getHandler<TPayload, TResult>(command.type);

      let middlewareIndex = 0;
      const executeChain = async (): Promise<TResult> => {
        if (middlewareIndex < this._middlewares.length) {
          const idx = middlewareIndex;
          middlewareIndex++;
          const mw = this._middlewares[idx];
          if (mw === undefined) {
            return handler.handle(command, context);
          }
          return mw.invoke(envelope, context, executeChain) as Promise<TResult>;
        }
        return handler.handle(command, context);
      };

      const value = await executeChain();
      const duration = this._clock.now() - startTime;

      return {
        success: true,
        commandType: command.type,
        value,
        duration,
      };
    } catch (err: unknown) {
      if (
        err instanceof CommandExecutionError ||
        err instanceof MiddlewareExecutionError
      ) {
        throw err;
      }

      if (err instanceof UnknownCommandError) {
        throw err;
      }

      if (err instanceof CommandValidationError) {
        throw err;
      }

      const error = err instanceof Error ? err : new Error(String(err));
      throw new CommandExecutionError(command.type, error);
    }
  }

  private createEnvelope<TPayload>(
    command: Command<TPayload>,
    options?: DispatchOptions,
  ): CommandEnvelope<TPayload> {
    const id = createCommandId();
    const causationId = options?.causationId;
    return {
      command,
      id,
      timestamp: this._clock.now(),
      correlationId: options?.correlationId ?? id,
      ...(causationId !== undefined ? { causationId } : {}),
    } as CommandEnvelope<TPayload>;
  }

  private createContext<TPayload>(envelope: CommandEnvelope<TPayload>): CommandContext {
    return {
      commandId: envelope.id,
      correlationId: envelope.correlationId,
      logger: this._logger,
      configuration: this._configuration,
      serviceProvider: this._serviceProvider,
    };
  }
}
