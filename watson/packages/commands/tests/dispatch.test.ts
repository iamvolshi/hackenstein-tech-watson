import {
  CommandDispatcher,
  CommandRegistry,
  Command,
  CommandHandler,
  UnknownCommandError,
  DuplicateCommandHandlerError,
  NoopLogger,
  type CommandClock,
  type ServiceProvider,
} from '../src/index.js';

class TestClock implements CommandClock {
  private _now = 1000;
  now(): number { return this._now; }
  advance(ms: number): void { this._now += ms; }
}

const mockServiceProvider: ServiceProvider = {
  resolve: () => { throw new Error('not implemented'); },
};

function createDispatcher(): { registry: CommandRegistry; dispatcher: CommandDispatcher; clock: TestClock } {
  const clock = new TestClock();
  const registry = new CommandRegistry();
  const dispatcher = new CommandDispatcher({
    registry,
    clock,
    logger: new NoopLogger(),
    configuration: {},
    serviceProvider: mockServiceProvider,
  });
  return { registry, dispatcher, clock };
}

describe('dispatch', () => {
  it('dispatches a command to the registered handler and returns the result', async () => {
    const { registry, dispatcher } = createDispatcher();

    registry.register<string, string>('greet', {
      async handle(command) {
        return `Hello, ${command.payload}!`;
      },
    });

    const command: Command<string> = { type: 'greet', payload: 'World' };
    const result = await dispatcher.dispatch(command);

    expect(result.success).toBe(true);
    expect(result.value).toBe('Hello, World!');
    expect(result.commandType).toBe('greet');
  });

  it('throws UnknownCommandError for unregistered command type', async () => {
    const { dispatcher } = createDispatcher();

    const command: Command<string> = { type: 'unknown', payload: 'test' };
    await expect(dispatcher.dispatch(command)).rejects.toThrow(UnknownCommandError);
  });

  it('throws DuplicateCommandHandlerError on duplicate registration', () => {
    const { registry } = createDispatcher();

    const handler: CommandHandler<string, string> = {
      async handle(command) { return command.payload; },
    };

    registry.register('dup', handler);
    expect(() => registry.register('dup', handler)).toThrow(DuplicateCommandHandlerError);
  });

  it('returns duration in the result', async () => {
    const { registry, dispatcher } = createDispatcher();

    registry.register<string, string>('slow', {
      async handle(command) { return command.payload; },
    });

    const command: Command<string> = { type: 'slow', payload: 'x' };
    const result = await dispatcher.dispatch(command);

    expect(result.duration).toBeGreaterThanOrEqual(0);
    expect(typeof result.duration).toBe('number');
  });

  it('provides command context to the handler', async () => {
    const { registry, dispatcher } = createDispatcher();
    let receivedContext: unknown;

    registry.register<string, string>('test', {
      async handle(command, context) {
        receivedContext = context;
        return command.payload;
      },
    });

    await dispatcher.dispatch({ type: 'test', payload: 'val' });

    expect(receivedContext).toBeDefined();
    expect((receivedContext as Record<string, unknown>).commandId).toBeDefined();
    expect((receivedContext as Record<string, unknown>).correlationId).toBeDefined();
    expect((receivedContext as Record<string, unknown>).logger).toBeInstanceOf(NoopLogger);
  });
});
