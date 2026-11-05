import React from 'react';
import { Settings2, Zap, AlertOctagon, Activity, Radio, Play, Pause, RefreshCw } from 'lucide-react';

interface SimulatorControlPanelProps {
  simulatorRunning: boolean;
  onToggleSimulator: () => void;
  onSeedScenario: (scenario: string) => void;
  onInjectAnomaly: (anomalyType: string) => void;
}

export const SimulatorControlPanel: React.FC<SimulatorControlPanelProps> = ({
  simulatorRunning,
  onToggleSimulator,
  onSeedScenario,
  onInjectAnomaly,
}) => {
  return (
    <div className="space-y-6 font-mono">
      <div>
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <Settings2 className="w-5 h-5 text-cyan-400" />
          Demo Runtime Telemetry Simulator Control Panel
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Simulates an external black-box runtime streaming generic telemetry events, processing administrative requests, and testing RATTER tamper detection.
        </p>
      </div>

      {/* Simulator Ticker Status */}
      <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div
            className={`w-10 h-10 rounded-lg flex items-center justify-center ${
              simulatorRunning ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/30' : 'bg-slate-950 text-slate-400 border border-slate-800'
            }`}
          >
            <Radio className={`w-5 h-5 ${simulatorRunning ? 'animate-pulse' : ''}`} />
          </div>
          <div>
            <div className="text-sm font-bold text-white">
              Telemetry Stream Generator: {simulatorRunning ? 'RUNNING (Every 3s)' : 'PAUSED'}
            </div>
            <p className="text-xs text-slate-400 font-sans">
              Emits heartbeat events, turn completion logs, and public state transitions.
            </p>
          </div>
        </div>

        <button
          onClick={onToggleSimulator}
          className={`px-4 py-2 rounded text-xs font-bold transition flex items-center gap-2 ${
            simulatorRunning
              ? 'bg-amber-500/10 border border-amber-500/30 text-amber-400 hover:bg-amber-500/20'
              : 'bg-cyan-500 hover:bg-cyan-400 text-slate-950'
          }`}
        >
          {simulatorRunning ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
          {simulatorRunning ? 'Pause Continuous Telemetry' : 'Start Continuous Telemetry'}
        </button>
      </div>

      {/* Seed Scenarios Grid */}
      <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4">
        <h3 className="text-sm font-bold text-white flex items-center gap-2 border-b border-slate-800 pb-3">
          <Zap className="w-4 h-4 text-amber-400" />
          Seed Demonstration Scenarios (Scenarios A–F)
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
          {/* Scenario A */}
          <div className="p-4 rounded bg-slate-950 border border-slate-800 space-y-2 flex flex-col justify-between">
            <div>
              <div className="font-bold text-cyan-400 text-sm">Scenario A: Healthy Session</div>
              <p className="text-slate-400 text-[11px] font-sans mt-1">
                Ordered events, valid signatures, no alerts, public state transitions, completed turn sequence.
              </p>
            </div>
            <button
              onClick={() => onSeedScenario('A')}
              className="w-full py-1.5 rounded bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-400 border border-cyan-500/30 font-bold transition"
            >
              Seed Scenario A
            </button>
          </div>

          {/* Scenario B */}
          <div className="p-4 rounded bg-slate-950 border border-slate-800 space-y-2 flex flex-col justify-between">
            <div>
              <div className="font-bold text-rose-400 text-sm">Scenario B: Event Integrity Failure</div>
              <p className="text-slate-400 text-[11px] font-sans mt-1">
                Missing sequence number (gap 2-&gt;5) & corrupted chain hash. Triggers RATTER operational alert.
              </p>
            </div>
            <button
              onClick={() => onSeedScenario('B')}
              className="w-full py-1.5 rounded bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/30 font-bold transition"
            >
              Seed Scenario B
            </button>
          </div>

          {/* Scenario C */}
          <div className="p-4 rounded bg-slate-950 border border-slate-800 space-y-2 flex flex-col justify-between">
            <div>
              <div className="font-bold text-amber-400 text-sm">Scenario C: Session Pause</div>
              <p className="text-slate-400 text-[11px] font-sans mt-1">
                Operator requests session pause; runtime accepts request and emits session.paused confirmation.
              </p>
            </div>
            <button
              onClick={() => onSeedScenario('C')}
              className="w-full py-1.5 rounded bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 border border-amber-500/30 font-bold transition"
            >
              Seed Scenario C
            </button>
          </div>

          {/* Scenario D */}
          <div className="p-4 rounded bg-slate-950 border border-slate-800 space-y-2 flex flex-col justify-between">
            <div>
              <div className="font-bold text-rose-400 text-sm">Scenario D: Command Rejected</div>
              <p className="text-slate-400 text-[11px] font-sans mt-1">
                Operator requests session termination; runtime rejects request (`POLICY_PROTECTED_SESSION`).
              </p>
            </div>
            <button
              onClick={() => onSeedScenario('D')}
              className="w-full py-1.5 rounded bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/30 font-bold transition"
            >
              Seed Scenario D
            </button>
          </div>

          {/* Scenario E */}
          <div className="p-4 rounded bg-slate-950 border border-slate-800 space-y-2 flex flex-col justify-between">
            <div>
              <div className="font-bold text-cyan-400 text-sm">Scenario E: Critical Approval</div>
              <p className="text-slate-400 text-[11px] font-sans mt-1">
                Runtime shutdown command requiring 2-person approval. Enforces separation of duties.
              </p>
            </div>
            <button
              onClick={() => onSeedScenario('E')}
              className="w-full py-1.5 rounded bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-400 border border-cyan-500/30 font-bold transition"
            >
              Seed Scenario E
            </button>
          </div>

          {/* Scenario F */}
          <div className="p-4 rounded bg-slate-950 border border-slate-800 space-y-2 flex flex-col justify-between">
            <div>
              <div className="font-bold text-cyan-400 text-sm">Scenario F: Run Comparison</div>
              <p className="text-slate-400 text-[11px] font-sans mt-1">
                Two sessions under scenario reference `eval_benchmark_01` with observable public state deltas.
              </p>
            </div>
            <button
              onClick={() => onSeedScenario('F')}
              className="w-full py-1.5 rounded bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-400 border border-cyan-500/30 font-bold transition"
            >
              Seed Scenario F
            </button>
          </div>
        </div>
      </div>

      {/* Direct Anomaly Injector */}
      <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-3">
        <h3 className="text-sm font-bold text-white flex items-center gap-2">
          <AlertOctagon className="w-4 h-4 text-rose-400" />
          Direct Anomaly Injector
        </h3>

        <div className="flex gap-3">
          <button
            onClick={() => onInjectAnomaly('sequence_gap')}
            className="px-4 py-2 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300 font-bold text-xs hover:bg-amber-500/20 transition"
          >
            Inject Sequence Gap Anomaly
          </button>
          <button
            onClick={() => onInjectAnomaly('corrupted_chain')}
            className="px-4 py-2 rounded bg-rose-500/10 border border-rose-500/30 text-rose-300 font-bold text-xs hover:bg-rose-500/20 transition"
          >
            Inject Corrupted Chain Hash Anomaly
          </button>
        </div>
      </div>
    </div>
  );
};
