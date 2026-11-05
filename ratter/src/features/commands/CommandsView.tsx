import React, { useState } from 'react';
import { Terminal, Plus, ShieldAlert, AlertTriangle, CheckCircle2, Clock, XCircle, ArrowRight } from 'lucide-react';
import { AdministrativeCommand, Runtime, Session, CommandRiskLevel } from '../../types.js';

interface CommandsViewProps {
  commands: AdministrativeCommand[];
  runtimes: Runtime[];
  sessions: Session[];
  onRefresh: () => void;
}

export const CommandsView: React.FC<CommandsViewProps> = ({ commands, runtimes, sessions, onRefresh }) => {
  const [showModal, setShowModal] = useState(false);
  const [selectedRuntime, setSelectedRuntime] = useState(runtimes[0]?.runtime_id || '');
  const [selectedSession, setSelectedSession] = useState('');
  const [commandType, setCommandType] = useState('session.pause.requested');
  const [justification, setJustification] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const commandTypes = [
    { type: 'runtime.status.refresh', risk: 'low', policy: 'none', label: 'Runtime Status Refresh' },
    { type: 'session.snapshot.requested', risk: 'low', policy: 'none', label: 'Session Snapshot Request' },
    { type: 'session.pause.requested', risk: 'moderate', policy: 'none', label: 'Session Pause Request' },
    { type: 'session.resume.requested', risk: 'moderate', policy: 'none', label: 'Session Resume Request' },
    { type: 'runtime.safe_mode.requested', risk: 'high', policy: 'single_approver', label: 'Runtime Safe Mode' },
    { type: 'session.terminate.requested', risk: 'high', policy: 'single_approver', label: 'Session Termination Request' },
    { type: 'runtime.shutdown.requested', risk: 'critical', policy: 'two_person', label: 'Full Runtime Shutdown' },
  ];

  const currentCmdInfo = commandTypes.find((c) => c.type === commandType) || commandTypes[2];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!justification || justification.trim().length < 5) return;

    setIsSubmitting(true);
    try {
      const res = await fetch('/api/v1/commands', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          runtime_id: selectedRuntime,
          session_id: selectedSession || undefined,
          command_type: commandType,
          justification: justification,
          target_type: commandType.startsWith('runtime') ? 'runtime' : 'session',
          target_reference: selectedSession || selectedRuntime,
        }),
      });

      if (res.ok) {
        setShowModal(false);
        setJustification('');
        onRefresh();
      }
    } catch (err) {
      console.error(err);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-bold font-mono text-white flex items-center gap-2">
            <Terminal className="w-5 h-5 text-cyan-400" />
            Administrative Command Control Console
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Submit authorized administrative command requests. RATTER records the request lifecycle; the external runtime evaluates execution.
          </p>
        </div>

        <button
          onClick={() => setShowModal(true)}
          className="flex items-center gap-2 px-3 py-1.5 rounded bg-cyan-500/10 border border-cyan-500/30 text-cyan-400 text-xs font-mono font-semibold hover:bg-cyan-500/20 transition"
        >
          <Plus className="w-4 h-4" />
          Submit Command Request
        </button>
      </div>

      {/* Safety Rules Banner */}
      <div className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 text-xs font-mono text-slate-300 space-y-1">
        <div className="text-amber-400 font-bold uppercase flex items-center gap-2">
          <ShieldAlert className="w-4 h-4" />
          Strict Command Safety Principles
        </div>
        <p className="text-slate-400 font-sans">
          Commands are explicit requests delivered to external runtime webhooks. RATTER never assumes a command succeeded until the runtime emits a matching completion event. Critical commands enforce mandatory multi-person approval.
        </p>
      </div>

      {/* Commands Table */}
      <div className="rounded-lg border border-slate-800 bg-slate-900/50 overflow-hidden font-mono text-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-slate-300">
            <thead className="bg-slate-950 text-slate-400 border-b border-slate-800 text-[10px] uppercase tracking-widest">
              <tr>
                <th className="py-2.5 px-3">Command ID</th>
                <th className="py-2.5 px-3">Command Type</th>
                <th className="py-2.5 px-3">Risk Level</th>
                <th className="py-2.5 px-3">Requester</th>
                <th className="py-2.5 px-3">Justification</th>
                <th className="py-2.5 px-3">Approvals</th>
                <th className="py-2.5 px-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {commands.map((cmd) => (
                <tr key={cmd.command_id} className="hover:bg-slate-800/40 transition">
                  <td className="py-2.5 px-3 font-bold text-slate-200">{cmd.command_id}</td>
                  <td className="py-2.5 px-3 font-semibold text-cyan-400">{cmd.command_type}</td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                        cmd.risk_level === 'critical'
                          ? 'bg-rose-500/10 text-rose-400 border border-rose-500/30'
                          : cmd.risk_level === 'high'
                          ? 'bg-amber-500/10 text-amber-400 border border-amber-500/30'
                          : 'bg-slate-950 text-slate-300 border border-slate-800'
                      }`}
                    >
                      {cmd.risk_level}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 text-slate-300">{cmd.requested_by_user_name}</td>
                  <td className="py-2.5 px-3 text-slate-400 max-w-xs truncate">{cmd.justification}</td>
                  <td className="py-2.5 px-3 text-slate-300">
                    {cmd.approvals.length > 0 ? (
                      <span className="text-cyan-400 font-bold">{cmd.approvals.length} Approval(s)</span>
                    ) : (
                      <span className="text-slate-500">None</span>
                    )}
                  </td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                        cmd.status === 'completed'
                          ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/30'
                          : cmd.status === 'approval_pending'
                          ? 'bg-amber-500/10 text-amber-400 border border-amber-500/30 animate-pulse'
                          : cmd.status === 'rejected'
                          ? 'bg-rose-500/10 text-rose-400 border border-rose-500/30'
                          : 'bg-blue-500/10 text-blue-400 border border-blue-500/30'
                      }`}
                    >
                      {cmd.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* New Command Modal */}
      {showModal && (
        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 font-mono">
          <div className="bg-slate-900 border border-slate-800 rounded-lg max-w-lg w-full p-6 space-y-4 shadow-2xl">
            <h3 className="text-sm font-bold font-mono text-white flex items-center gap-2">
              <Terminal className="w-4 h-4 text-cyan-400" />
              Submit Administrative Command Request
            </h3>

            <form onSubmit={handleSubmit} className="space-y-4 text-xs font-mono">
              <div className="space-y-1">
                <label className="text-slate-400">Target External Runtime</label>
                <select
                  value={selectedRuntime}
                  onChange={(e) => setSelectedRuntime(e.target.value)}
                  className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none"
                >
                  {runtimes.map((r) => (
                    <option key={r.runtime_id} value={r.runtime_id}>
                      {r.name} ({r.runtime_id})
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-slate-400">Target Session (Optional)</label>
                <select
                  value={selectedSession}
                  onChange={(e) => setSelectedSession(e.target.value)}
                  className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none"
                >
                  <option value="">-- No specific session --</option>
                  {sessions.map((s) => (
                    <option key={s.session_id} value={s.session_id}>
                      {s.session_id} ({s.status})
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-slate-400">Command Type</label>
                <select
                  value={commandType}
                  onChange={(e) => setCommandType(e.target.value)}
                  className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none"
                >
                  {commandTypes.map((c) => (
                    <option key={c.type} value={c.type}>
                      {c.label} ({c.type})
                    </option>
                  ))}
                </select>
              </div>

              {/* Risk & Approval Policy Card */}
              <div className="p-3 bg-slate-950 rounded border border-slate-800 space-y-1 text-[11px]">
                <div className="flex justify-between">
                  <span className="text-slate-500">Risk Assessment Level:</span>
                  <span
                    className={`font-bold uppercase ${
                      currentCmdInfo.risk === 'critical'
                        ? 'text-rose-400'
                        : currentCmdInfo.risk === 'high'
                        ? 'text-amber-400'
                        : 'text-cyan-400'
                    }`}
                  >
                    {currentCmdInfo.risk} RISK
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Required Approval Policy:</span>
                  <span className="text-cyan-400 font-bold uppercase">{currentCmdInfo.policy}</span>
                </div>
              </div>

              <div className="space-y-1">
                <label className="text-slate-400">Mandatory Justification (Min 5 chars)</label>
                <textarea
                  required
                  value={justification}
                  onChange={(e) => setJustification(e.target.value)}
                  placeholder="State operational reason for submitting this command..."
                  rows={3}
                  className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting || justification.trim().length < 5}
                  className="px-4 py-2 rounded bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold disabled:opacity-50"
                >
                  Submit Command
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
