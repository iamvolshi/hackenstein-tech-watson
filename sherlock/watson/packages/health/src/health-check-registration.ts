import type { HealthCheck } from './health-check.js';
import type { HealthCheckType } from './health-check-type.js';

export interface HealthCheckRegistration {
  readonly check: HealthCheck;
  readonly types: readonly HealthCheckType[];
  readonly priority: number;
  readonly registrationOrder: number;
  readonly timeoutMs?: number;
  readonly critical: boolean;
  readonly tags: readonly string[];
}
