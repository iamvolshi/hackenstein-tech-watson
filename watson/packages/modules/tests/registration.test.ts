import { ModuleBuilder, DuplicateModuleError } from '../src/index.js';
import { createModule } from './helpers.js';

describe('registration', () => {
  it('adds a module', () => {
    const builder = new ModuleBuilder();
    const mod = createModule('logging');
    builder.addModule(mod);
    const graph = builder.build();
    expect(graph.hasModule('logging' as never)).toBe(true);
  });

  it('rejects duplicate module IDs', () => {
    const builder = new ModuleBuilder();
    const mod = createModule('logging');
    builder.addModule(mod);
    expect(() => builder.addModule(mod)).toThrow(DuplicateModuleError);
  });
});
