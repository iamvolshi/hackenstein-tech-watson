import {
  ModuleBuilder,
  ModuleManager,
  AggregateModuleShutdownError,
} from '../src/index.js';
import { createModule, createMockContext, type ModuleEvent } from './helpers.js';

describe('shutdown', () => {
  it('shuts down modules in reverse startup order', async () => {
    const events: ModuleEvent[] = [];
    const builder = new ModuleBuilder();
    builder.addModule(createModule('a', [], events));
    builder.addModule(createModule('b', ['a'], events));
    builder.addModule(createModule('c', ['b'], events));

    const graph = builder.build();
    const manager = new ModuleManager(graph, createMockContext());
    await manager.startup();

    const shutdownResult = await manager.shutdown();

    expect(shutdownResult.success).toBe(true);

    const shutdownOnly = events.filter((e) => e.phase === 'shutdown');
    const shutdownIds = shutdownOnly.map((e) => e.moduleId);
    expect(shutdownIds).toEqual(['c', 'b', 'a']);
  });

  it('continues shutdown on individual failures and aggregates errors', async () => {
    const builder = new ModuleBuilder();
    builder.addModule(createModule('a', []));
    builder.addModule(createModule('b', ['a'], undefined, false, true));
    builder.addModule(createModule('c', ['b']));

    const graph = builder.build();
    const manager = new ModuleManager(graph, createMockContext());
    await manager.startup();

    await expect(manager.shutdown()).rejects.toThrow(AggregateModuleShutdownError);
  });
});
