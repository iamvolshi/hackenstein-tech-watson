import { ModuleBuilder } from '../src/index.js';
import { createModule } from './helpers.js';

describe('graph', () => {
  it('produces deterministic topological ordering', () => {
    const builder = new ModuleBuilder();
    builder.addModule(createModule('c', ['a']));
    builder.addModule(createModule('b', ['a']));
    builder.addModule(createModule('a'));

    const graph1 = builder.build();
    const graph2 = builder.build();

    const ids1 = graph1.modules.map((m) => m.descriptor.id);
    const ids2 = graph2.modules.map((m) => m.descriptor.id);

    expect(ids1).toEqual(ids2);
  });

  it('identical builds produce identical graphs', () => {
    function buildGraph() {
      const b = new ModuleBuilder();
      b.addModule(createModule('logging'));
      b.addModule(createModule('config', ['logging']));
      b.addModule(createModule('commands', ['config']));
      return b.build();
    }

    const g1 = buildGraph();
    const g2 = buildGraph();

    expect(g1.modules.map((m) => m.descriptor.id)).toEqual(
      g2.modules.map((m) => m.descriptor.id),
    );
  });
});
