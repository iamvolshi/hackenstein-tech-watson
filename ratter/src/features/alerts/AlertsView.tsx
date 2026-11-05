import React from 'react';
import { AlertTriangle, ShieldAlert, CheckCircle2, Eye, UserCheck } from 'lucide-react';
import { Alert } from '../../types.js';

interface AlertsViewProps {
  alerts: Alert[];
  onRefresh: () => void;
}

export const AlertsView: React.FC<AlertsViewProps> = ({ alerts, onRefresh }) => {
  const handleAcknowledge = async (alertId: string) => {
    try {
      await fetch(`/api/v1/alerts/${alertId}/acknowledge`, { method: 'POST' });
      onRefresh();
    } catch (err) {
      console.error(err);
    }
  };

  const handleResolve = async (alertId: string) => {
    try {
      await fetch(`/api/v1/alerts/${alertId}/resolve`, { method: 'POST' });
      onRefresh();
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <div className="space-y-6 font-mono">
      <div>
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <AlertTriangle className="w-5 h-5 text-rose-400" />
          Operational & Integrity Alert Console ({alerts.length})
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Displays runtime-reported exceptions alongside RATTER-generated operational findings (sequence gaps, chain breaks, timeouts).
        </p>
      </div>

      <div className="space-y-3">
        {alerts.map((al) => (
          <div
            key={al.alert_id}
            className={`p-4 rounded-lg border text-xs space-y-3 transition ${
              al.severity === 'critical'
                ? 'bg-rose-950/20 border-rose-500/40 text-rose-200'
                : 'bg-slate-900/50 border-slate-800 text-slate-300'
            }`}
          >
            <div className="flex justify-between items-start">
              <div className="flex items-center gap-2">
                <span
                  className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                    al.severity === 'critical'
                      ? 'bg-rose-500/20 text-rose-400 border border-rose-500/40'
                      : 'bg-amber-500/20 text-amber-400 border border-amber-500/40'
                  }`}
                >
                  {al.severity}
                </span>
                <span className="font-bold text-white">{al.title}</span>
                {al.is_ratter_generated && (
                  <span className="px-1.5 py-0.2 rounded text-[10px] bg-cyan-500/10 text-cyan-400 border border-cyan-500/30">
                    RATTER FINDING
                  </span>
                )}
              </div>

              <span className="text-[11px] text-slate-500">
                Detected: {new Date(al.detected_at).toLocaleTimeString()}
              </span>
            </div>

            <p className="text-slate-300 font-sans">{al.summary}</p>

            <div className="flex justify-between items-center text-[11px] pt-2 border-t border-slate-800 text-slate-400">
              <div className="flex gap-4">
                <span>Alert ID: {al.alert_id}</span>
                <span>Session: {al.session_id || 'N/A'}</span>
                <span>Status: {al.status.toUpperCase()}</span>
              </div>

              <div className="flex items-center gap-2">
                {al.status === 'open' && (
                  <button
                    onClick={() => handleAcknowledge(al.alert_id)}
                    className="px-2.5 py-1 rounded bg-slate-900 hover:bg-slate-800 text-slate-200 border border-slate-700 transition"
                  >
                    Acknowledge
                  </button>
                )}
                {al.status !== 'resolved' && (
                  <button
                    onClick={() => handleResolve(al.alert_id)}
                    className="px-2.5 py-1 rounded bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-400 border border-cyan-500/30 font-bold transition"
                  >
                    Resolve Alert
                  </button>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
