import {
  ModuleBuilder,
  ModuleManager,
  ModuleInitializationError,
} from '../src/index.js';
import { createModule, createMockContext, type ModuleEvent } from './helpers.js';

describe('startup', () => {
  it('initializes modules in correct dependency order', async () => {
    const events: ModuleEvent[] = [];
    const builder = new ModuleBuilder();
    builder.addModule(createModule('logging', [], events));
    builder.addModule(createModule('config', ['logging'], events));
    builder.addModule(createModule('app', ['config'], events));

    const graph = builder.build();
    const manager = new ModuleManager(graph, createMockContext());
    const result = await manager.startup();

    expect(result.success).toBe(true);
    expect(result.startedModules.length).toBe(3);
    expect(events.map((e) => e.moduleId)).toEqual([
      'logging',
      'config',
      'app',
    ]);
  });

  it('initializes each module exactly once', async () => {
    const events: ModuleEvent[] = [];
    const builder = new ModuleBuilder();
    builder.addModule(createModule('a', [], events));
    builder.addModule(createModule('b', ['a'], events));

    const graph = builder.build();
    const manager = new ModuleManager(graph, createMockContext());
    await manager.startup();

    const initEvents = events.filter((e) => e.phase === 'initialize');
    expect(initEvents).toHaveLength(2);
  });

  it('rolls back on initialization failure', async () => {
    const events: ModuleEvent[] = [];
    const builder = new ModuleBuilder();
    builder.addModule(createModule('a', [], events));
    builder.addModule(createModule('b', ['a'], events, true));

    const graph = builder.build();
    const manager = new ModuleManager(graph, createMockContext());

    await expect(manager.startup()).rejects.toThrow(ModuleInitializationError);

    const initEvents = events.filter((e) => e.phase === 'initialize');
    const shutdownEvents = events.filter((e) => e.phase === 'shutdown');

    expect(initEvents.length).toBeGreaterThanOrEqual(1);
    expect(shutdownEvents.length).toBeGreaterThanOrEqual(1);
  });
});
