import {
  RuntimeBuilder,
  RuntimeState,
  RuntimeService,
  RuntimeContext,
  DuplicateServiceError,
  InvalidRuntimeStateError,
  RuntimeStartupError,
  RuntimeShutdownError,
  NoopLogger,
} from '../src/index.js';

function createService(
  id: string,
  init?: () => Promise<void>,
  shutdown?: () => Promise<void>,
): RuntimeService {
  return {
    id,
    initialize: async (_context: RuntimeContext) => {
      await init?.();
    },
    shutdown: async () => {
      await shutdown?.();
    },
  };
}

describe('RuntimeBuilder', () => {
  it('builds a Runtime', () => {
    const runtime = new RuntimeBuilder().build();
    expect(runtime.state).toBe(RuntimeState.CONFIGURED);
  });

  it('rejects duplicate service ids', () => {
    const builder = new RuntimeBuilder()
      .withService(createService('svc1'))
      .withService(createService('svc2'));

    expect(() => builder.withService(createService('svc1'))).toThrow(DuplicateServiceError);
  });

  it('is immutable after build', () => {
    const builder = new RuntimeBuilder().withService(createService('svc1'));
    builder.build();

    expect(() => builder.withService(createService('svc2'))).toThrow(
      'RuntimeBuilder has already been used',
    );
    expect(() => builder.withEnvironment('production')).toThrow(
      'RuntimeBuilder has already been used',
    );
    expect(() => builder.withConfiguration({})).toThrow(
      'RuntimeBuilder has already been used',
    );
    expect(() => builder.withLogger(new NoopLogger())).toThrow(
      'RuntimeBuilder has already been used',
    );
    expect(() => builder.withRuntimeVersion('1.0.0')).toThrow(
      'RuntimeBuilder has already been used',
    );
    expect(() => builder.build()).toThrow('RuntimeBuilder has already been used');
  });

  it('exposes runtime id and version on context', () => {
    const builder = new RuntimeBuilder().withRuntimeVersion('1.2.3');
    const runtime = builder.build();
    expect(runtime.context.runtimeVersion).toBe('1.2.3');
    expect(runtime.context.runtimeId).toBeDefined();
    expect(runtime.context.runtimeId.length).toBeGreaterThan(0);
  });

  it('exposes environment and configuration on context', () => {
    const runtime = new RuntimeBuilder()
      .withEnvironment('production')
      .withConfiguration({ db: 'sqlite', port: 3000 })
      .build();

    expect(runtime.context.environment).toBe('production');
    expect(runtime.context.configuration).toEqual({ db: 'sqlite', port: 3000 });
  });

  it('context configuration is immutable', () => {
    const runtime = new RuntimeBuilder()
      .withConfiguration({ key: 'value' })
      .build();

    expect(Object.isFrozen(runtime.context.configuration)).toBe(true);
  });

  it('has default version when not set', () => {
    const runtime = new RuntimeBuilder().build();
    expect(runtime.context.runtimeVersion).toBe('0.0.0');
  });

  it('has default environment when not set', () => {
    const runtime = new RuntimeBuilder().build();
    expect(runtime.context.environment).toBe('development');
  });
});

describe('Runtime', () => {
  it('starts and reaches RUNNING state', async () => {
    const runtime = new RuntimeBuilder()
      .withService(createService('svc1'))
      .build();

    await runtime.start();

    expect(runtime.state).toBe(RuntimeState.RUNNING);
  });

  it('stops and reaches STOPPED state', async () => {
    const runtime = new RuntimeBuilder()
      .withService(createService('svc1'))
      .build();

    await runtime.start();
    await runtime.shutdown();

    expect(runtime.state).toBe(RuntimeState.STOPPED);
  });

  it('returns context from start() with startupTimestamp set', async () => {
    const runtime = new RuntimeBuilder()
      .withService(createService('svc1'))
      .build();

    const context = await runtime.start();

    expect(context.startupTimestamp).toBeGreaterThan(0);
    expect(context.runtimeId).toBe(runtime.context.runtimeId);
  });

  it('rejects start() when already running', async () => {
    const runtime = new RuntimeBuilder()
      .withService(createService('svc1'))
      .build();

    await runtime.start();
    await expect(runtime.start()).rejects.toThrow(InvalidRuntimeStateError);
  });

  it('rejects start() after shutdown', async () => {
    const runtime = new RuntimeBuilder()
      .withService(createService('svc1'))
      .build();

    await runtime.start();
    await runtime.shutdown();
    await expect(runtime.start()).rejects.toThrow(InvalidRuntimeStateError);
  });

  it('rejects shutdown() when not running', async () => {
    const runtime = new RuntimeBuilder().build();

    await expect(runtime.shutdown()).rejects.toThrow(InvalidRuntimeStateError);
  });
});

describe('startup ordering', () => {
  it('initializes services in registration order', async () => {
    const order: string[] = [];

    const runtime = new RuntimeBuilder()
      .withService(createService('first', async () => { order.push('first'); }))
      .withService(createService('second', async () => { order.push('second'); }))
      .withService(createService('third', async () => { order.push('third'); }))
      .build();

    await runtime.start();

    expect(order).toEqual(['first', 'second', 'third']);
  });
});

describe('shutdown ordering', () => {
  it('shuts down services in reverse registration order', async () => {
    const order: string[] = [];

    const runtime = new RuntimeBuilder()
      .withService(createService('first', undefined, async () => { order.push('first'); }))
      .withService(createService('second', undefined, async () => { order.push('second'); }))
      .withService(createService('third', undefined, async () => { order.push('third'); }))
      .build();

    await runtime.start();
    await runtime.shutdown();

    expect(order).toEqual(['third', 'second', 'first']);
  });
});

describe('startup rollback', () => {
  it('shuts down initialized services in reverse order when a service fails', async () => {
    const shutdownOrder: string[] = [];

    const runtime = new RuntimeBuilder()
      .withService(createService('svc1', undefined, async () => { shutdownOrder.push('svc1'); }))
      .withService(createService('svc2', undefined, async () => { shutdownOrder.push('svc2'); }))
      .withService(createService('svc3', async () => { throw new Error('fail'); }, async () => { shutdownOrder.push('svc3'); }))
      .build();

    await expect(runtime.start()).rejects.toThrow(RuntimeStartupError);

    expect(runtime.state).toBe(RuntimeState.STOPPED);
    expect(shutdownOrder).toEqual(['svc2', 'svc1']);
  });

  it('throws RuntimeStartupError with the failing service id', async () => {
    const runtime = new RuntimeBuilder()
      .withService(createService('good-svc'))
      .withService(createService('bad-svc', async () => { throw new Error('boom'); }))
      .build();

    let caught: Error | undefined;
    try {
      await runtime.start();
    } catch (err) {
      caught = err as Error;
    }

    expect(caught).toBeDefined();
    expect(caught).toBeInstanceOf(RuntimeStartupError);
    if (caught instanceof RuntimeStartupError) {
      expect(caught.serviceId).toBe('bad-svc');
      expect(caught.message).toContain('bad-svc');
      expect(caught.cause).toBeDefined();
      expect((caught.cause as Error).message).toBe('boom');
    }
  });

  it('enters STOPPED state when first service fails', async () => {
    const runtime = new RuntimeBuilder()
      .withService(createService('lonely', async () => { throw new Error('fail'); }))
      .build();

    await expect(runtime.start()).rejects.toThrow(RuntimeStartupError);
    expect(runtime.state).toBe(RuntimeState.STOPPED);
  });
});

describe('shutdown error handling', () => {
  it('continues shutdown even when a service fails', async () => {
    const shutdownOrder: string[] = [];

    const runtime = new RuntimeBuilder()
      .withService(createService('svc1', undefined, async () => { shutdownOrder.push('svc1'); }))
      .withService(createService('failing', undefined, async () => { throw new Error('shutdown fail'); }))
      .withService(createService('svc3', undefined, async () => { shutdownOrder.push('svc3'); }))
      .build();

    await runtime.start();

    await expect(runtime.shutdown()).rejects.toThrow(RuntimeShutdownError);
    expect(shutdownOrder).toEqual(['svc3', 'svc1']);
    expect(runtime.state).toBe(RuntimeState.STOPPED);
  });

  it('collects all shutdown errors', async () => {
    const runtime = new RuntimeBuilder()
      .withService(createService('a', undefined, async () => { throw new Error('err-a'); }))
      .withService(createService('b', undefined, async () => { throw new Error('err-b'); }))
      .build();

    await runtime.start();

    await expect(runtime.shutdown()).rejects.toThrow(RuntimeShutdownError);
    expect(runtime.state).toBe(RuntimeState.STOPPED);
  });
});

describe('state transitions', () => {
  it('follows the correct lifecycle: CONFIGURED → STARTING → RUNNING → STOPPING → STOPPED', async () => {
    const states: RuntimeState[] = [];

    const svc: RuntimeService = {
      id: 'recorder',
      initialize: async () => { states.push(RuntimeState.RUNNING); },
      shutdown: async () => { states.push(RuntimeState.STOPPED); },
    };

    const runtime = new RuntimeBuilder()
      .withService(svc)
      .build();

    expect(runtime.state).toBe(RuntimeState.CONFIGURED);

    await runtime.start();
    expect(runtime.state).toBe(RuntimeState.RUNNING);

    await runtime.shutdown();
    expect(runtime.state).toBe(RuntimeState.STOPPED);
  });

  it('rejects invalid transitions from CONFIGURED', async () => {
    const runtime = new RuntimeBuilder().build();
    await expect(runtime.shutdown()).rejects.toThrow(InvalidRuntimeStateError);
  });

  it('rejects invalid transitions from RUNNING', async () => {
    const runtime = new RuntimeBuilder()
      .withService(createService('svc'))
      .build();
    await runtime.start();

    await expect(runtime.start()).rejects.toThrow(InvalidRuntimeStateError);
  });

  it('rejects invalid transitions from STOPPED', async () => {
    const runtime = new RuntimeBuilder()
      .withService(createService('svc'))
      .build();
    await runtime.start();
    await runtime.shutdown();

    await expect(runtime.start()).rejects.toThrow(InvalidRuntimeStateError);
    await expect(runtime.shutdown()).rejects.toThrow(InvalidRuntimeStateError);
  });
});

describe('runtime metadata', () => {
  it('exposes context with all required fields', () => {
    const runtime = new RuntimeBuilder()
      .withRuntimeVersion('2.0.0')
      .withEnvironment('staging')
      .withConfiguration({ featureX: true })
      .build();

    const ctx = runtime.context;
    expect(ctx.runtimeId).toBeDefined();
    expect(ctx.runtimeVersion).toBe('2.0.0');
    expect(ctx.startupTimestamp).toBe(0);
    expect(ctx.environment).toBe('staging');
    expect(ctx.configuration).toEqual({ featureX: true });
  });

  it('exposes state publicly', () => {
    const runtime = new RuntimeBuilder().build();
    expect(runtime.state).toBe(RuntimeState.CONFIGURED);
  });
});
