import type { ModuleDescriptor } from './module-descriptor.js';
import type { ModuleContext } from './module-context.js';

export interface Module {
  readonly descriptor: ModuleDescriptor;

  initialize(context: ModuleContext): Promise<void>;
  shutdown(context: ModuleContext): Promise<void>;
}
