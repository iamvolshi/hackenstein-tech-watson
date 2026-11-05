import type { EventEnvelope } from '@archetron/watson-events';

export interface EventFilter {
  matches(envelope: EventEnvelope<unknown>): boolean;
}

export class AllEventsFilter implements EventFilter {
  matches(_envelope: EventEnvelope<unknown>): boolean {
    return true;
  }
}

export class TypeFilter implements EventFilter {
  private readonly _type: string;

  constructor(type: string) {
    this._type = type;
  }

  matches(envelope: EventEnvelope<unknown>): boolean {
    return envelope.metadata.type === this._type;
  }
}

export class SourceFilter implements EventFilter {
  private readonly _source: string;

  constructor(source: string) {
    this._source = source;
  }

  matches(envelope: EventEnvelope<unknown>): boolean {
    return envelope.metadata.source === this._source;
  }
}
