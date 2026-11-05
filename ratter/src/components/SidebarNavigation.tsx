import React from 'react';
import {
  LayoutDashboard,
  Cpu,
  Radio,
  Layers,
  FileText,
  Terminal,
  CheckSquare,
  AlertTriangle,
  GitFork,
  GitCompare,
  TestTube,
  DownloadCloud,
  ShieldAlert,
  Settings2,
} from 'lucide-react';

export type NavTab =
  | 'overview'
  | 'runtimes'
  | 'live'
  | 'sessions'
  | 'events'
  | 'telemetry'
  | 'commands'
  | 'approvals'
  | 'alerts'
  | 'causal'
  | 'comparisons'
  | 'evaluations'
  | 'exports'
  | 'audit'
  | 'simulator';

interface SidebarNavigationProps {
  activeTab: NavTab;
  onTabChange: (tab: NavTab) => void;
  pendingApprovalsCount: number;
  openAlertsCount: number;
}

export const SidebarNavigation: React.FC<SidebarNavigationProps> = ({
  activeTab,
  onTabChange,
  pendingApprovalsCount,
  openAlertsCount,
}) => {
  const items: Array<{ id: NavTab; label: string; icon: React.FC<{ className?: string }>; badge?: number; color?: string }> = [
    { id: 'overview', label: 'Overview', icon: LayoutDashboard },
    { id: 'runtimes', label: 'Runtimes', icon: Cpu },
    { id: 'live', label: 'Live Stream', icon: Radio, color: 'text-cyan-400' },
    { id: 'sessions', label: 'Sessions', icon: Layers },
    { id: 'events', label: 'Events Log', icon: FileText },
    { id: 'telemetry', label: 'Telemetry', icon: Radio, color: 'text-emerald-400' },
    { id: 'commands', label: 'Commands', icon: Terminal },
    {
      id: 'approvals',
      label: 'Approvals',
      icon: CheckSquare,
      badge: pendingApprovalsCount,
      color: 'text-amber-400',
    },
    {
      id: 'alerts',
      label: 'Alerts',
      icon: AlertTriangle,
      badge: openAlertsCount,
      color: 'text-rose-400',
    },
    { id: 'causal', label: 'Causal Graph', icon: GitFork },
    { id: 'comparisons', label: 'Comparisons', icon: GitCompare },
    { id: 'evaluations', label: 'Eval Harness', icon: TestTube },
    { id: 'exports', label: 'Evidence Exports', icon: DownloadCloud },
    { id: 'audit', label: 'Audit Trail', icon: ShieldAlert },
    { id: 'simulator', label: 'Simulator Control', icon: Settings2, color: 'text-cyan-400' },
  ];

  return (
    <aside className="w-64 bg-slate-950 border-r border-slate-800 flex flex-col shrink-0 min-h-[calc(100vh-65px)]">
      <div className="p-3 text-[10px] font-mono uppercase tracking-[0.2em] text-slate-500 border-b border-slate-800/80">
        Navigation Console
      </div>
      <nav className="p-2 space-y-1 flex-1 overflow-y-auto">
        {items.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onTabChange(item.id)}
              className={`w-full flex items-center justify-between px-3 py-2 rounded text-xs font-medium transition ${
                isActive
                  ? 'bg-slate-900 text-white font-semibold border-l-2 border-cyan-400 shadow-sm'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/50'
              }`}
            >
              <div className="flex items-center gap-2.5">
                <Icon className={`w-4 h-4 ${isActive ? 'text-cyan-400' : item.color || 'text-slate-500'}`} />
                <span className={isActive ? 'text-cyan-400 font-semibold' : ''}>{item.label}</span>
              </div>
              {item.badge !== undefined && item.badge > 0 && (
                <span
                  className={`px-1.5 py-0.5 rounded text-[10px] font-mono font-bold ${
                    item.id === 'alerts'
                      ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                      : 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                  }`}
                >
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Footer Info Box */}
      <div className="p-3 m-2 rounded bg-slate-900/50 border border-slate-800 text-[10px] text-slate-400 space-y-1 font-mono">
        <div className="flex justify-between">
          <span>Protocol:</span>
          <span className="text-white font-semibold">v1.0.0</span>
        </div>
        <div className="flex justify-between">
          <span>Signatures:</span>
          <span className="text-cyan-400 font-semibold">ENFORCED</span>
        </div>
        <div className="flex justify-between">
          <span>Integrity Engine:</span>
          <span className="text-cyan-400 font-semibold">SHA-256 Chain</span>
        </div>
      </div>
    </aside>
  );
};
