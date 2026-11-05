import {
  ModuleBuilder,
  MissingModuleDependencyError,
  ModuleDependencyCycleError,
} from '../src/index.js';
import { createModule } from './helpers.js';

describe('dependencies', () => {
  it('builds a valid dependency graph', () => {
    const builder = new ModuleBuilder();
    builder.addModule(createModule('logging'));
    builder.addModule(createModule('config', ['logging']));
    builder.addModule(createModule('persistence', ['config']));

    const graph = builder.build();
    const ids = graph.modules.map((m) => m.descriptor.id);
    expect(ids.indexOf('logging' as never)).toBeLessThan(
      ids.indexOf('config' as never),
    );
    expect(ids.indexOf('config' as never)).toBeLessThan(
      ids.indexOf('persistence' as never),
    );
  });

  it('throws MissingModuleDependencyError when dependency is missing', () => {
    const builder = new ModuleBuilder();
    builder.addModule(createModule('config', ['database']));

    expect(() => builder.build()).toThrow(MissingModuleDependencyError);
  });

  it('throws ModuleDependencyCycleError on circular dependency', () => {
    const builder = new ModuleBuilder();
    builder.addModule(createModule('a', ['c']));
    builder.addModule(createModule('b', ['a']));
    builder.addModule(createModule('c', ['b']));

    expect(() => builder.build()).toThrow(ModuleDependencyCycleError);
  });

  it('supports multiple root modules', () => {
    const builder = new ModuleBuilder();
    builder.addModule(createModule('logging'));
    builder.addModule(createModule('config'));
    builder.addModule(createModule('app', ['logging', 'config']));

    const graph = builder.build();
    expect(graph.modules.length).toBe(3);
  });
});
