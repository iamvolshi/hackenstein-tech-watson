export class CommandError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'CommandError';
  }
}

export class UnknownCommandError extends CommandError {
  readonly commandType: string;

  constructor(commandType: string) {
    super(`Unknown command type: ${commandType}`);
    this.name = 'UnknownCommandError';
    this.commandType = commandType;
  }
}

export class DuplicateCommandHandlerError extends CommandError {
  readonly commandType: string;

  constructor(commandType: string) {
    super(`Duplicate command handler for type: ${commandType}`);
    this.name = 'DuplicateCommandHandlerError';
    this.commandType = commandType;
  }
}

export class CommandValidationError extends CommandError {
  readonly commandType: string;

  constructor(commandType: string, detail: string) {
    super(`Validation failed for command ${commandType}: ${detail}`);
    this.name = 'CommandValidationError';
    this.commandType = commandType;
  }
}

export class CommandExecutionError extends CommandError {
  readonly commandType: string;
  declare public cause: Error;

  constructor(commandType: string, cause: Error) {
    super(`Command ${commandType} execution failed: ${cause.message}`);
    this.name = 'CommandExecutionError';
    this.commandType = commandType;
    this.cause = cause;
  }
}

export class MiddlewareExecutionError extends CommandError {
  constructor(message: string, cause?: Error) {
    super(message);
    this.name = 'MiddlewareExecutionError';
    if (cause !== undefined) {
      (this as { cause?: Error }).cause = cause;
    }
  }
}
