import type { ModuleDescriptor } from './module-descriptor.js';

export interface StartupResult {
  readonly startedModules: readonly ModuleDescriptor[];
  readonly startupDuration: number;
  readonly success: boolean;
}
