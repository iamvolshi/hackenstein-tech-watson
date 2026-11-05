import { ModuleBuilder, ModuleManager } from '../src/index.js';
import { createModule, createMockContext, type ModuleEvent } from './helpers.js';

describe('determinism', () => {
  it('produces identical startup order across runs', async () => {
    const results: string[][] = [];

    for (let i = 0; i < 5; i++) {
      const events: ModuleEvent[] = [];
      const builder = new ModuleBuilder();
      builder.addModule(createModule('z', ['y']));
      builder.addModule(createModule('y', ['x']));
      builder.addModule(createModule('x'));

      const graph = builder.build();
      const manager = new ModuleManager(graph, createMockContext());
      await manager.startup();

      const initIds = events
        .filter((e) => e.phase === 'initialize')
        .map((e) => e.moduleId);
      results.push(initIds);
    }

    for (let i = 1; i < results.length; i++) {
      expect(results[i]).toEqual(results[0]);
    }
  });

  it('produces identical graph ordering across builds', () => {
    function buildGraph() {
      const b = new ModuleBuilder();
      b.addModule(createModule('db', ['config']));
      b.addModule(createModule('config', ['logging']));
      b.addModule(createModule('logging'));
      b.addModule(createModule('cache', ['config']));
      return b.build();
    }

    const orders: string[][] = [];
    for (let i = 0; i < 5; i++) {
      const graph = buildGraph();
      orders.push(graph.modules.map((m) => m.descriptor.id));
    }

    for (let i = 1; i < orders.length; i++) {
      expect(orders[i]).toEqual(orders[0]);
    }
  });
});
