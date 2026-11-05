import type { Logger } from '@archetron/watson-logging';
import type { ServiceProvider } from '@archetron/watson-container';

export interface CommandContext {
  readonly commandId: string;
  readonly correlationId: string;
  readonly logger: Logger;
  readonly configuration: Readonly<Record<string, unknown>>;
  readonly serviceProvider: ServiceProvider;
}
