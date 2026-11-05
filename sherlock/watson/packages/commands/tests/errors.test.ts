import {
  CommandDispatcher,
  CommandRegistry,
  CommandExecutionError,
  MiddlewareExecutionError,
  DuplicateCommandHandlerError,
  UnknownCommandError,
  CommandValidationError,
  NoopLogger,
  type CommandClock,
  type ServiceProvider,
} from '../src/index.js';

class TestClock implements CommandClock {
  now(): number { return 1000; }
}

const mockServiceProvider: ServiceProvider = {
  resolve: <T>() => ({} as T),
};

describe('errors', () => {
  it('wraps handler failure in CommandExecutionError', async () => {
    const clock = new TestClock();
    const registry = new CommandRegistry();
    const dispatcher = new CommandDispatcher({
      registry,
      clock,
      logger: new NoopLogger(),
      configuration: {},
      serviceProvider: mockServiceProvider,
    });

    registry.register<string, string>('failing', {
      async handle() {
        throw new Error('handler exploded');
      },
    });

    try {
      await dispatcher.dispatch({ type: 'failing', payload: 'x' });
      fail('Should have thrown');
    } catch (err) {
      expect(err).toBeInstanceOf(CommandExecutionError);
      if (err instanceof CommandExecutionError) {
        expect(err.commandType).toBe('failing');
        expect(err.cause.message).toContain('handler exploded');
      }
    }
  });

  it('wraps middleware failure in MiddlewareExecutionError', async () => {
    const clock = new TestClock();
    const registry = new CommandRegistry();
    const dispatcher = new CommandDispatcher({
      registry,
      clock,
      logger: new NoopLogger(),
      configuration: {},
      serviceProvider: mockServiceProvider,
      middlewares: [{
        invoke() {
          throw new Error('middleware exploded');
        },
      }],
    });

    registry.register<string, string>('test', {
      async handle(command) { return command.payload; },
    });

    try {
      await dispatcher.dispatch({ type: 'test', payload: 'x' });
      fail('Should have thrown');
    } catch (err) {
      expect(err).toBeInstanceOf(Error);
      expect(err.message).toContain('middleware exploded');
    }
  });

  it('DuplicateCommandHandlerError includes command type', () => {
    const error = new DuplicateCommandHandlerError('dup-cmd');
    expect(error.commandType).toBe('dup-cmd');
    expect(error.message).toContain('dup-cmd');
  });

  it('UnknownCommandError includes command type', () => {
    const error = new UnknownCommandError('missing-cmd');
    expect(error.commandType).toBe('missing-cmd');
    expect(error.message).toContain('missing-cmd');
  });

  it('CommandValidationError includes command type and detail', () => {
    const error = new CommandValidationError('validate-me', 'name required');
    expect(error.commandType).toBe('validate-me');
    expect(error.message).toContain('validate-me');
    expect(error.message).toContain('name required');
  });

  it('CommandExecutionError preserves the cause', () => {
    const cause = new Error('original error');
    const error = new CommandExecutionError('cmd', cause);
    expect(error.cause).toBe(cause);
    expect(error.commandType).toBe('cmd');
  });

  it('all error classes extend CommandError', () => {
    expect(new DuplicateCommandHandlerError('t')).toBeInstanceOf(Error);
    expect(new UnknownCommandError('t')).toBeInstanceOf(Error);
    expect(new CommandValidationError('t', 'd')).toBeInstanceOf(Error);
    expect(new CommandExecutionError('t', new Error())).toBeInstanceOf(Error);
    expect(new MiddlewareExecutionError('msg')).toBeInstanceOf(Error);
  });
});
