import React, { useState } from 'react';
import { GitCompare, ShieldAlert, ArrowRight, CheckCircle2, AlertCircle } from 'lucide-react';
import { Session, ComparisonResult } from '../../types.js';

interface RunComparisonsViewProps {
  sessions: Session[];
}

export const RunComparisonsView: React.FC<RunComparisonsViewProps> = ({ sessions }) => {
  const [baselineSessionId, setBaselineSessionId] = useState(sessions[0]?.session_id || '');
  const [targetSessionId, setTargetSessionId] = useState(sessions[1]?.session_id || '');
  const [comparison, setComparison] = useState<ComparisonResult | null>(null);
  const [isComparing, setIsComparing] = useState(false);

  const handleRunComparison = async () => {
    if (!baselineSessionId || !targetSessionId) return;
    setIsComparing(true);
    try {
      const res = await fetch('/api/v1/comparisons', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          baseline_session_id: baselineSessionId,
          target_session_id: targetSessionId,
        }),
      });
      const data = await res.json();
      setComparison(data);
    } catch (err) {
      console.error(err);
    } finally {
      setIsComparing(false);
    }
  };

  return (
    <div className="space-y-6 font-mono">
      <div>
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <GitCompare className="w-5 h-5 text-cyan-400" />
          Side-by-Side Session Run Differential Engine
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Compare two runtime executions under identical scenario references to observe state, category, and performance deviations.
        </p>
      </div>

      {/* Guardrail Banner */}
      <div className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 text-xs text-slate-300 space-y-1">
        <div className="text-cyan-400 font-bold uppercase flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-cyan-400" />
          Non-Speculative Differential Principle
        </div>
        <p className="text-slate-400 font-sans">
          RATTER identifies observable telemetry and state differences between sessions. RATTER never speculates about hidden internal algorithm causes unless an explicit runtime explanation event is present in the record.
        </p>
      </div>

      {/* Selector Box */}
      <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4 text-xs">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-1">
            <label className="text-slate-400 font-semibold">Baseline Session (Left)</label>
            <select
              value={baselineSessionId}
              onChange={(e) => setBaselineSessionId(e.target.value)}
              className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none"
            >
              {sessions.map((s) => (
                <option key={s.session_id} value={s.session_id}>
                  {s.session_id} ({s.scenario_reference || 'No scenario'})
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <label className="text-slate-400 font-semibold">Comparison Target Session (Right)</label>
            <select
              value={targetSessionId}
              onChange={(e) => setTargetSessionId(e.target.value)}
              className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none"
            >
              {sessions.map((s) => (
                <option key={s.session_id} value={s.session_id}>
                  {s.session_id} ({s.scenario_reference || 'No scenario'})
                </option>
              ))}
            </select>
          </div>
        </div>

        <button
          onClick={handleRunComparison}
          disabled={isComparing || !baselineSessionId || !targetSessionId}
          className="px-4 py-2 rounded bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold transition flex items-center gap-2"
        >
          <GitCompare className="w-4 h-4" />
          Compute Run Differential
        </button>
      </div>

      {/* Comparison Results Output */}
      {comparison && (
        <div className="space-y-6">
          {/* Summary Delta Banner */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            <div className="p-4 rounded bg-slate-900/50 border border-slate-800">
              <span className="text-slate-500">Events Differential:</span>
              <div className="text-lg font-bold text-white mt-1">
                {comparison.summary_metrics.total_events_diff > 0 ? '+' : ''}
                {comparison.summary_metrics.total_events_diff} Events
              </div>
            </div>
            <div className="p-4 rounded bg-slate-900/50 border border-slate-800">
              <span className="text-slate-500">Latency Delta:</span>
              <div className="text-lg font-bold text-amber-400 mt-1">
                +{comparison.summary_metrics.latency_diff_ms} ms
              </div>
            </div>
            <div className="p-4 rounded bg-slate-900/50 border border-slate-800">
              <span className="text-slate-500">Cost Delta:</span>
              <div className="text-lg font-bold text-cyan-400 mt-1">
                +{comparison.summary_metrics.cost_diff_percentage}%
              </div>
            </div>
          </div>

          {/* Turn Sequence Alignment Table */}
          <div className="rounded-lg border border-slate-800 bg-slate-900/50 overflow-hidden text-xs">
            <div className="p-3 bg-slate-950 border-b border-slate-800 font-bold text-white">
              Aligned Turn-by-Turn State Matrix
            </div>
            <table className="w-full text-left text-slate-300">
              <thead className="bg-slate-950 text-slate-400 border-b border-slate-800 text-[10px] uppercase tracking-widest">
                <tr>
                  <th className="py-2.5 px-3">Turn #</th>
                  <th className="py-2.5 px-3">Baseline State (Left)</th>
                  <th className="py-2.5 px-3">Target State (Right)</th>
                  <th className="py-2.5 px-3">Alignment Outcome</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {comparison.aligned_turns.map((t) => (
                  <tr key={t.turn_sequence} className="hover:bg-slate-800/40">
                    <td className="py-2.5 px-3 font-bold text-cyan-400">Turn #{t.turn_sequence}</td>
                    <td className="py-2.5 px-3 text-slate-200">{t.baseline_public_state}</td>
                    <td className="py-2.5 px-3 text-slate-200">{t.target_public_state}</td>
                    <td className="py-2.5 px-3">
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                          t.match_status === 'same'
                            ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/30'
                            : 'bg-amber-500/10 text-amber-400 border border-amber-500/30'
                        }`}
                      >
                        {t.match_status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
