import React, { useState, useEffect, useRef } from 'react';
import { Radio, Pause, Play, Filter, Search, ShieldCheck, Eye, Activity, AlertTriangle } from 'lucide-react';
import { motion, AnimatePresence } from 'motion/react';
import { TelemetryEvent } from '../../types.js';

interface LiveStreamViewProps {
  initialEvents: TelemetryEvent[];
  onInjectAnomaly: (anomalyType: string) => void;
}

export const LiveStreamView: React.FC<LiveStreamViewProps> = ({ initialEvents, onInjectAnomaly }) => {
  const [events, setEvents] = useState<TelemetryEvent[]>(initialEvents);
  const [isPaused, setIsPaused] = useState(false);
  const [selectedCategory, setSelectedCategory] = useState<string>('all');
  const [selectedSeverity, setSelectedSeverity] = useState<string>('all');
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedEvent, setSelectedEvent] = useState<TelemetryEvent | null>(null);
  const [latestEventId, setLatestEventId] = useState<string | null>(null);
  const [eventsPerSec, setEventsPerSec] = useState<number>(0.33);

  // Keep track of recent event arrival times for rate calculation
  const arrivalTimesRef = useRef<number[]>([]);

  // Connect to Real-time SSE Stream
  useEffect(() => {
    const eventSource = new EventSource('/api/v1/events/stream');

    eventSource.onmessage = (e) => {
      try {
        const newEvt: TelemetryEvent = JSON.parse(e.data);
        if (!isPaused) {
          const now = Date.now();
          arrivalTimesRef.current = [...arrivalTimesRef.current.filter((t) => now - t < 10000), now];
          const rate = arrivalTimesRef.current.length / 10;
          setEventsPerSec(Math.max(0.1, Math.round(rate * 100) / 100));

          setLatestEventId(newEvt.event_id);
          setEvents((prev) => [newEvt, ...prev.slice(0, 499)]);
        }
      } catch (err) {
        console.error(err);
      }
    };

    return () => {
      eventSource.close();
    };
  }, [isPaused]);

  // Sync initial events
  useEffect(() => {
    if (!isPaused && events.length === 0) {
      setEvents(initialEvents);
    }
  }, [initialEvents]);

  const filteredEvents = events.filter((evt) => {
    if (selectedCategory !== 'all' && evt.event_category !== selectedCategory) return false;
    if (selectedSeverity !== 'all' && evt.severity !== selectedSeverity) return false;
    if (
      searchTerm &&
      !evt.public_summary.toLowerCase().includes(searchTerm.toLowerCase()) &&
      !evt.event_type.toLowerCase().includes(searchTerm.toLowerCase()) &&
      !evt.event_id.toLowerCase().includes(searchTerm.toLowerCase())
    ) {
      return false;
    }
    return true;
  });

  return (
    <div className="space-y-4 font-mono">
      {/* Top Controls & Evidence Motion Banner */}
      <div className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 space-y-3 relative overflow-hidden">
        {/* Subtle scanline motion bar when streaming */}
        {!isPaused && (
          <div className="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-transparent via-cyan-400 to-transparent animate-pulse" />
        )}

        <div className="flex flex-wrap items-center justify-between gap-4 relative z-10">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2 text-sm font-bold text-white">
              <div className="relative flex items-center justify-center">
                <Radio className={`w-4 h-4 ${isPaused ? 'text-amber-400' : 'text-cyan-400'}`} />
                {!isPaused && (
                  <span className="absolute -inset-1 rounded-full bg-cyan-400/20 animate-ping pointer-events-none" />
                )}
              </div>
              <span className="tracking-wide">LIVE TELEMETRY STREAM</span>
            </div>

            <div className="flex items-center gap-2 text-xs">
              <span className="px-2 py-0.5 rounded bg-slate-950 text-cyan-400 border border-cyan-500/20 font-semibold">
                {filteredEvents.length} Events Logged
              </span>
              <span className="px-2 py-0.5 rounded bg-slate-950 text-slate-400 border border-slate-800 flex items-center gap-1">
                <Activity className="w-3 h-3 text-cyan-400" />
                {isPaused ? 'STATIC' : `${eventsPerSec} ev/s`}
              </span>
            </div>

            <button
              onClick={() => setIsPaused(!isPaused)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-semibold border transition ${
                isPaused
                  ? 'bg-amber-500/10 border-amber-500/30 text-amber-400 hover:bg-amber-500/20 shadow-sm'
                  : 'bg-slate-900 border-slate-700 text-slate-200 hover:bg-slate-800'
              }`}
            >
              {isPaused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
              {isPaused ? 'RESUME EVIDENCE STREAM' : 'PAUSE STREAM UPDATES'}
            </button>
          </div>

          {/* Anomaly Ingestion Controls */}
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-400 font-medium">INJECT ANOMALY:</span>
            <button
              onClick={() => onInjectAnomaly('sequence_gap')}
              className="px-2.5 py-1 rounded bg-amber-500/10 border border-amber-500/30 hover:bg-amber-500/20 text-amber-300 text-xs font-semibold transition"
            >
              Sequence Gap
            </button>
            <button
              onClick={() => onInjectAnomaly('corrupted_chain')}
              className="px-2.5 py-1 rounded bg-rose-500/10 border border-rose-500/30 hover:bg-rose-500/20 text-rose-300 text-xs font-semibold transition"
            >
              Corrupted Chain
            </button>
          </div>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-3 text-xs bg-slate-950 p-3 rounded-lg border border-slate-800">
        <div className="flex items-center gap-2 text-slate-400">
          <Filter className="w-3.5 h-3.5 text-cyan-400" />
          <span>Category:</span>
        </div>
        <select
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          className="bg-slate-900 border border-slate-800 text-slate-200 px-2 py-1 rounded focus:outline-none focus:border-cyan-500/50"
        >
          <option value="all">All Categories</option>
          <option value="runtime">Runtime</option>
          <option value="session">Session</option>
          <option value="turn">Turn</option>
          <option value="state">State</option>
          <option value="policy">Policy</option>
          <option value="command">Command</option>
          <option value="safety">Safety</option>
          <option value="performance">Performance</option>
          <option value="cost">Cost</option>
        </select>

        <div className="flex items-center gap-2 text-slate-400 ml-2">
          <span>Severity:</span>
        </div>
        <select
          value={selectedSeverity}
          onChange={(e) => setSelectedSeverity(e.target.value)}
          className="bg-slate-900 border border-slate-800 text-slate-200 px-2 py-1 rounded focus:outline-none focus:border-cyan-500/50"
        >
          <option value="all">All Severities</option>
          <option value="info">Info</option>
          <option value="notice">Notice</option>
          <option value="warning">Warning</option>
          <option value="error">Error</option>
          <option value="critical">Critical</option>
        </select>

        <div className="flex-1 max-w-xs relative ml-auto">
          <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-2" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search events, summaries..."
            className="w-full bg-slate-900 border border-slate-800 text-slate-200 text-xs pl-8 pr-3 py-1 rounded focus:outline-none focus:border-cyan-500"
          />
        </div>
      </div>

      {/* Live Event Stream Table */}
      <div className="rounded-lg border border-slate-800 bg-slate-900/50 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-slate-300">
            <thead className="bg-slate-950 text-slate-400 border-b border-slate-800 text-[10px] uppercase tracking-widest">
              <tr>
                <th className="py-2.5 px-3">Occurred At</th>
                <th className="py-2.5 px-3">Event ID</th>
                <th className="py-2.5 px-3">Seq #</th>
                <th className="py-2.5 px-3">Category</th>
                <th className="py-2.5 px-3">Type</th>
                <th className="py-2.5 px-3">Public Summary</th>
                <th className="py-2.5 px-3">Integrity</th>
                <th className="py-2.5 px-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              <AnimatePresence initial={false}>
                {filteredEvents.map((evt) => {
                  const isNewest = evt.event_id === latestEventId;
                  const isCorrupted = evt.integrity_status === 'corrupted_chain' || evt.integrity_status === 'sequence_gap';

                  return (
                    <motion.tr
                      key={evt.event_id}
                      initial={{ opacity: 0, y: -10, backgroundColor: isCorrupted ? 'rgba(244, 63, 94, 0.25)' : 'rgba(6, 182, 212, 0.2)' }}
                      animate={{ opacity: 1, y: 0, backgroundColor: 'rgba(0, 0, 0, 0)' }}
                      transition={{ duration: 0.8 }}
                      className={`hover:bg-slate-800/40 transition relative ${
                        isNewest ? 'border-l-2 border-cyan-400' : ''
                      }`}
                    >
                      <td className="py-2 px-3 text-slate-400 text-[11px] whitespace-nowrap font-mono">
                        {new Date(evt.occurred_at).toLocaleTimeString()}
                      </td>
                      <td className="py-2 px-3 text-cyan-400 font-bold whitespace-nowrap font-mono flex items-center gap-1.5">
                        {evt.event_id}
                        {isNewest && (
                          <span className="inline-block w-1.5 h-1.5 rounded-full bg-cyan-400 animate-ping" />
                        )}
                      </td>
                      <td className="py-2 px-3 text-slate-300 whitespace-nowrap font-mono">#{evt.sequence_number}</td>
                      <td className="py-2 px-3">
                        <span className="px-1.5 py-0.5 rounded text-[10px] bg-slate-950 text-slate-300 border border-slate-800 uppercase">
                          {evt.event_category}
                        </span>
                      </td>
                      <td className="py-2 px-3 text-slate-200 font-semibold">{evt.event_type}</td>
                      <td className="py-2 px-3 text-slate-300 max-w-md truncate font-sans">{evt.public_summary}</td>
                      <td className="py-2 px-3 whitespace-nowrap">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase inline-flex items-center gap-1 ${
                            evt.integrity_status === 'verified'
                              ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/30'
                              : 'bg-rose-500/10 text-rose-400 border border-rose-500/30 animate-pulse'
                          }`}
                        >
                          {evt.integrity_status === 'verified' ? (
                            <ShieldCheck className="w-3 h-3 text-cyan-400" />
                          ) : (
                            <AlertTriangle className="w-3 h-3 text-rose-400" />
                          )}
                          {evt.integrity_status}
                        </span>
                      </td>
                      <td className="py-2 px-3 text-right whitespace-nowrap">
                        <button
                          onClick={() => setSelectedEvent(evt)}
                          className="px-2 py-1 rounded bg-slate-900 hover:bg-slate-800 text-slate-200 text-[11px] border border-slate-700 inline-flex items-center gap-1 transition"
                        >
                          <Eye className="w-3 h-3" /> Inspect
                        </button>
                      </td>
                    </motion.tr>
                  );
                })}
              </AnimatePresence>
            </tbody>
          </table>
        </div>
      </div>

      {/* Inspect Event Modal */}
      <AnimatePresence>
        {selectedEvent && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 font-mono"
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0, y: 10 }}
              animate={{ scale: 1, opacity: 1, y: 0 }}
              exit={{ scale: 0.95, opacity: 0, y: 10 }}
              className="bg-slate-900 border border-slate-800 rounded-lg max-w-2xl w-full p-6 space-y-4 shadow-2xl max-h-[90vh] overflow-y-auto"
            >
              <div className="flex justify-between items-center border-b border-slate-800 pb-3">
                <h3 className="text-sm font-bold text-white flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-cyan-400" />
                  Inspect Event Payload ({selectedEvent.event_id})
                </h3>
                <button
                  onClick={() => setSelectedEvent(null)}
                  className="text-slate-400 hover:text-white text-xs"
                >
                  [Close]
                </button>
              </div>

              <div className="space-y-3 text-xs">
                <div className="grid grid-cols-2 gap-2 p-3 bg-slate-950 rounded border border-slate-800">
                  <div>
                    <span className="text-slate-500">Event Type:</span> {selectedEvent.event_type}
                  </div>
                  <div>
                    <span className="text-slate-500">Sequence Number:</span> #{selectedEvent.sequence_number}
                  </div>
                  <div>
                    <span className="text-slate-500">Session ID:</span> {selectedEvent.session_id}
                  </div>
                  <div>
                    <span className="text-slate-500">Integrity Status:</span>{' '}
                    <span
                      className={
                        selectedEvent.integrity_status === 'verified'
                          ? 'text-cyan-400 font-bold'
                          : 'text-rose-400 font-bold'
                      }
                    >
                      {selectedEvent.integrity_status.toUpperCase()}
                    </span>
                  </div>
                </div>

                <div className="p-3 bg-slate-950 rounded border border-slate-800 space-y-1">
                  <div className="text-slate-500">SHA-256 Payload Hash:</div>
                  <div className="text-cyan-400 font-mono text-[11px] break-all">
                    {selectedEvent.integrity.payload_hash}
                  </div>
                  <div className="text-slate-500 mt-2">Chain Link Hash:</div>
                  <div className="text-cyan-400/80 font-mono text-[11px] break-all">
                    {selectedEvent.integrity.chain_hash}
                  </div>
                </div>

                <div className="space-y-1">
                  <span className="text-slate-400 font-semibold">Raw Canonical Payload (JSON)</span>
                  <pre className="p-3 bg-slate-950 rounded border border-slate-800 text-slate-300 text-[11px] overflow-x-auto font-mono">
                    {JSON.stringify(selectedEvent.payload, null, 2)}
                  </pre>
                </div>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

