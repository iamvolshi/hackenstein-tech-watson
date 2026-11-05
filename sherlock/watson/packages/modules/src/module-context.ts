import type { Logger } from '@archetron/watson-logging';
import type { ServiceProvider } from '@archetron/watson-container';
import type { Runtime } from '@archetron/watson-runtime';

export interface ModuleContext {
  readonly logger: Logger;
  readonly configuration: Readonly<Record<string, unknown>>;
  readonly serviceProvider: ServiceProvider;
  readonly runtime: Runtime;
}
