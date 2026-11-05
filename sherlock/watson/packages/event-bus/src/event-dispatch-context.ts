import type { Logger } from '@archetron/watson-logging';
import type { ServiceProvider } from '@archetron/watson-container';

export interface EventDispatchContext {
  readonly logger: Logger;
  readonly serviceProvider: ServiceProvider;
  readonly publishTime: number;
  readonly dispatchId: string;
}
