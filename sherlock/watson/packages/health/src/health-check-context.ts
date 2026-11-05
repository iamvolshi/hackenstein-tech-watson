import type { Logger } from '@archetron/watson-logging';
import type { Clock } from '@archetron/watson-scheduler';

export interface HealthCheckContext {
  readonly logger: Logger;
  readonly clock: Clock;
  readonly configuration: Readonly<Record<string, unknown>>;
  readonly signal: AbortSignal;
  readonly evaluationId: string;
  readonly startedAt: Date;
}
