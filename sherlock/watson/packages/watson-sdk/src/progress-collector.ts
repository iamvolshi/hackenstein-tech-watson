import type { ProgressEvent, ProgressEventType } from '@archetron/watson-protocol';
import { EVENT_MAP } from './event-map.js';

export class ProgressCollector {
  private readonly _events = new Map<string, ProgressEvent[]>();

  recordFromInternalEvents(
    investigationId: string,
    internalEventTypes: readonly string[],
  ): void {
    const list = this.getOrCreate(investigationId);

    for (const internalType of internalEventTypes) {
      const mapped = EVENT_MAP[internalType];
      if (mapped) {
        for (const progressType of mapped) {
          list.push({
            type: progressType,
            investigationId,
            timestamp: new Date().toISOString(),
          });
        }
      }
    }
  }

  record(investigationId: string, type: ProgressEventType, data?: Record<string, unknown>): void {
    const list = this.getOrCreate(investigationId);
    const event: ProgressEvent = data
      ? { type, investigationId, timestamp: new Date().toISOString(), data: data as Readonly<Record<string, unknown>> }
      : { type, investigationId, timestamp: new Date().toISOString() };
    list.push(event);
  }

  getEvents(investigationId: string): readonly ProgressEvent[] {
    return this._events.get(investigationId) ?? [];
  }

  clear(investigationId: string): void {
    this._events.delete(investigationId);
  }

  private getOrCreate(investigationId: string): ProgressEvent[] {
    let list = this._events.get(investigationId);
    if (!list) {
      list = [];
      this._events.set(investigationId, list);
    }
    return list;
  }
}
