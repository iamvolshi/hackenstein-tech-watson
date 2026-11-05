import type { Module, ModuleContext, ModuleDescriptor, ModuleId } from '../src/index.js';
import { NoopLogger } from '@archetron/watson-logging';

export interface ModuleEvent {
  moduleId: ModuleId;
  phase: 'initialize' | 'shutdown';
}

export function createModule(
  id: string,
  deps: string[] = [],
  events?: ModuleEvent[],
  failOnInitialize?: boolean,
  failOnShutdown?: boolean,
): Module {
  const moduleId = id as unknown as ModuleId;
  const dependencies = deps.map((d) => d as unknown as ModuleId);

  const descriptor: ModuleDescriptor = {
    id: moduleId,
    name: id,
    version: '1.0.0',
    dependencies,
  };

  return {
    descriptor,
    async initialize(_context: ModuleContext): Promise<void> {
      events?.push({ moduleId, phase: 'initialize' });
      if (failOnInitialize) {
        throw new Error(`Initialize failed: ${id}`);
      }
    },
    async shutdown(_context: ModuleContext): Promise<void> {
      events?.push({ moduleId, phase: 'shutdown' });
      if (failOnShutdown) {
        throw new Error(`Shutdown failed: ${id}`);
      }
    },
  };
}

export function createMockContext(): ModuleContext {
  return {
    logger: new NoopLogger(),
    configuration: {},
    serviceProvider: {
      resolve: () => { throw new Error('not implemented'); },
    },
    runtime: {
      state: 'CONFIGURED' as unknown as undefined,
      context: {
        runtimeId: 'test',
        runtimeVersion: '1.0.0',
        startupTimestamp: Date.now(),
        environment: 'test',
        configuration: {},
      },
      start: async () => { return {} as never; },
      shutdown: async () => {},
    } as never,
  };
}
