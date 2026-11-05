import { ModuleBuilder, ModuleManager, ModuleError } from '../src/index.js';
import { createModule, createMockContext } from './helpers.js';

describe('lifecycle', () => {
  it('startup then shutdown completes successfully', async () => {
    const builder = new ModuleBuilder();
    builder.addModule(createModule('a'));

    const graph = builder.build();
    const manager = new ModuleManager(graph, createMockContext());

    const startupResult = await manager.startup();
    expect(startupResult.success).toBe(true);

    const shutdownResult = await manager.shutdown();
    expect(shutdownResult.success).toBe(true);
  });

  it('rejects double startup', async () => {
    const builder = new ModuleBuilder();
    builder.addModule(createModule('a'));

    const graph = builder.build();
    const manager = new ModuleManager(graph, createMockContext());

    await manager.startup();
    await expect(manager.startup()).rejects.toThrow(ModuleError);
  });

  it('rejects shutdown before startup', async () => {
    const builder = new ModuleBuilder();
    builder.addModule(createModule('a'));

    const graph = builder.build();
    const manager = new ModuleManager(graph, createMockContext());

    await expect(manager.shutdown()).rejects.toThrow(ModuleError);
  });
});
