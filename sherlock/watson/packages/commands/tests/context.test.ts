import {
  CommandDispatcher,
  CommandRegistry,
  CommandContext,
  NoopLogger,
  type CommandClock,
  type ServiceProvider,
} from '../src/index.js';

class TestClock implements CommandClock {
  private _now = 5000;
  now(): number { return this._now; }
}

const mockServiceProvider: ServiceProvider = {
  resolve: <T>() => ({} as T),
};

describe('context', () => {
  it('provides the command id to the handler', async () => {
    const clock = new TestClock();
    const registry = new CommandRegistry();
    let receivedId: string | undefined;

    const dispatcher = new CommandDispatcher({
      registry,
      clock,
      logger: new NoopLogger(),
      configuration: {},
      serviceProvider: mockServiceProvider,
    });

    registry.register<string, string>('test', {
      async handle(_command, context: CommandContext) {
        receivedId = context.commandId;
        return 'ok';
      },
    });

    await dispatcher.dispatch({ type: 'test', payload: 'x' });
    expect(receivedId).toBeDefined();
    expect(typeof receivedId).toBe('string');
  });

  it('provides the correlation id to the handler', async () => {
    const clock = new TestClock();
    const registry = new CommandRegistry();
    let receivedCorrelationId: string | undefined;

    const dispatcher = new CommandDispatcher({
      registry,
      clock,
      logger: new NoopLogger(),
      configuration: {},
      serviceProvider: mockServiceProvider,
    });

    registry.register<string, string>('test', {
      async handle(_command, context: CommandContext) {
        receivedCorrelationId = context.correlationId;
        return 'ok';
      },
    });

    await dispatcher.dispatch({ type: 'test', payload: 'x' }, { correlationId: 'my-correlation' });
    expect(receivedCorrelationId).toBe('my-correlation');
  });

  it('provides the logger to the handler', async () => {
    const clock = new TestClock();
    const registry = new CommandRegistry();
    let receivedLogger: unknown;

    const dispatcher = new CommandDispatcher({
      registry,
      clock,
      logger: new NoopLogger(),
      configuration: {},
      serviceProvider: mockServiceProvider,
    });

    registry.register<string, string>('test', {
      async handle(_command, context: CommandContext) {
        receivedLogger = context.logger;
        return 'ok';
      },
    });

    await dispatcher.dispatch({ type: 'test', payload: 'x' });
    expect(receivedLogger).toBeInstanceOf(NoopLogger);
  });

  it('provides configuration to the handler', async () => {
    const clock = new TestClock();
    const registry = new CommandRegistry();
    let receivedConfig: unknown;

    const dispatcher = new CommandDispatcher({
      registry,
      clock,
      logger: new NoopLogger(),
      configuration: { dbUrl: 'localhost', port: 5432 },
      serviceProvider: mockServiceProvider,
    });

    registry.register<string, string>('test', {
      async handle(_command, context: CommandContext) {
        receivedConfig = context.configuration;
        return 'ok';
      },
    });

    await dispatcher.dispatch({ type: 'test', payload: 'x' });
    expect(receivedConfig).toEqual({ dbUrl: 'localhost', port: 5432 });
  });

  it('provides service provider to the handler', async () => {
    const clock = new TestClock();
    const registry = new CommandRegistry();
    let receivedSp: unknown;

    const dispatcher = new CommandDispatcher({
      registry,
      clock,
      logger: new NoopLogger(),
      configuration: {},
      serviceProvider: mockServiceProvider,
    });

    registry.register<string, string>('test', {
      async handle(_command, context: CommandContext) {
        receivedSp = context.serviceProvider;
        return 'ok';
      },
    });

    await dispatcher.dispatch({ type: 'test', payload: 'x' });
    expect(receivedSp).toBe(mockServiceProvider);
  });
});
