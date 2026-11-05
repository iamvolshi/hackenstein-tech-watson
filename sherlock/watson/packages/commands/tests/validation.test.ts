import {
  CommandDispatcher,
  CommandRegistry,
  Command,
  CommandValidationError,
  CommandValidator,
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

function createDispatcher(): { registry: CommandRegistry; dispatcher: CommandDispatcher } {
  const clock = new TestClock();
  const registry = new CommandRegistry();
  const dispatcher = new CommandDispatcher({
    registry,
    clock,
    logger: new NoopLogger(),
    configuration: {},
    serviceProvider: mockServiceProvider,
  });
  return { registry, dispatcher };
}

describe('validation', () => {
  it('succeeds when validation passes', async () => {
    const { registry, dispatcher } = createDispatcher();
    let handlerExecuted = false;

    const validator: CommandValidator<{ name: string }> = {
      validate(payload) {
        if (!payload.name) throw new CommandValidationError('test', 'name is required');
      },
    };

    registry.register<{ name: string }, string>('test', {
      async handle(command) {
        handlerExecuted = true;
        return command.payload.name;
      },
    }, validator);

    const command: Command<{ name: string }> = { type: 'test', payload: { name: 'Alice' } };
    const result = await dispatcher.dispatch(command);

    expect(handlerExecuted).toBe(true);
    expect(result.value).toBe('Alice');
  });

  it('fails when validation throws', async () => {
    const { registry, dispatcher } = createDispatcher();
    let handlerExecuted = false;

    const validator: CommandValidator<{ name: string }> = {
      validate(payload) {
        if (!payload.name) throw new CommandValidationError('test', 'name is required');
      },
    };

    registry.register<{ name: string }, string>('test', {
      async handle(command) {
        handlerExecuted = true;
        return command.payload.name;
      },
    }, validator);

    const command: Command<{ name: string }> = { type: 'test', payload: { name: '' } };
    await expect(dispatcher.dispatch(command)).rejects.toThrow(CommandValidationError);
    expect(handlerExecuted).toBe(false);
  });

  it('handler never executes when validation fails', async () => {
    const { registry, dispatcher } = createDispatcher();
    let handlerExecuted = false;

    const validator: CommandValidator<unknown> = {
      validate() {
        throw new CommandValidationError('test', 'always fails');
      },
    };

    registry.register<unknown, unknown>('test', {
      async handle() {
        handlerExecuted = true;
        return 'ok';
      },
    }, validator);

    await expect(dispatcher.dispatch({ type: 'test', payload: {} })).rejects.toThrow(CommandValidationError);
    expect(handlerExecuted).toBe(false);
  });

  it('works without a validator', async () => {
    const { registry, dispatcher } = createDispatcher();

    registry.register<string, string>('no-validation', {
      async handle(command) { return command.payload; },
    });

    const result = await dispatcher.dispatch({ type: 'no-validation', payload: 'ok' });
    expect(result.value).toBe('ok');
  });
});
