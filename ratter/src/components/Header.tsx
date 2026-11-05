import React, { useState, useEffect } from 'react';
import { Shield, Zap, UserCheck, Activity, Terminal, AlertTriangle } from 'lucide-react';
import { UserRole, User } from '../types.js';

interface HeaderProps {
  activeRole: UserRole;
  onRoleChange: (role: UserRole) => void;
  simulatorRunning: boolean;
  onToggleSimulator: () => void;
  openScenarioModal: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  activeRole,
  onRoleChange,
  simulatorRunning,
  onToggleSimulator,
  openScenarioModal,
}) => {
  const [users, setUsers] = useState<User[]>([]);

  useEffect(() => {
    fetch('/api/v1/auth/users')
      .then((res) => res.json())
      .then((data) => setUsers(data))
      .catch(() => {});
  }, []);

  const roles: Array<{ id: UserRole; label: string; desc: string }> = [
    { id: 'viewer', label: 'Viewer', desc: 'Read-only access' },
    { id: 'analyst', label: 'Analyst', desc: 'Annotations & comparisons' },
    { id: 'operator', label: 'Operator', desc: 'Low/Med command submission' },
    { id: 'approver', label: 'Approver', desc: 'Multi-person command approvals' },
    { id: 'administrator', label: 'Administrator', desc: 'Runtime & system management' },
    { id: 'auditor', label: 'Auditor', desc: 'Full audit log inspection' },
    { id: 'security_administrator', label: 'Security Admin', desc: 'Key management & redaction' },
  ];

  return (
    <header className="bg-slate-950 border-b border-slate-800 text-slate-100 sticky top-0 z-40">
      {/* Top Black-Box Guardrail Principle Bar */}
      <div className="bg-slate-900/80 border-b border-slate-800/80 px-4 py-1.5 text-xs text-slate-400 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse" />
          <span className="font-mono text-cyan-400 font-semibold tracking-wider uppercase text-[11px]">
            RATTER OBSERVED RUNTIME: BLACK BOX
          </span>
          <span className="text-slate-700">|</span>
          <span className="text-slate-400 text-[11px]">"RATTER watches the runtime and keeps the receipts."</span>
        </div>
        <div className="flex items-center gap-4 text-slate-400">
          <span className="font-mono text-[10px] text-slate-400 uppercase tracking-widest">
            TENANT: <span className="text-white font-semibold">Acme Defense & Research</span>
          </span>
          <span className="text-slate-700">|</span>
          <button
            onClick={openScenarioModal}
            className="flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300 hover:bg-amber-500/20 text-[10px] font-mono uppercase tracking-wider transition"
          >
            <Zap className="w-3 h-3 text-amber-400" />
            Seed Scenarios (A–F)
          </button>
        </div>
      </div>

      {/* Main Header Content */}
      <div className="px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 bg-cyan-500 rounded-sm flex items-center justify-center shadow-lg shadow-cyan-500/10">
              <div className="w-4 h-4 border-2 border-slate-950 flex items-center justify-center">
                <Shield className="w-2.5 h-2.5 text-slate-950" />
              </div>
            </div>
            <div>
              <div className="flex items-center gap-3">
                <h1 className="text-xl font-bold tracking-tighter text-white font-sans">
                  RATTER<span className="text-cyan-400 font-light underline decoration-cyan-500 underline-offset-4 ml-1">CONSOLE</span>
                </h1>
                <div className="px-2 py-0.5 border border-slate-700 rounded text-[10px] font-mono text-slate-400 uppercase tracking-wider">
                  REL: 2026.GA.01
                </div>
              </div>
              <p className="text-[11px] text-slate-400 tracking-wide font-sans mt-0.5">
                External Observability, Audit & Operator Governance
              </p>
            </div>
          </div>
        </div>

        {/* Right Operator Controls & Role Switcher */}
        <div className="flex items-center gap-4">
          {/* Simulator Toggle Button */}
          <button
            onClick={onToggleSimulator}
            className={`flex items-center gap-2 px-3 py-1.5 rounded text-xs font-mono font-medium border transition ${
              simulatorRunning
                ? 'bg-cyan-500/10 border-cyan-500/30 text-cyan-400 hover:bg-cyan-500/20'
                : 'bg-slate-900 border-slate-700 text-slate-400 hover:bg-slate-800'
            }`}
          >
            <Activity className={`w-3.5 h-3.5 ${simulatorRunning ? 'animate-pulse text-cyan-400' : ''}`} />
            SIMULATOR: {simulatorRunning ? 'LIVE (3s)' : 'PAUSED'}
          </button>

          {/* Role Context Switcher */}
          <div className="flex items-center gap-2 bg-slate-900/80 border border-slate-800 rounded px-3 py-1.5">
            <UserCheck className="w-4 h-4 text-cyan-400" />
            <div className="flex flex-col">
              <span className="text-[9px] font-mono text-slate-500 uppercase tracking-widest">
                Operator Context
              </span>
              <select
                value={activeRole}
                onChange={(e) => onRoleChange(e.target.value as UserRole)}
                className="bg-transparent text-xs font-semibold text-white focus:outline-none cursor-pointer pr-1"
              >
                {roles.map((r) => (
                  <option key={r.id} value={r.id} className="bg-slate-950 text-slate-100">
                    {r.label} ({r.desc})
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>
      </div>
    </header>
  );
};
