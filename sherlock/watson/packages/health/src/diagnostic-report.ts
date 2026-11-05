import type { HealthSnapshot } from './health-snapshot.js';
import type { HealthCheckType } from './health-check-type.js';
import type { HealthCheckResult } from './health-check-result.js';

export interface DiagnosticComponent {
  readonly checkId: string;
  readonly name: string;
  readonly types: readonly HealthCheckType[];
  readonly critical: boolean;
  readonly tags: readonly string[];
  readonly result: HealthCheckResult;
}

export interface DiagnosticReport {
  readonly snapshot: HealthSnapshot;
  readonly generatedAt: Date;
  readonly components: readonly DiagnosticComponent[];
}
