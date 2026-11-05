import React from 'react';
import { ShieldAlert, FileText, CheckCircle2 } from 'lucide-react';
import { AuditRecord } from '../../types.js';

interface AuditTrailViewProps {
  auditRecords: AuditRecord[];
}

export const AuditTrailView: React.FC<AuditTrailViewProps> = ({ auditRecords }) => {
  return (
    <div className="space-y-6 font-mono">
      <div>
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <ShieldAlert className="w-5 h-5 text-cyan-400" />
          Immutable RATTER Security & Administrative Audit Log
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Separate append-only audit trail logging every operator action, role context switch, command submission, and approval decision.
        </p>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900/50 overflow-hidden text-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-slate-300">
            <thead className="bg-slate-950 text-slate-400 border-b border-slate-800 text-[10px] uppercase tracking-widest">
              <tr>
                <th className="py-2.5 px-3">Time</th>
                <th className="py-2.5 px-3">Actor</th>
                <th className="py-2.5 px-3">Action</th>
                <th className="py-2.5 px-3">Target Resource</th>
                <th className="py-2.5 px-3">Result</th>
                <th className="py-2.5 px-3">Audit Details</th>
                <th className="py-2.5 px-3">Chain Hash</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {auditRecords.map((rec) => (
                <tr key={rec.audit_id} className="hover:bg-slate-800/40 transition">
                  <td className="py-2.5 px-3 text-slate-400 text-[11px] whitespace-nowrap">
                    {new Date(rec.occurred_at).toLocaleTimeString()}
                  </td>
                  <td className="py-2.5 px-3 font-semibold text-cyan-400 whitespace-nowrap">{rec.actor_name}</td>
                  <td className="py-2.5 px-3 text-slate-200 font-bold whitespace-nowrap">{rec.action}</td>
                  <td className="py-2.5 px-3 text-slate-400 whitespace-nowrap">
                    {rec.resource_type}:{rec.resource_id}
                  </td>
                  <td className="py-2.5 px-3 whitespace-nowrap">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                        rec.result === 'success'
                          ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/30'
                          : 'bg-rose-500/10 text-rose-400 border border-rose-500/30'
                      }`}
                    >
                      {rec.result}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 text-slate-300 max-w-xs truncate">{rec.details}</td>
                  <td className="py-2.5 px-3 text-cyan-400/80 font-mono text-[10px] whitespace-nowrap">
                    {rec.chain_hash.substring(0, 16)}...
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
