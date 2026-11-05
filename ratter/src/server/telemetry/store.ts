import { StoredEvent, TelemetryEnvelope, CausalNode, CausalEdge, RuntimeKey } from '../../types.js';

export class TelemetryStore {
  events: StoredEvent[] = [];
  runtimeKeys: RuntimeKey[] = [];
  causalNodes: CausalNode[] = [];
  causalEdges: CausalEdge[] = [];

  addEvent(event: StoredEvent): void {
    this.events.push(event);
  }

  findEvent(runtimeId: string, eventId: string): StoredEvent | undefined {
    return this.events.find((e) => e.runtimeId === runtimeId && e.eventId === eventId);
  }

  getEventsByRuntime(runtimeId: string): StoredEvent[] {
    return this.events.filter((e) => e.runtimeId === runtimeId);
  }

  getEventsByType(eventType: string): StoredEvent[] {
    return this.events.filter((e) => e.eventType === eventType);
  }

  getEventsByCorrelation(correlationId: string): StoredEvent[] {
    return this.events.filter((e) => e.correlationId === correlationId);
  }

  addRuntimeKey(key: RuntimeKey): void {
    this.runtimeKeys.push(key);
  }

  getActiveKey(runtimeId: string, keyId: string): RuntimeKey | undefined {
    return this.runtimeKeys.find(
      (k) => k.runtime_id === runtimeId && k.key_id === keyId && k.status === 'active'
    );
  }

  getKeysByRuntime(runtimeId: string): RuntimeKey[] {
    return this.runtimeKeys.filter((k) => k.runtime_id === runtimeId);
  }

  addCausalNode(node: CausalNode): void {
    this.causalNodes.push(node);
  }

  addCausalEdge(edge: CausalEdge): void {
    this.causalEdges.push(edge);
  }

  getRecentEvents(limit: number = 200): StoredEvent[] {
    return [...this.events].reverse().slice(0, limit);
  }

  getOverviewMetrics() {
    const now = Date.now();
    const recent24h = this.events.filter((e) => now - new Date(e.receivedAt).getTime() < 86400000);

    const typeCounts: Record<string, number> = {};
    for (const e of recent24h) {
      typeCounts[e.eventType] = (typeCounts[e.eventType] || 0) + 1;
    }

    return {
      totalEvents: this.events.length,
      recent24hCount: recent24h.length,
      eventsByType: typeCounts,
      activeRuntimes: new Set(this.events.map((e) => e.runtimeId)).size,
      integrityWarnings: this.events.filter((e) => e.verification.sequenceStatus === 'gap' || e.verification.sequenceStatus === 'conflict').length,
    };
  }

  getAlertsFromEvents() {
    const alerts: Array<{
      eventType: string;
      runtimeId: string;
      count: number;
      lastOccurred: string;
    }> = [];

    const alertableTypes = [
      'ingestion.failed', 'reconstruction.failed', 'investigation.failed', 'export.failed',
      'job.timed_out', 'job.retry_scheduled', 'integrity.warning', 'access.denied',
    ];

    for (const type of alertableTypes) {
      const matching = this.events.filter((e) => e.eventType === type);
      if (matching.length > 0) {
        alerts.push({
          eventType: type,
          runtimeId: matching[0].runtimeId,
          count: matching.length,
          lastOccurred: matching[matching.length - 1].receivedAt,
        });
      }
    }

    return alerts;
  }
}

export const telemetryStore = new TelemetryStore();
