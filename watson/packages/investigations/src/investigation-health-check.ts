import type { HealthCheck, HealthCheckContext, HealthCheckResult } from '@archetron/watson-health';
import { healthy, unhealthy } from '@archetron/watson-health';
import type { InvestigationProjection } from './investigation-projection.js';

export class InvestigationHealthCheck implements HealthCheck {
  readonly id = 'investigation.projection';
  readonly name = 'Investigation Projection';
  private readonly _projection: InvestigationProjection;

  constructor(projection: InvestigationProjection) {
    this._projection = projection;
  }

  async execute(_context: HealthCheckContext): Promise<HealthCheckResult> {
    const all = this._projection.getAll();
    const count = this._projection.count;

    if (all.length !== count) {
      return unhealthy(this.id, 'Investigation projection internal state is inconsistent');
    }

    return healthy(this.id, `Investigation projection is available (${count} investigations)`);
  }
}
