import React, { useState, useEffect, useRef } from 'react';

interface StoredEvent {
  eventId: string;
  runtimeId: string;
  eventType: string;
  eventVersion: number;
  schemaVersion: number;
  occurredAt: string;
  publishedAt: string;
  receivedAt: string;
  persistedAt: string;
  correlationId: string;
  causationId: string | null;
  orderingScope: string;
  orderingKey: string;
  sequence: number;
  payloadHash: string;
  signatureKeyId: string;
  verification: {
    authenticated: boolean;
    hashValid: boolean;
    signatureValid: boolean;
    schemaValid: boolean;
    sequenceStatus: string;
  };
  event: any;
}

interface TelemetryMetrics {
  totalEvents: number;
  recent24hCount: number;
  eventsByType: Record<string, number>;
  activeRuntimes: number;
  integrityWarnings: number;
  alerts: Array<{
    eventType: string;
    runtimeId: string;
    count: number;
    lastOccurred: string;
  }>;
}

export const TelemetryView: React.FC = () => {
  const [events, setEvents] = useState<StoredEvent[]>([]);
  const [metrics, setMetrics] = useState<TelemetryMetrics | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<StoredEvent | null>(null);
  const [filterType, setFilterType] = useState<string>('');
  const [filterRuntime, setFilterRuntime] = useState<string>('');
  const eventSourceRef = useRef<EventSource | null>(null);

  const fetchEvents = async () => {
    try {
      const params = new URLSearchParams();
      if (filterType) params.set('eventType', filterType);
      if (filterRuntime) params.set('runtimeId', filterRuntime);
      params.set('limit', '100');

      const res = await fetch(`/api/v1/telemetry/events?${params}`);
      if (res.ok) setEvents(await res.json());
    } catch (err) {
      console.error('Failed to fetch telemetry events:', err);
    }
  };

  const fetchMetrics = async () => {
    try {
      const res = await fetch('/api/v1/telemetry/overview');
      if (res.ok) setMetrics(await res.json());
    } catch (err) {
      console.error('Failed to fetch telemetry metrics:', err);
    }
  };

  useEffect(() => {
    fetchEvents();
    fetchMetrics();
  }, [filterType, filterRuntime]);

  useEffect(() => {
    const es = new EventSource('/api/v1/telemetry/stream');
    eventSourceRef.current = es;

    es.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'telemetry_event' && data.event) {
          setEvents((prev) => [data.event, ...prev].slice(0, 200));
        }
      } catch {
        // ignore parse errors
      }
    };

    return () => {
      es.close();
    };
  }, []);

  const uniqueTypes = [...new Set(events.map((e) => e.eventType))].sort();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-bold text-white font-mono">SHERLOCK Telemetry</h2>
        <div className="flex gap-2 text-xs">
          <button onClick={fetchEvents} className="px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 transition">
            Refresh
          </button>
        </div>
      </div>

      {metrics && (
        <div className="grid grid-cols-5 gap-3">
          <div className="bg-slate-900 border border-slate-800 rounded p-3">
            <div className="text-[10px] text-slate-500 uppercase tracking-wider font-mono">Total Events</div>
            <div className="text-2xl font-bold text-cyan-400 font-mono mt-1">{metrics.totalEvents}</div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded p-3">
            <div className="text-[10px] text-slate-500 uppercase tracking-wider font-mono">Last 24h</div>
            <div className="text-2xl font-bold text-white font-mono mt-1">{metrics.recent24hCount}</div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded p-3">
            <div className="text-[10px] text-slate-500 uppercase tracking-wider font-mono">Active Runtimes</div>
            <div className="text-2xl font-bold text-white font-mono mt-1">{metrics.activeRuntimes}</div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded p-3">
            <div className="text-[10px] text-slate-500 uppercase tracking-wider font-mono">Integrity Warnings</div>
            <div className="text-2xl font-bold text-amber-400 font-mono mt-1">{metrics.integrityWarnings}</div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded p-3">
            <div className="text-[10px] text-slate-500 uppercase tracking-wider font-mono">Event Types</div>
            <div className="text-2xl font-bold text-emerald-400 font-mono mt-1">{Object.keys(metrics.eventsByType).length}</div>
          </div>
        </div>
      )}

      <div className="flex gap-3 items-center">
        <select
          value={filterType}
          onChange={(e) => setFilterType(e.target.value)}
          className="bg-slate-900 border border-slate-800 rounded px-3 py-1.5 text-xs text-slate-300 font-mono"
        >
          <option value="">All Types</option>
          {uniqueTypes.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
        <input
          type="text"
          placeholder="Filter by runtime ID..."
          value={filterRuntime}
          onChange={(e) => setFilterRuntime(e.target.value)}
          className="bg-slate-900 border border-slate-800 rounded px-3 py-1.5 text-xs text-slate-300 font-mono w-64"
        />
      </div>

      <div className="bg-slate-950 border border-slate-800 rounded overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs font-mono">
            <thead>
              <tr className="bg-slate-900 text-slate-400 uppercase tracking-wider">
                <th className="text-left p-3">Time</th>
                <th className="text-left p-3">Type</th>
                <th className="text-left p-3">Runtime</th>
                <th className="text-left p-3">Correlation</th>
                <th className="text-left p-3">Sequence</th>
                <th className="text-left p-3">Status</th>
                <th className="text-left p-3">Signature</th>
                <th className="text-left p-3">Actions</th>
              </tr>
            </thead>
            <tbody>
              {events.slice(0, 100).map((evt) => (
                <tr
                  key={evt.eventId}
                  className="border-t border-slate-800/50 hover:bg-slate-900/50 transition cursor-pointer"
                  onClick={() => setSelectedEvent(evt)}
                >
                  <td className="p-3 text-slate-400">{new Date(evt.receivedAt).toLocaleTimeString()}</td>
                  <td className="p-3">
                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                      evt.eventType.includes('failed') || evt.eventType === 'access.denied'
                        ? 'bg-rose-500/20 text-rose-400'
                        : evt.eventType.includes('started')
                        ? 'bg-cyan-500/20 text-cyan-400'
                        : evt.eventType.includes('completed')
                        ? 'bg-emerald-500/20 text-emerald-400'
                        : 'bg-slate-800 text-slate-300'
                    }`}>
                      {evt.eventType}
                    </span>
                  </td>
                  <td className="p-3 text-slate-300">{evt.runtimeId}</td>
                  <td className="p-3 text-slate-400">{evt.correlationId?.slice(0, 24)}</td>
                  <td className="p-3 text-slate-400">
                    {evt.orderingScope}/{evt.sequence}
                  </td>
                  <td className="p-3">
                    <span className={`inline-block w-2 h-2 rounded-full ${
                      evt.verification.sequenceStatus === 'in_order' || evt.verification.sequenceStatus === 'first'
                        ? 'bg-emerald-400'
                        : evt.verification.sequenceStatus === 'gap'
                        ? 'bg-amber-400'
                        : evt.verification.sequenceStatus === 'conflict'
                        ? 'bg-rose-400'
                        : 'bg-slate-500'
                    }`} />
                    <span className="ml-1.5 text-[10px] text-slate-400">{evt.verification.sequenceStatus}</span>
                  </td>
                  <td className="p-3">
                    <span className={`text-[10px] ${evt.verification.signatureValid ? 'text-emerald-400' : 'text-slate-500'}`}>
                      {evt.verification.signatureValid ? 'Valid' : 'N/A'}
                    </span>
                  </td>
                  <td className="p-3">
                    <button
                      onClick={(e) => { e.stopPropagation(); setSelectedEvent(evt); }}
                      className="text-[10px] text-cyan-400 hover:text-cyan-300"
                    >
                      Detail
                    </button>
                  </td>
                </tr>
              ))}
              {events.length === 0 && (
                <tr>
                  <td colSpan={8} className="p-6 text-center text-slate-500 text-xs">
                    No telemetry events received yet. Start SHERLOCK with telemetry enabled.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {selectedEvent && (
        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-800 rounded-lg max-w-3xl w-full p-6 space-y-4 shadow-2xl max-h-[80vh] overflow-y-auto">
            <div className="flex justify-between items-center border-b border-slate-800 pb-3">
              <h3 className="text-sm font-bold text-white font-mono">Event Detail</h3>
              <button
                onClick={() => setSelectedEvent(null)}
                className="text-slate-400 hover:text-white text-xs"
              >
                [Close]
              </button>
            </div>

            <div className="grid grid-cols-2 gap-4 text-xs font-mono">
              <div>
                <span className="text-slate-500">Event ID:</span>
                <span className="text-white ml-2">{selectedEvent.eventId}</span>
              </div>
              <div>
                <span className="text-slate-500">Type:</span>
                <span className="text-cyan-400 ml-2">{selectedEvent.eventType}</span>
              </div>
              <div>
                <span className="text-slate-500">Runtime:</span>
                <span className="text-white ml-2">{selectedEvent.runtimeId}</span>
              </div>
              <div>
                <span className="text-slate-500">Correlation:</span>
                <span className="text-white ml-2">{selectedEvent.correlationId}</span>
              </div>
              <div>
                <span className="text-slate-500">Causation:</span>
                <span className="text-white ml-2">{selectedEvent.causationId || 'None'}</span>
              </div>
              <div>
                <span className="text-slate-500">Sequence:</span>
                <span className="text-white ml-2">{selectedEvent.orderingScope}/{selectedEvent.sequence}</span>
              </div>
              <div>
                <span className="text-slate-500">Occurred:</span>
                <span className="text-white ml-2">{new Date(selectedEvent.occurredAt).toISOString()}</span>
              </div>
              <div>
                <span className="text-slate-500">Received:</span>
                <span className="text-white ml-2">{new Date(selectedEvent.receivedAt).toISOString()}</span>
              </div>
              <div>
                <span className="text-slate-500">Hash:</span>
                <span className="text-slate-400 ml-2 text-[10px]">{selectedEvent.payloadHash.slice(0, 40)}...</span>
              </div>
              <div>
                <span className="text-slate-500">Key ID:</span>
                <span className="text-white ml-2">{selectedEvent.signatureKeyId}</span>
              </div>
            </div>

            <div className="border-t border-slate-800 pt-3">
              <h4 className="text-xs font-bold text-slate-400 mb-2 font-mono">Verification</h4>
              <div className="grid grid-cols-5 gap-2 text-xs font-mono">
                <div className={`p-2 rounded ${selectedEvent.verification.authenticated ? 'bg-emerald-500/10 text-emerald-400' : 'bg-rose-500/10 text-rose-400'}`}>
                  Auth: {selectedEvent.verification.authenticated ? 'Pass' : 'Fail'}
                </div>
                <div className={`p-2 rounded ${selectedEvent.verification.hashValid ? 'bg-emerald-500/10 text-emerald-400' : 'bg-rose-500/10 text-rose-400'}`}>
                  Hash: {selectedEvent.verification.hashValid ? 'Pass' : 'Fail'}
                </div>
                <div className={`p-2 rounded ${selectedEvent.verification.signatureValid ? 'bg-emerald-500/10 text-emerald-400' : 'bg-slate-800 text-slate-400'}`}>
                  Sig: {selectedEvent.verification.signatureValid ? 'Pass' : 'N/A'}
                </div>
                <div className={`p-2 rounded ${selectedEvent.verification.schemaValid ? 'bg-emerald-500/10 text-emerald-400' : 'bg-rose-500/10 text-rose-400'}`}>
                  Schema: {selectedEvent.verification.schemaValid ? 'Pass' : 'Fail'}
                </div>
                <div className={`p-2 rounded ${
                  selectedEvent.verification.sequenceStatus === 'in_order' || selectedEvent.verification.sequenceStatus === 'first'
                    ? 'bg-emerald-500/10 text-emerald-400'
                    : selectedEvent.verification.sequenceStatus === 'gap'
                    ? 'bg-amber-500/10 text-amber-400'
                    : 'bg-rose-500/10 text-rose-400'
                }`}>
                  Seq: {selectedEvent.verification.sequenceStatus}
                </div>
              </div>
            </div>

            <div className="border-t border-slate-800 pt-3">
              <h4 className="text-xs font-bold text-slate-400 mb-2 font-mono">Payload</h4>
              <pre className="bg-slate-950 rounded p-3 text-[11px] text-slate-300 overflow-x-auto max-h-48 font-mono">
                {JSON.stringify(selectedEvent.event?.payload || {}, null, 2)}
              </pre>
            </div>

            <div className="border-t border-slate-800 pt-3">
              <h4 className="text-xs font-bold text-slate-400 mb-2 font-mono">Producer</h4>
              <pre className="bg-slate-950 rounded p-3 text-[11px] text-slate-300 overflow-x-auto font-mono">
                {JSON.stringify(selectedEvent.event?.producer || {}, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      )}

      {metrics && metrics.alerts.length > 0 && (
        <div className="bg-slate-900 border border-slate-800 rounded p-4">
          <h3 className="text-xs font-bold text-slate-400 mb-3 font-mono uppercase tracking-wider">Alert Summary</h3>
          <div className="space-y-2">
            {metrics.alerts.map((alert, i) => (
              <div key={i} className="flex items-center justify-between text-xs font-mono bg-slate-950 rounded p-2">
                <span className="text-rose-400">{alert.eventType}</span>
                <span className="text-slate-400">{alert.runtimeId}</span>
                <span className="text-white">{alert.count} occurrence{alert.count !== 1 ? 's' : ''}</span>
                <span className="text-slate-500 text-[10px]">{new Date(alert.lastOccurred).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
