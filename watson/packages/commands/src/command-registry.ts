import type { CommandHandler } from './command-handler.js';
import type { CommandValidator } from './command-validator.js';
import { DuplicateCommandHandlerError, UnknownCommandError } from './command-errors.js';

interface HandlerEntry {
  handler: CommandHandler<unknown, unknown>;
  validator: CommandValidator<unknown> | undefined;
}

export class CommandRegistry {
  private readonly _entries: Map<string, HandlerEntry> = new Map();

  register<TPayload, TResult>(
    commandType: string,
    handler: CommandHandler<TPayload, TResult>,
    validator?: CommandValidator<TPayload>,
  ): void {
    if (this._entries.has(commandType)) {
      throw new DuplicateCommandHandlerError(commandType);
    }
    this._entries.set(commandType, {
      handler: handler as CommandHandler<unknown, unknown>,
      validator: validator as CommandValidator<unknown> | undefined,
    });
  }

  getHandler<TPayload, TResult>(commandType: string): CommandHandler<TPayload, TResult> {
    const entry = this._entries.get(commandType);
    if (entry === undefined) {
      throw new UnknownCommandError(commandType);
    }
    return entry.handler as CommandHandler<TPayload, TResult>;
  }

  getValidator(commandType: string): CommandValidator<unknown> | undefined {
    const entry = this._entries.get(commandType);
    if (entry === undefined) {
      throw new UnknownCommandError(commandType);
    }
    return entry.validator;
  }

  has(commandType: string): boolean {
    return this._entries.has(commandType);
  }

  get registeredTypes(): readonly string[] {
    return [...this._entries.keys()];
  }
}
