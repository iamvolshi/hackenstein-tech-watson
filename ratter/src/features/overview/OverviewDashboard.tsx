import React from 'react';
import {
  ShieldCheck,
  Cpu,
  Activity,
  AlertTriangle,
  FileCheck,
  Radio,
  ArrowUpRight,
  Zap,
  ShieldAlert,
  Clock,
  Check,
} from 'lucide-react';
import { motion } from 'motion/react';
import { Runtime, Session, TelemetryEvent, AdministrativeCommand, Alert } from '../../types.js';

interface OverviewDashboardProps {
  runtimes: Runtime[];
  sessions: Session[];
  events: TelemetryEvent[];
  commands: AdministrativeCommand[];
  alerts: Alert[];
  onNavigate: (tab: any) => void;
  onSeedScenario: (scenario: string) => void;
}

export const OverviewDashboard: React.FC<OverviewDashboardProps> = ({
  runtimes,
  sessions,
  events,
  commands,
  alerts,
  onNavigate,
  onSeedScenario,
}) => {
  const verifiedEventsCount = events.filter((e) => e.integrity_status === 'verified').length;
  const verifiedPercentage = events.length > 0 ? Math.round((verifiedEventsCount / events.length) * 100) : 100;

  const sequenceGaps = events.filter((e) => e.integrity_status === 'sequence_gap').length;
  const brokenChains = events.filter((e) => e.integrity_status === 'broken_chain' || e.integrity_status === 'corrupted_chain').length;

  const openAlerts = alerts.filter((a) => a.status === 'open');
  const pendingCommands = commands.filter((c) => c.status === 'approval_pending');

  const systemStatus = brokenChains > 0 ? 'ANOMALY_DETECTED' : sequenceGaps > 0 ? 'WARNING_SEQUENCE' : 'OPERATIONAL';

  return (
    <div className="space-y-6 font-mono">
      {/* Overview Operational Status Band */}
      <div className="p-4 rounded-lg bg-slate-900/60 border border-slate-800 space-y-3 relative overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-4 relative z-10">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-3">
              <div
                className={`w-10 h-10 rounded border flex items-center justify-center ${
                  systemStatus === 'OPERATIONAL'
                    ? 'bg-cyan-500/10 border-cyan-500/30 text-cyan-400'
                    : 'bg-rose-500/10 border-rose-500/30 text-rose-400'
                }`}
              >
                {systemStatus === 'OPERATIONAL' ? (
                  <ShieldCheck className="w-5 h-5" />
                ) : (
                  <ShieldAlert className="w-5 h-5 animate-pulse" />
                )}
              </div>

              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-sm font-bold text-white tracking-wide">RATTER OBSERVABILITY NODE</h2>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider inline-flex items-center gap-1 ${
                      systemStatus === 'OPERATIONAL'
                        ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/30'
                        : 'bg-rose-500/10 text-rose-400 border border-rose-500/30 animate-pulse'
                    }`}
                  >
                    <span className={`w-1.5 h-1.5 rounded-full ${systemStatus === 'OPERATIONAL' ? 'bg-cyan-400' : 'bg-rose-400'}`} />
                    {systemStatus}
                  </span>
                </div>
                <p className="text-xs text-slate-400 font-sans">
                  Monitoring black-box execution telemetry across 2 runtime clusters. Append-only evidence log active.
                </p>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="text-right text-xs">
              <span className="text-slate-500 text-[10px] block uppercase">Live Stream Ingest</span>
              <span className="text-cyan-400 font-bold flex items-center gap-1">
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-cyan-400 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-cyan-500"></span>
                </span>
                Active (SSE Stream)
              </span>
            </div>

            <button
              onClick={() => onNavigate('live')}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded bg-cyan-500/10 border border-cyan-500/30 text-cyan-400 text-xs font-semibold hover:bg-cyan-500/20 transition"
            >
              <Radio className="w-3.5 h-3.5 text-cyan-400" />
              Live Stream
            </button>
          </div>
        </div>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Metric 1 */}
        <motion.div
          whileHover={{ y: -2 }}
          className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 space-y-2 hover:border-slate-700 transition"
        >
          <div className="flex justify-between items-center text-[10px] text-slate-500 tracking-widest uppercase font-bold">
            <span>REGISTERED RUNTIMES</span>
            <Cpu className="w-4 h-4 text-cyan-400" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">{runtimes.length}</span>
            <span className="text-xs text-cyan-400 font-bold">100% Online</span>
          </div>
          <div className="text-[11px] text-slate-400 font-sans">2 Cluster Nodes Heartbeating</div>
        </motion.div>

        {/* Metric 2 */}
        <motion.div
          whileHover={{ y: -2 }}
          className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 space-y-2 hover:border-slate-700 transition"
        >
          <div className="flex justify-between items-center text-[10px] text-slate-500 tracking-widest uppercase font-bold">
            <span>ACTIVE SESSIONS</span>
            <Activity className="w-4 h-4 text-cyan-400" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">
              {sessions.filter((s) => s.status === 'active').length}
            </span>
            <span className="text-xs text-slate-400">Total {sessions.length}</span>
          </div>
          <div className="text-[11px] text-slate-400 font-sans">{events.length} Events Processed</div>
        </motion.div>

        {/* Metric 3 */}
        <motion.div
          whileHover={{ y: -2 }}
          className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 space-y-2 hover:border-slate-700 transition"
        >
          <div className="flex justify-between items-center text-[10px] text-slate-500 tracking-widest uppercase font-bold">
            <span>CHAIN INTEGRITY</span>
            <FileCheck className="w-4 h-4 text-cyan-400" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-cyan-400">{verifiedPercentage}%</span>
            <span className="text-xs text-slate-400">Verified</span>
          </div>
          <div className="text-[11px] text-slate-400 font-sans">
            {brokenChains > 0 ? (
              <span className="text-rose-400 font-semibold">{brokenChains} Chain Breaks Detected</span>
            ) : (
              '100% Cryptographic Verification'
            )}
          </div>
        </motion.div>

        {/* Metric 4 */}
        <motion.div
          whileHover={{ y: -2 }}
          className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 space-y-2 hover:border-slate-700 transition"
        >
          <div className="flex justify-between items-center text-[10px] text-slate-500 tracking-widest uppercase font-bold">
            <span>OPEN ALERTS & COMMANDS</span>
            <AlertTriangle className="w-4 h-4 text-amber-400" />
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-amber-400">{openAlerts.length}</span>
            <span className="text-xs text-slate-400">{pendingCommands.length} Pending Approval</span>
          </div>
          <div className="text-[11px] text-slate-400 font-sans">Requires Operator Review</div>
        </motion.div>
      </div>

      {/* Main Overview Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Registered Runtimes & Active Sessions */}
        <div className="lg:col-span-2 space-y-6">
          {/* Registered Runtimes */}
          <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Cpu className="w-4 h-4 text-cyan-400" />
                Observed External Runtimes
              </h3>
              <button
                onClick={() => onNavigate('runtimes')}
                className="text-xs text-cyan-400 hover:underline flex items-center gap-1 font-bold"
              >
                Manage Runtimes <ArrowUpRight className="w-3 h-3" />
              </button>
            </div>

            <div className="space-y-3">
              {runtimes.map((rt) => (
                <div
                  key={rt.runtime_id}
                  className="p-3 rounded bg-slate-950 border border-slate-800/80 flex items-center justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-white">{rt.name}</span>
                      <span className="px-1.5 py-0.2 text-[10px] rounded bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 uppercase font-bold">
                        {rt.status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400 font-sans">{rt.description}</p>
                    <div className="text-[11px] text-slate-400 flex gap-4">
                      <span>ID: {rt.runtime_id}</span>
                      <span>Key ID: {rt.public_key_id}</span>
                      <span>Capabilities: {rt.public_capabilities.commands.length} Commands</span>
                    </div>
                  </div>

                  <button
                    onClick={() => onNavigate('commands')}
                    className="px-3 py-1.5 rounded bg-slate-900 hover:bg-slate-800 text-xs text-slate-200 border border-slate-700 transition font-bold"
                  >
                    Control
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* Recent Sessions */}
          <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Activity className="w-4 h-4 text-cyan-400" />
                Active Session Timelines
              </h3>
              <button
                onClick={() => onNavigate('sessions')}
                className="text-xs text-cyan-400 hover:underline flex items-center gap-1 font-bold"
              >
                View All Sessions <ArrowUpRight className="w-3 h-3" />
              </button>
            </div>

            <div className="space-y-3">
              {sessions.slice(0, 4).map((s) => (
                <div
                  key={s.session_id}
                  className="p-3 rounded bg-slate-950 border border-slate-800/80 flex items-center justify-between text-xs"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-white font-bold">{s.session_id}</span>
                      <span
                        className={`px-1.5 py-0.5 text-[10px] rounded uppercase font-bold ${
                          s.status === 'completed'
                            ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20'
                            : s.status === 'paused'
                            ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
                            : 'bg-blue-500/10 text-blue-400 border border-blue-500/20'
                        }`}
                      >
                        {s.status}
                      </span>
                      <span className="text-slate-400 text-[11px] font-sans">{s.scenario_reference}</span>
                    </div>
                    <div className="text-slate-400 text-[11px] flex gap-3">
                      <span>Events: {s.event_count}</span>
                      <span>Turns: {s.turn_count}</span>
                      <span>
                        Integrity:{' '}
                        <span
                          className={
                            s.integrity_status === 'verified' ? 'text-cyan-400 font-bold' : 'text-rose-400 font-bold'
                          }
                        >
                          {s.integrity_status.toUpperCase()}
                        </span>
                      </span>
                    </div>
                  </div>

                  <button
                    onClick={() => onNavigate('sessions')}
                    className="px-2.5 py-1 rounded bg-slate-900 hover:bg-slate-800 text-slate-200 text-xs border border-slate-700 transition"
                  >
                    Inspect
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right Column: Evidence Integrity & Quick Seed Scenarios */}
        <div className="space-y-6">
          {/* Cryptographic Evidence Health Card */}
          <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2 border-b border-slate-800 pb-3">
              <ShieldCheck className="w-4 h-4 text-cyan-400" />
              Evidence Chain Health
            </h3>

            <div className="space-y-3 text-xs">
              <div className="flex justify-between items-center">
                <span className="text-slate-400">Total Telemetry Events:</span>
                <span className="text-white font-bold">{events.length}</span>
              </div>

              <div className="flex justify-between items-center">
                <span className="text-slate-400">Verified Hash Signatures:</span>
                <span className="text-cyan-400 font-bold">{verifiedEventsCount}</span>
              </div>

              <div className="flex justify-between items-center">
                <span className="text-slate-400">Sequence Gap Alerts:</span>
                <span className={sequenceGaps > 0 ? 'text-amber-400 font-bold' : 'text-slate-500'}>
                  {sequenceGaps}
                </span>
              </div>

              <div className="flex justify-between items-center">
                <span className="text-slate-400">Broken Chain Links:</span>
                <span className={brokenChains > 0 ? 'text-rose-400 font-bold' : 'text-slate-500'}>
                  {brokenChains}
                </span>
              </div>

              <div className="pt-2 border-t border-slate-800">
                <button
                  onClick={() => onNavigate('events')}
                  className="w-full py-2 rounded bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-400 border border-cyan-500/30 text-xs font-semibold transition"
                >
                  Inspect Cryptographic Hashes
                </button>
              </div>
            </div>
          </div>

          {/* Quick Scenario Launcher */}
          <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2 border-b border-slate-800 pb-3">
              <Zap className="w-4 h-4 text-amber-400" />
              Demonstration Scenarios (A–F)
            </h3>

            <p className="text-xs text-slate-400 font-sans">
              Trigger pre-configured test scenarios to evaluate RATTER governance & tamper detection:
            </p>

            <div className="grid grid-cols-2 gap-2 text-xs">
              <button
                onClick={() => onSeedScenario('A')}
                className="p-2.5 rounded bg-slate-950 hover:bg-slate-900 border border-slate-800 text-left text-slate-200 transition group"
              >
                <div className="font-bold text-cyan-400 group-hover:text-cyan-300">Scenario A</div>
                <div className="text-[10px] text-slate-400 font-sans">Healthy Session</div>
              </button>

              <button
                onClick={() => onSeedScenario('B')}
                className="p-2.5 rounded bg-slate-950 hover:bg-slate-900 border border-slate-800 text-left text-slate-200 transition group"
              >
                <div className="font-bold text-rose-400 group-hover:text-rose-300">Scenario B</div>
                <div className="text-[10px] text-slate-400 font-sans">Integrity Failure</div>
              </button>

              <button
                onClick={() => onSeedScenario('C')}
                className="p-2.5 rounded bg-slate-950 hover:bg-slate-900 border border-slate-800 text-left text-slate-200 transition group"
              >
                <div className="font-bold text-amber-400 group-hover:text-amber-300">Scenario C</div>
                <div className="text-[10px] text-slate-400 font-sans">Session Pause</div>
              </button>

              <button
                onClick={() => onSeedScenario('D')}
                className="p-2.5 rounded bg-slate-950 hover:bg-slate-900 border border-slate-800 text-left text-slate-200 transition group"
              >
                <div className="font-bold text-rose-400 group-hover:text-rose-300">Scenario D</div>
                <div className="text-[10px] text-slate-400 font-sans">Command Rejected</div>
              </button>

              <button
                onClick={() => onSeedScenario('E')}
                className="p-2.5 rounded bg-slate-950 hover:bg-slate-900 border border-slate-800 text-left text-slate-200 transition group"
              >
                <div className="font-bold text-cyan-400 group-hover:text-cyan-300">Scenario E</div>
                <div className="text-[10px] text-slate-400 font-sans">2-Person Approval</div>
              </button>

              <button
                onClick={() => onSeedScenario('F')}
                className="p-2.5 rounded bg-slate-950 hover:bg-slate-900 border border-slate-800 text-left text-slate-200 transition group"
              >
                <div className="font-bold text-cyan-400 group-hover:text-cyan-300">Scenario F</div>
                <div className="text-[10px] text-slate-400 font-sans">Run Comparison</div>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

