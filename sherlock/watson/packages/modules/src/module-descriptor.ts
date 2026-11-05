import type { ModuleId } from './module-id.js';

export interface ModuleDescriptor {
  readonly id: ModuleId;
  readonly name: string;
  readonly version: string;
  readonly dependencies: readonly ModuleId[];
}
