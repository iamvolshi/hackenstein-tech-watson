import {
  CommandDispatcher,
  CommandRegistry,
  CommandMiddleware,
  CommandEnvelope,
  CommandContext,
  NoopLogger,
  type CommandClock,
  type ServiceProvider,
} from '../src/index.js';

class TestClock implements CommandClock {
  private _now = 1000;
  now(): number { return this._now; }
}

const mockServiceProvider: ServiceProvider = {
  resolve: () => { throw new Error('not implemented'); },
};

function createDispatcher(middlewares?: CommandMiddleware[]): { registry: CommandRegistry; dispatcher: CommandDispatcher } {
  const clock = new TestClock();
  const registry = new CommandRegistry();
  const dispatcher = new CommandDispatcher({
    registry,
    clock,
    logger: new NoopLogger(),
    configuration: {},
    serviceProvider: mockServiceProvider,
    middlewares,
  });
  return { registry, dispatcher };
}

describe('middleware', () => {
  it('executes middleware in registration order', async () => {
    const order: string[] = [];

    const { registry, dispatcher } = createDispatcher([
      {
        invoke(_envelope: CommandEnvelope<unknown>, _context: CommandContext, next: () => Promise<unknown>) {
          order.push('A');
          return next();
        },
      },
      {
        invoke(_envelope: CommandEnvelope<unknown>, _context: CommandContext, next: () => Promise<unknown>) {
          order.push('B');
          return next();
        },
      },
    ]);

    registry.register<string, string>('test', {
      async handle(command) {
        order.push('handler');
        return command.payload;
      },
    });

    await dispatcher.dispatch({ type: 'test', payload: 'x' });
    expect(order).toEqual(['A', 'B', 'handler']);
  });

  it('stops pipeline when middleware throws', async () => {
    const { registry, dispatcher } = createDispatcher([
      {
        async invoke() {
          throw new Error('middleware rejection');
        },
      },
    ]);

    let handlerExecuted = false;

    registry.register<string, string>('test', {
      async handle(command) {
        handlerExecuted = true;
        return command.payload;
      },
    });

    await expect(dispatcher.dispatch({ type: 'test', payload: 'x' })).rejects.toThrow();
    expect(handlerExecuted).toBe(false);
  });

  it('allows middleware to inspect and continue', async () => {
    const inspected: string[] = [];

    const { registry, dispatcher } = createDispatcher([
      {
        invoke(envelope: CommandEnvelope<unknown>, _context: CommandContext, next: () => Promise<unknown>) {
          inspected.push(envelope.command.type);
          return next();
        },
      },
    ]);

    registry.register<string, string>('test', {
      async handle(command) { return command.payload; },
    });

    await dispatcher.dispatch({ type: 'test', payload: 'val' });
    expect(inspected).toEqual(['test']);
  });

  it('short-circuits when middleware does not call next', async () => {
    const { registry, dispatcher } = createDispatcher([
      {
        async invoke() {
          return 'short-circuit';
        },
      },
    ]);

    let handlerExecuted = false;

    registry.register<string, string>('test', {
      async handle(command) {
        handlerExecuted = true;
        return command.payload;
      },
    });

    const result = await dispatcher.dispatch({ type: 'test', payload: 'x' });
    expect(handlerExecuted).toBe(false);
    expect(result.value).toBe('short-circuit');
  });
});
