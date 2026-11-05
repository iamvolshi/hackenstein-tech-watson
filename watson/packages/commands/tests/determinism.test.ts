import {
  CommandDispatcher,
  CommandRegistry,
  CommandHandler,
  CommandMiddleware,
  CommandEnvelope,
  CommandContext,
  NoopLogger,
  type CommandClock,
  type ServiceProvider,
  type Command,
  type CommandResult,
} from '../src/index.js';

class TestClock implements CommandClock {
  private _now = 1000;
  now(): number { return this._now; }
  advance(ms: number): void { this._now += ms; }
}

const mockServiceProvider: ServiceProvider = {
  resolve: <T>() => ({} as T),
};

async function runScenario(): Promise<CommandResult<unknown>[]> {
  const clock = new TestClock();
  const registry = new CommandRegistry();
  const results: CommandResult<unknown>[] = [];

  const middlewareA: CommandMiddleware = {
    invoke(_envelope: CommandEnvelope<unknown>, _context: CommandContext, next: () => Promise<unknown>) {
      return next();
    },
  };

  const middlewareB: CommandMiddleware = {
    invoke(_envelope: CommandEnvelope<unknown>, _context: CommandContext, next: () => Promise<unknown>) {
      return next();
    },
  };

  const dispatcher = new CommandDispatcher({
    registry,
    clock,
    logger: new NoopLogger(),
    configuration: { env: 'test' },
    serviceProvider: mockServiceProvider,
    middlewares: [middlewareA, middlewareB],
  });

  const handler1: CommandHandler<string, string> = {
    async handle(command) { return `H1:${command.payload}`; },
  };

  const handler2: CommandHandler<number, number> = {
    async handle(command) { return command.payload * 2; },
  };

  registry.register('cmd1', handler1);
  registry.register('cmd2', handler2);

  const command1: Command<string> = { type: 'cmd1', payload: 'alpha' };
  const command2: Command<number> = { type: 'cmd2', payload: 21 };
  const command3: Command<string> = { type: 'cmd1', payload: 'beta' };

  results.push(await dispatcher.dispatch(command1));
  clock.advance(10);
  results.push(await dispatcher.dispatch(command2));
  clock.advance(10);
  results.push(await dispatcher.dispatch(command3));

  return results;
}

describe('determinism', () => {
  it('produces identical results across repeated runs', async () => {
    const run1 = await runScenario();
    const run2 = await runScenario();
    const run3 = await runScenario();

    expect(run1).toEqual(run2);
    expect(run2).toEqual(run3);
  });

  it('middleware order is consistent', async () => {
    const clock = new TestClock();
    const registry = new CommandRegistry();
    const orderLog: string[] = [];

    const middlewareA: CommandMiddleware = {
      invoke(_envelope: CommandEnvelope<unknown>, _context: CommandContext, next: () => Promise<unknown>) {
        orderLog.push('A');
        return next();
      },
    };

    const middlewareB: CommandMiddleware = {
      invoke(_envelope: CommandEnvelope<unknown>, _context: CommandContext, next: () => Promise<unknown>) {
        orderLog.push('B');
        return next();
      },
    };

    const dispatcher = new CommandDispatcher({
      registry,
      clock,
      logger: new NoopLogger(),
      configuration: {},
      serviceProvider: mockServiceProvider,
      middlewares: [middlewareA, middlewareB],
    });

    registry.register<string, string>('test', {
      async handle(command) { orderLog.push('handler'); return command.payload; },
    });

    await dispatcher.dispatch({ type: 'test', payload: 'x' });
    expect(orderLog).toEqual(['A', 'B', 'handler']);
  });

  it('handler execution order is deterministic', async () => {
    const clock = new TestClock();
    const registry = new CommandRegistry();
    const execOrder: string[] = [];

    const dispatcher = new CommandDispatcher({
      registry,
      clock,
      logger: new NoopLogger(),
      configuration: {},
      serviceProvider: mockServiceProvider,
    });

    registry.register<string, string>('first', {
      async handle(command) { execOrder.push('first'); return command.payload; },
    });

    registry.register<string, string>('second', {
      async handle(command) { execOrder.push('second'); return command.payload; },
    });

    await dispatcher.dispatch({ type: 'first', payload: 'a' });
    await dispatcher.dispatch({ type: 'second', payload: 'b' });
    await dispatcher.dispatch({ type: 'first', payload: 'c' });

    expect(execOrder).toEqual(['first', 'second', 'first']);
  });
});
