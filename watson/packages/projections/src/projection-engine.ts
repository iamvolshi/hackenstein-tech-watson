import type { PersistenceRecord } from '@archetron/watson-persistence';
import type { ProjectionDefinition } from './projection-definition.js';
import type { ProjectionPosition } from './projection-position.js';
import type { ProjectionResult } from './projection-result.js';
import type { ProjectionSource } from './projection-source.js';
import type { ProjectionState } from './projection-state.js';
import {
  InvalidProjectionDefinitionError,
  ProjectionSourceError,
  ProjectionApplicationError,
} from './errors.js';

function freezeState<TState>(state: TState): Readonly<TState> {
  if (typeof state === 'object' && state !== null) {
    return Object.freeze({ ...(state as object) }) as Readonly<TState>;
  }
  return state as Readonly<TState>;
}

export class ProjectionEngine {
  async rebuild<TState>(
    definition: ProjectionDefinition<TState>,
    source: ProjectionSource,
  ): Promise<ProjectionResult<TState>> {
    this._validateDefinition(definition);

    let records: readonly PersistenceRecord[];

    try {
      records = await source.loadAll();
    } catch (err) {
      throw new ProjectionSourceError(
        `Failed to load records: ${(err as Error).message}`,
        err,
      );
    }

    this._validateStream(records);

    let state = definition.initial();
    let applied = 0;
    let startingSequence = 0;
    let endingSequence = 0;

    if (records.length > 0) {
      startingSequence = (records[0] as PersistenceRecord).sequence;
    }

    for (let i = 0; i < records.length; i++) {
      const record = records[i] as PersistenceRecord;
      const position: ProjectionPosition = {
        sequence: record.sequence,
        index: i,
        eventId: record.event.metadata.id,
        eventType: record.event.metadata.type,
      };

      let nextState: TState;
      try {
        nextState = await definition.apply(
          freezeState(state),
          record.event,
          position,
        );
      } catch (err) {
        throw new ProjectionApplicationError(
          `Apply failed at sequence ${record.sequence} (${record.event.metadata.id}): ${(err as Error).message}`,
          record.sequence,
          err,
        );
      }

      state = freezeState(nextState) as TState;
      applied++;
      endingSequence = record.sequence;
    }

    return {
      projectionId: definition.projectionId,
      projectionVersion: definition.projectionVersion,
      state: freezeState(state),
      availableEvents: records.length,
      appliedEvents: applied,
      startingSequence,
      endingSequence,
      rebuilt: true,
    };
  }

  async advance<TState>(
    definition: ProjectionDefinition<TState>,
    source: ProjectionSource,
    currentState: ProjectionState<TState>,
  ): Promise<ProjectionResult<TState>> {
    this._validateDefinition(definition);

    let records: readonly PersistenceRecord[];

    try {
      records = await source.loadAll();
    } catch (err) {
      throw new ProjectionSourceError(
        `Failed to load records: ${(err as Error).message}`,
        err,
      );
    }

    this._validateStream(records);

    const pending: PersistenceRecord[] = [];
    for (const record of records) {
      if (record.sequence > currentState.lastSequence) {
        pending.push(record);
      }
    }

    let state = currentState.state as TState;
    let applied = 0;
    let startingSequence = 0;
    let endingSequence = currentState.lastSequence;

    if (pending.length > 0) {
      startingSequence = (pending[0] as PersistenceRecord).sequence;
    }

    for (let i = 0; i < pending.length; i++) {
      const record = pending[i] as PersistenceRecord;
      const position: ProjectionPosition = {
        sequence: record.sequence,
        index: i,
        eventId: record.event.metadata.id,
        eventType: record.event.metadata.type,
      };

      let nextState: TState;
      try {
        nextState = await definition.apply(
          freezeState(state),
          record.event,
          position,
        );
      } catch (err) {
        throw new ProjectionApplicationError(
          `Apply failed at sequence ${record.sequence} (${record.event.metadata.id}): ${(err as Error).message}`,
          record.sequence,
          err,
        );
      }

      state = freezeState(nextState) as TState;
      applied++;
      endingSequence = record.sequence;
    }

    return {
      projectionId: definition.projectionId,
      projectionVersion: definition.projectionVersion,
      state: freezeState(state),
      availableEvents: records.length,
      appliedEvents: applied,
      startingSequence,
      endingSequence,
      rebuilt: false,
    };
  }

  private _validateDefinition<TState>(definition: ProjectionDefinition<TState>): void {
    if (!definition.projectionId || typeof definition.projectionId !== 'string') {
      throw new InvalidProjectionDefinitionError('Projection ID must be a non-empty string');
    }
    if (!Number.isInteger(definition.projectionVersion) || definition.projectionVersion < 1) {
      throw new InvalidProjectionDefinitionError(
        `Projection version must be a positive integer, got ${definition.projectionVersion}`,
      );
    }
  }

  private _validateStream(records: readonly PersistenceRecord[]): void {
    const seenSequences = new Set<number>();
    const seenEventIds = new Set<string>();

    for (let i = 0; i < records.length; i++) {
      const record = records[i] as PersistenceRecord;

      if (!Number.isInteger(record.sequence) || record.sequence < 1) {
        throw new ProjectionSourceError(
          `Invalid sequence number at index ${i}: ${record.sequence}`,
        );
      }

      if (
        !record.event ||
        !record.event.metadata ||
        !record.event.metadata.id ||
        !record.event.metadata.type
      ) {
        throw new ProjectionSourceError(
          `Malformed event at sequence ${record.sequence}`,
        );
      }

      if (seenSequences.has(record.sequence)) {
        throw new ProjectionSourceError(
          `Duplicate sequence ${record.sequence} at index ${i}`,
        );
      }

      if (seenEventIds.has(record.event.metadata.id)) {
        throw new ProjectionSourceError(
          `Duplicate event ID ${record.event.metadata.id} at sequence ${record.sequence}`,
        );
      }

      if (i > 0) {
        const prev = records[i - 1] as PersistenceRecord;
        if (record.sequence <= prev.sequence) {
          throw new ProjectionSourceError(
            `Descending sequence at index ${i}: ${record.sequence} <= ${prev.sequence}`,
          );
        }
        if (record.sequence !== prev.sequence + 1) {
          throw new ProjectionSourceError(
            `Sequence gap at index ${i}: expected ${prev.sequence + 1}, got ${record.sequence}`,
          );
        }
      }

      seenSequences.add(record.sequence);
      seenEventIds.add(record.event.metadata.id);
    }
  }
}
