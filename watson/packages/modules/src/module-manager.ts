import type { Module } from './module.js';
import type { ModuleContext } from './module-context.js';
import type { ModuleGraph } from './module-graph.js';
import type { StartupResult } from './startup-result.js';
import type { ShutdownResult } from './shutdown-result.js';
import type { ModuleId } from './module-id.js';
import {
  ModuleInitializationError,
  ModuleShutdownError,
  AggregateModuleShutdownError,
  ModuleError,
} from './module-errors.js';

enum ManagerState {
  IDLE,
  STARTING,
  RUNNING,
  STOPPING,
  STOPPED,
}

export class ModuleManager {
  private readonly _graph: ModuleGraph;
  private readonly _context: ModuleContext;
  private _state: ManagerState = ManagerState.IDLE;
  private _startOrder: readonly Module[] | null = null;

  constructor(graph: ModuleGraph, context: ModuleContext) {
    this._graph = graph;
    this._context = context;
  }

  get state(): string {
    return ManagerState[this._state];
  }

  async startup(): Promise<StartupResult> {
    if (this._state !== ManagerState.IDLE) {
      throw new ModuleError('ModuleManager has already been started');
    }

    this._state = ManagerState.STARTING;
    const startedModules: Module[] = [];
    const startTime = performance.now();

    try {
      const order = this._graph.modules;
      this._startOrder = order;

      for (const mod of order) {
        await mod.initialize(this._context);
        startedModules.push(mod);
        this._context.logger.debug(`Module initialized: ${mod.descriptor.id}`);
      }

      this._state = ManagerState.RUNNING;
      const startupDuration = performance.now() - startTime;

      return Object.freeze({
        startedModules: Object.freeze(startedModules.map((m) => m.descriptor)),
        startupDuration,
        success: true,
      });
    } catch (err) {
      const cause = err instanceof Error ? err : new Error(String(err));
      const failedModule = this._graph.modules[startedModules.length];
      const moduleId = failedModule?.descriptor.id ?? 'unknown' as ModuleId;

      this._context.logger.error(
        `Module initialization failed: ${moduleId} — ${cause.message}`,
      );

      await this.rollback(startedModules);

      this._state = ManagerState.STOPPED;
      throw new ModuleInitializationError(moduleId, cause);
    }
  }

  async shutdown(): Promise<ShutdownResult> {
    if (this._state !== ManagerState.RUNNING) {
      throw new ModuleError('ModuleManager is not running');
    }

    this._state = ManagerState.STOPPING;
    const shutdownErrors: ModuleShutdownError[] = [];
    const stopTime = performance.now();

    const shutdownOrder = this._startOrder
      ? [...this._startOrder].reverse()
      : [...this._graph.modules].reverse();

    for (const mod of shutdownOrder) {
      try {
        await mod.shutdown(this._context);
        this._context.logger.debug(`Module shutdown: ${mod.descriptor.id}`);
      } catch (err) {
        const cause = err instanceof Error ? err : new Error(String(err));
        this._context.logger.error(
          `Module shutdown failed: ${mod.descriptor.id} — ${cause.message}`,
        );
        shutdownErrors.push(new ModuleShutdownError(mod.descriptor.id, cause));
      }
    }

    this._state = ManagerState.STOPPED;
    const shutdownDuration = performance.now() - stopTime;

    const result: ShutdownResult = Object.freeze({
      stoppedModules: Object.freeze(shutdownOrder.map((m) => m.descriptor)),
      shutdownDuration,
      success: shutdownErrors.length === 0,
    });

    if (shutdownErrors.length > 0) {
      throw new AggregateModuleShutdownError(shutdownErrors);
    }

    return result;
  }

  private async rollback(modules: Module[]): Promise<void> {
    for (const mod of [...modules].reverse()) {
      try {
        await mod.shutdown(this._context);
        this._context.logger.debug(
          `Rollback shutdown: ${mod.descriptor.id}`,
        );
      } catch (err) {
        this._context.logger.warn(
          `Rollback shutdown failed for ${mod.descriptor.id}: ${err instanceof Error ? err.message : String(err)}`,
        );
      }
    }
  }
}
