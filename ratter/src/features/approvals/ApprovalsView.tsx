import React, { useState } from 'react';
import { CheckSquare, ShieldCheck, UserCheck, AlertTriangle, XCircle, CheckCircle2 } from 'lucide-react';
import { AdministrativeCommand, UserRole } from '../../types.js';

interface ApprovalsViewProps {
  pendingCommands: AdministrativeCommand[];
  activeRole: UserRole;
  onRefresh: () => void;
}

export const ApprovalsView: React.FC<ApprovalsViewProps> = ({ pendingCommands, activeRole, onRefresh }) => {
  const [comment, setComment] = useState('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleDecision = async (commandId: string, decision: 'approved' | 'rejected') => {
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/v1/commands/${commandId}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ decision, comment }),
      });

      if (!res.ok) {
        const data = await res.json();
        setErrorMsg(data.error || 'Approval decision failed');
        return;
      }

      setComment('');
      onRefresh();
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <div className="space-y-6 font-mono">
      <div>
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <CheckSquare className="w-5 h-5 text-amber-400" />
          Multi-Person Approval Queue ({pendingCommands.length})
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Review high-risk & critical administrative requests requiring compliance approval before submission to external runtimes.
        </p>
      </div>

      {/* Separation of Duties Guardrail Banner */}
      <div className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 text-xs text-slate-300 space-y-1">
        <div className="text-amber-400 font-bold uppercase flex items-center gap-2">
          <UserCheck className="w-4 h-4 text-amber-400" />
          Separation of Duties Policy Enforced
        </div>
        <p className="text-slate-400 font-sans">
          Operators submitting critical commands (`runtime.shutdown`, `session.terminate`) are strictly forbidden from approving their own request. A distinct approver identity must sign off on the command.
        </p>
      </div>

      {errorMsg && (
        <div className="p-3 bg-rose-500/10 border border-rose-500/30 rounded text-xs text-rose-400 flex items-center gap-2">
          <XCircle className="w-4 h-4" />
          <span>{errorMsg}</span>
        </div>
      )}

      {pendingCommands.length === 0 ? (
        <div className="p-8 text-center rounded-lg border border-slate-800 bg-slate-900/50 text-slate-500 text-xs">
          No pending command approval requests in the queue.
        </div>
      ) : (
        <div className="space-y-4">
          {pendingCommands.map((cmd) => (
            <div key={cmd.command_id} className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4 text-xs">
              <div className="flex justify-between items-start">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-sm text-white">{cmd.command_type}</span>
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                        cmd.risk_level === 'critical'
                          ? 'bg-rose-500/10 text-rose-400 border border-rose-500/30'
                          : 'bg-amber-500/10 text-amber-400 border border-amber-500/30'
                      }`}
                    >
                      {cmd.risk_level} RISK
                    </span>
                    <span className="px-2 py-0.5 rounded text-[10px] uppercase bg-slate-950 text-slate-400 border border-slate-800">
                      Policy: {cmd.approval_policy}
                    </span>
                  </div>
                  <div className="text-slate-400 text-[11px] mt-1">
                    Command ID: {cmd.command_id} | Target: {cmd.target_reference}
                  </div>
                </div>

                <div className="text-right text-[11px] text-slate-500">
                  <div>Requested: {new Date(cmd.created_at).toLocaleTimeString()}</div>
                  <div className="text-amber-400 font-bold">
                    Approvals: {cmd.approvals.length} / {cmd.approval_policy === 'two_person' ? 2 : 1}
                  </div>
                </div>
              </div>

              {/* Justification Box */}
              <div className="p-3 bg-slate-950 rounded border border-slate-800 space-y-1">
                <span className="text-slate-500 text-[11px]">Operator Justification:</span>
                <p className="text-slate-200 font-sans">{cmd.justification}</p>
                <div className="text-[11px] text-cyan-400 pt-1">
                  Submitted by: {cmd.requested_by_user_name}
                </div>
              </div>

              {/* Existing Approvals */}
              {cmd.approvals.length > 0 && (
                <div className="space-y-1 bg-slate-950 p-3 rounded border border-slate-800">
                  <span className="text-slate-500 text-[11px]">Existing Approvals Log:</span>
                  {cmd.approvals.map((a) => (
                    <div key={a.approval_id} className="text-cyan-400 flex justify-between text-[11px]">
                      <span>✓ Signed by {a.approver_name}</span>
                      <span>{a.comment}</span>
                    </div>
                  ))}
                </div>
              )}

              {/* Action Controls */}
              <div className="flex items-center gap-3 pt-2">
                <input
                  type="text"
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  placeholder="Optional approver commentary / audit note..."
                  className="flex-1 px-3 py-1.5 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-cyan-500"
                />
                <button
                  onClick={() => handleDecision(cmd.command_id, 'approved')}
                  className="px-4 py-1.5 rounded bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs transition"
                >
                  Approve Request
                </button>
                <button
                  onClick={() => handleDecision(cmd.command_id, 'rejected')}
                  className="px-4 py-1.5 rounded bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/30 font-bold text-xs transition"
                >
                  Reject
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
