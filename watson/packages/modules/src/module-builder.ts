import type { Module } from './module.js';
import { ModuleGraph } from './module-graph.js';
import { DuplicateModuleError } from './module-errors.js';

export class ModuleBuilder {
  private readonly _modules: Module[] = [];
  private readonly _ids: Set<string> = new Set();

  addModule(module: Module): ModuleBuilder {
    const id = module.descriptor.id;
    if (this._ids.has(id)) {
      throw new DuplicateModuleError(id);
    }
    this._ids.add(id);
    this._modules.push(module);
    return this;
  }

  build(): ModuleGraph {
    return new ModuleGraph([...this._modules]);
  }
}
