import type { Module } from './module.js';
import type { ModuleId } from './module-id.js';
import { MissingModuleDependencyError, ModuleDependencyCycleError } from './module-errors.js';

export class ModuleGraph {
  private readonly _modules: Map<ModuleId, Module>;
  private readonly _order: readonly Module[];

  constructor(modules: Module[]) {
    this._modules = new Map();

    for (const mod of modules) {
      this._modules.set(mod.descriptor.id, mod);
    }

    this.validateDependencies();
    this._order = this.topologicalSort();
  }

  get modules(): readonly Module[] {
    return this._order;
  }

  get allModules(): readonly Module[] {
    return [...this._modules.values()];
  }

  hasModule(id: ModuleId): boolean {
    return this._modules.has(id);
  }

  getModule(id: ModuleId): Module | undefined {
    return this._modules.get(id);
  }

  private validateDependencies(): void {
    for (const mod of this._modules.values()) {
      for (const depId of mod.descriptor.dependencies) {
        if (!this._modules.has(depId)) {
          throw new MissingModuleDependencyError(mod.descriptor.id, depId);
        }
      }
    }
  }

  private topologicalSort(): Module[] {
    const inDegree = new Map<ModuleId, number>();
    const adjacency = new Map<ModuleId, ModuleId[]>();

    for (const mod of this._modules.values()) {
      inDegree.set(mod.descriptor.id, 0);
      adjacency.set(mod.descriptor.id, []);
    }

    for (const mod of this._modules.values()) {
      for (const depId of mod.descriptor.dependencies) {
        const deps = adjacency.get(depId);
        if (deps) {
          deps.push(mod.descriptor.id);
        }
        inDegree.set(mod.descriptor.id, (inDegree.get(mod.descriptor.id) ?? 0) + 1);
      }
    }

    const queue: Module[] = [];

    for (const mod of this._modules.values()) {
      if ((inDegree.get(mod.descriptor.id) ?? 0) === 0) {
        queue.push(mod);
      }
    }

    const result: Module[] = [];

    while (queue.length > 0) {
      const mod = queue.shift() as Module;
      result.push(mod);

      for (const neighborId of adjacency.get(mod.descriptor.id) ?? []) {
        const currentDegree = (inDegree.get(neighborId) ?? 1) - 1;
        inDegree.set(neighborId, currentDegree);
        if (currentDegree === 0) {
          const neighbor = this._modules.get(neighborId);
          if (neighbor) {
            queue.push(neighbor);
          }
        }
      }
    }

    if (result.length !== this._modules.size) {
      throw new ModuleDependencyCycleError();
    }

    return result;
  }
}
