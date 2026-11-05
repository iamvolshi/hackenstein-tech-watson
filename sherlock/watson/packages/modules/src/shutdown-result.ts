import type { ModuleDescriptor } from './module-descriptor.js';

export interface ShutdownResult {
  readonly stoppedModules: readonly ModuleDescriptor[];
  readonly shutdownDuration: number;
  readonly success: boolean;
}
