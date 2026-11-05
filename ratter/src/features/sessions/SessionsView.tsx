import React, { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { Layers, Eye, ShieldCheck, Activity, MessageSquare, AlertTriangle, ArrowLeft } from 'lucide-react';
import { Session, TelemetryEvent, AdministrativeCommand, Annotation } from '../../types.js';

interface SessionsViewProps {
  sessions: Session[];
  events: TelemetryEvent[];
  commands: AdministrativeCommand[];
}

export const SessionsView: React.FC<SessionsViewProps> = ({ sessions, events, commands }) => {
  const location = useLocation();
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'timeline' | 'public_state' | 'commands' | 'annotations'>('timeline');
  const [annotations, setAnnotations] = useState<Annotation[]>([]);
  const [newComment, setNewComment] = useState('');

  // Auto-select a session when navigated to via ?sessionId=<id>
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const sid = params.get('sessionId');
    if (sid && sessions.find((s) => s.session_id === sid)) {
      setSelectedSessionId(sid);
    }
  }, [location.search, sessions]);

  const selectedSession = sessions.find((s) => s.session_id === selectedSessionId);
  const sessionEvents = events
    .filter((e) => e.session_id === selectedSessionId)
    .sort((a, b) => a.sequence_number - b.sequence_number);
  const sessionCommands = commands.filter((c) => c.session_id === selectedSessionId);

  const handleAddAnnotation = () => {
    if (!newComment.trim() || !selectedSessionId) return;
    const ann: Annotation = {
      annotation_id: `ann_${Date.now()}`,
      tenant_id: 'tenant_acme_corp',
      session_id: selectedSessionId,
      created_by_user_id: 'usr_operator_01',
      created_by_user_name: 'Alex Vance',
      annotation_type: 'note',
      body: newComment,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      visibility: 'tenant_public',
    };
    setAnnotations([ann, ...annotations]);
    setNewComment('');
  };

  if (selectedSession) {
    return (
      <div className="space-y-6">
        {/* Back Button & Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-4">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSelectedSessionId(null)}
              className="p-1.5 rounded bg-slate-900 hover:bg-slate-800 text-slate-300 transition border border-slate-800"
            >
              <ArrowLeft className="w-4 h-4" />
            </button>
            <div>
              <div className="flex items-center gap-3">
                <h2 className="text-lg font-bold font-mono text-white">{selectedSession.session_id}</h2>
                <span className="px-2 py-0.5 rounded text-xs font-mono font-bold uppercase bg-blue-500/10 text-blue-400 border border-blue-500/30">
                  {selectedSession.status}
                </span>
                <span
                  className={`px-2 py-0.5 rounded text-xs font-mono font-bold uppercase ${
                    selectedSession.integrity_status === 'verified'
                      ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/30'
                      : 'bg-rose-500/10 text-rose-400 border border-rose-500/30'
                  }`}
                >
                  Integrity: {selectedSession.integrity_status}
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-1 font-mono">
                External Session Ref: {selectedSession.external_session_id} | Scenario: {selectedSession.scenario_reference}
              </p>
            </div>
          </div>
        </div>

        {/* Tab Selector */}
        <div className="flex border-b border-slate-800 gap-4 text-xs font-mono">
          {(['timeline', 'public_state', 'commands', 'annotations'] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`pb-2.5 px-1 font-semibold uppercase tracking-wider transition border-b-2 ${
                activeTab === tab
                  ? 'border-cyan-400 text-cyan-400'
                  : 'border-transparent text-slate-400 hover:text-slate-200'
              }`}
            >
              {tab.replace('_', ' ')}
            </button>
          ))}
        </div>

        {/* Tab 1: Timeline */}
        {activeTab === 'timeline' && (
          <div className="space-y-4">
            <div className="text-xs font-mono text-slate-400">
              Chronological event timeline ({sessionEvents.length} events) with cryptographic chain linkage.
            </div>

            <div className="relative border-l-2 border-slate-800 ml-4 pl-6 space-y-6">
              {sessionEvents.map((evt) => (
                <div key={evt.event_id} className="relative group">
                  {/* Timeline Dot */}
                  <span
                    className={`absolute -left-[31px] top-1.5 w-3 h-3 rounded-full border ${
                      evt.integrity_status === 'verified'
                        ? 'bg-cyan-400 border-cyan-300'
                        : 'bg-rose-500 border-rose-400 animate-ping'
                    }`}
                  />

                  <div className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 space-y-2">
                    <div className="flex justify-between items-center text-xs font-mono">
                      <div className="flex items-center gap-2">
                        <span className="text-cyan-400 font-bold">#{evt.sequence_number}</span>
                        <span className="text-white font-semibold">{evt.event_type}</span>
                        <span className="px-1.5 py-0.5 text-[10px] rounded bg-slate-950 text-slate-400 border border-slate-800">
                          {evt.event_category}
                        </span>
                      </div>
                      <span className="text-slate-500 text-[11px]">{new Date(evt.occurred_at).toLocaleString()}</span>
                    </div>

                    <p className="text-xs text-slate-300 font-sans">{evt.public_summary}</p>

                    {evt.public_explanation && (
                      <div className="p-2 rounded bg-slate-950 text-xs font-mono text-slate-400 border border-slate-800">
                        <span className="text-cyan-400 font-semibold">Public Explanation:</span>{' '}
                        {evt.public_explanation} ({evt.reason_code})
                      </div>
                    )}

                    {evt.previous_public_value && (
                      <div className="text-xs font-mono text-slate-400">
                        State Transition:{' '}
                        <span className="text-rose-400">{evt.previous_public_value}</span> ►{' '}
                        <span className="text-cyan-400 font-bold">{evt.new_public_value}</span>
                      </div>
                    )}

                    <div className="pt-2 border-t border-slate-800/60 flex justify-between text-[11px] font-mono text-slate-500">
                      <span>Payload Hash: {evt.integrity.payload_hash.substring(0, 24)}...</span>
                      <span>Chain Hash: {evt.integrity.chain_hash.substring(0, 24)}...</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tab 2: Public State */}
        {activeTab === 'public_state' && (
          <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4 font-mono text-xs">
            <h3 className="font-semibold text-white">Explicit Runtime Reported Public Values</h3>
            <p className="text-slate-400 font-sans">
              RATTER displays only public state values explicitly reported by the runtime. RATTER does not infer missing values.
            </p>

            <div className="space-y-3">
              {sessionEvents
                .filter((e) => e.new_public_value)
                .map((e) => (
                  <div key={e.event_id} className="p-3 bg-slate-950 rounded border border-slate-800 space-y-1">
                    <div className="flex justify-between">
                      <span className="text-slate-400">Public Value:</span>
                      <span className="text-cyan-400 font-bold">{e.new_public_value}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Reason Code:</span>
                      <span className="text-slate-200">{e.reason_code || 'N/A'}</span>
                    </div>
                    <div className="flex justify-between text-[11px] text-slate-500">
                      <span>Source Event: {e.event_id}</span>
                      <span>{new Date(e.occurred_at).toLocaleTimeString()}</span>
                    </div>
                  </div>
                ))}
            </div>
          </div>
        )}

        {/* Tab 3: Commands */}
        {activeTab === 'commands' && (
          <div className="space-y-3 font-mono text-xs">
            {sessionCommands.map((cmd) => (
              <div key={cmd.command_id} className="p-4 bg-slate-900/50 rounded-lg border border-slate-800 space-y-2">
                <div className="flex justify-between items-center">
                  <span className="font-bold text-white">{cmd.command_type}</span>
                  <span className="px-2 py-0.5 rounded text-[10px] uppercase font-bold bg-blue-500/10 text-blue-400 border border-blue-500/30">
                    {cmd.status}
                  </span>
                </div>
                <div className="text-slate-400">Justification: {cmd.justification}</div>
                <div className="text-slate-500 text-[11px]">Requested by: {cmd.requested_by_user_name}</div>
                {cmd.result_summary && (
                  <div className="p-2 bg-slate-950 rounded border border-slate-800 text-cyan-400">
                    Outcome: {cmd.result_summary}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Tab 4: Annotations */}
        {activeTab === 'annotations' && (
          <div className="space-y-4 font-mono text-xs">
            <div className="p-4 bg-slate-900/50 rounded-lg border border-slate-800 space-y-3">
              <span className="font-semibold text-white">Add Operator Annotation</span>
              <textarea
                value={newComment}
                onChange={(e) => setNewComment(e.target.value)}
                placeholder="Enter operator observation or compliance note..."
                className="w-full p-2 bg-slate-950 rounded border border-slate-800 text-slate-200 focus:outline-none"
                rows={3}
              />
              <button
                onClick={handleAddAnnotation}
                className="px-3 py-1.5 rounded bg-cyan-500 text-slate-950 font-bold hover:bg-cyan-400 transition"
              >
                Post Annotation
              </button>
            </div>

            <div className="space-y-2">
              {annotations.map((ann) => (
                <div key={ann.annotation_id} className="p-3 bg-slate-900/50 rounded border border-slate-800 space-y-1">
                  <div className="flex justify-between text-slate-400">
                    <span className="text-cyan-400 font-semibold">{ann.created_by_user_name}</span>
                    <span className="text-[11px]">{new Date(ann.created_at).toLocaleString()}</span>
                  </div>
                  <p className="text-slate-200 font-sans">{ann.body}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-bold font-mono text-white flex items-center gap-2">
          <Layers className="w-5 h-5 text-cyan-400" />
          Session Timeline & Evidence Inspector
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Review individual sessions, turn sequences, public state transitions, and cryptographic verification logs.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {sessions.map((s) => (
          <div
            key={s.session_id}
            onClick={() => setSelectedSessionId(s.session_id)}
            className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 hover:border-slate-700 cursor-pointer transition space-y-4 group"
          >
            <div className="flex justify-between items-start">
              <div>
                <h3 className="font-mono text-sm font-bold text-white group-hover:text-cyan-400 transition">
                  {s.session_id}
                </h3>
                <span className="text-xs text-slate-500 font-mono">Ref: {s.external_session_id}</span>
              </div>
              <span
                className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold uppercase ${
                  s.status === 'completed'
                    ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/30'
                    : s.status === 'paused'
                    ? 'bg-amber-500/10 text-amber-400 border border-amber-500/30'
                    : 'bg-blue-500/10 text-blue-400 border border-blue-500/30'
                }`}
              >
                {s.status}
              </span>
            </div>

            <div className="space-y-1 text-xs font-mono text-slate-400 bg-slate-950 p-3 rounded border border-slate-800">
              <div>Scenario: {s.scenario_reference || 'N/A'}</div>
              <div>Events Count: {s.event_count}</div>
              <div>
                Integrity Status:{' '}
                <span className={s.integrity_status === 'verified' ? 'text-cyan-400' : 'text-rose-400 font-bold'}>
                  {s.integrity_status.toUpperCase()}
                </span>
              </div>
            </div>

            <div className="flex justify-between items-center text-xs font-mono text-cyan-400 font-semibold group-hover:underline">
              <span>Inspect Timeline</span>
              <Eye className="w-4 h-4" />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
