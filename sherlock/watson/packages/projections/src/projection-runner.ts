import type { ProjectionDefinition } from './projection-definition.js';
import type { ProjectionResult } from './projection-result.js';
import type { ProjectionSource } from './projection-source.js';
import type { ProjectionRepository } from './projection-repository.js';
import type { ProjectionEngine } from './projection-engine.js';

export class ProjectionRunner {
  private readonly _engine: ProjectionEngine;

  constructor(engine: ProjectionEngine) {
    this._engine = engine;
  }

  async run<TState>(
    definition: ProjectionDefinition<TState>,
    source: ProjectionSource,
    repository: ProjectionRepository,
  ): Promise<ProjectionResult<TState>> {
    const existing = await repository.load<TState>(definition.projectionId);

    if (existing) {
      const result = await this._engine.advance(definition, source, existing);

      await repository.save({
        projectionId: result.projectionId,
        projectionVersion: result.projectionVersion,
        lastSequence: result.endingSequence,
        state: result.state,
      });

      return result;
    }

    return this._rebuild(definition, source, repository);
  }

  async rebuild<TState>(
    definition: ProjectionDefinition<TState>,
    source: ProjectionSource,
    repository: ProjectionRepository,
  ): Promise<ProjectionResult<TState>> {
    return this._rebuild(definition, source, repository);
  }

  private async _rebuild<TState>(
    definition: ProjectionDefinition<TState>,
    source: ProjectionSource,
    repository: ProjectionRepository,
  ): Promise<ProjectionResult<TState>> {
    const result = await this._engine.rebuild(definition, source);

    if (await repository.exists(definition.projectionId)) {
      await repository.delete(definition.projectionId);
    }

    await repository.save({
      projectionId: result.projectionId,
      projectionVersion: result.projectionVersion,
      lastSequence: result.endingSequence,
      state: result.state,
    });

    return result;
  }
}
