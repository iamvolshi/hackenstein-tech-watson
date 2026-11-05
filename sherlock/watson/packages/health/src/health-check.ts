import type { HealthCheckContext } from './health-check-context.js';
import type { HealthCheckResult } from './health-check-result.js';

export interface HealthCheck {
  readonly id: string;
  readonly name: string;

  execute(context: HealthCheckContext): Promise<HealthCheckResult>;
}
