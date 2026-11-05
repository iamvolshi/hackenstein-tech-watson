import React, { useState } from 'react';
import { TestTube, Play, CheckCircle2, ShieldAlert, Activity } from 'lucide-react';
import { EvaluationDefinition } from '../../types.js';

interface EvaluationHarnessViewProps {
  evaluations: EvaluationDefinition[];
  onRefresh: () => void;
}

export const EvaluationHarnessView: React.FC<EvaluationHarnessViewProps> = ({ evaluations, onRefresh }) => {
  const [runningId, setRunningId] = useState<string | null>(null);

  const handleRunEvaluation = async (evalId: string) => {
    setRunningId(evalId);
    try {
      await fetch(`/api/v1/evaluations/${evalId}/run`, { method: 'POST' });
      setTimeout(() => {
        setRunningId(null);
        onRefresh();
      }, 2100);
    } catch (err) {
      console.error(err);
      setRunningId(null);
    }
  };

  return (
    <div className="space-y-6 font-mono">
      <div>
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <TestTube className="w-5 h-5 text-cyan-400" />
          Controlled Evaluation Benchmark Harness
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Execute repeated scenario benchmark inputs against public runtime interfaces and evaluate observable public criteria.
        </p>
      </div>

      <div className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 text-xs text-slate-300 space-y-1">
        <div className="text-cyan-400 font-bold uppercase flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-cyan-400" />
          Public Benchmark Execution Boundary
        </div>
        <p className="text-slate-400 font-sans">
          Evaluations test external public interfaces (`POST /api/v1/ingest/events`). Criteria check explicit observable telemetry markers, response latencies, and cost budgets without requiring internal secret weights or prompts.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4">
        {evaluations.map((ev) => (
          <div key={ev.evaluation_id} className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4 text-xs">
            <div className="flex justify-between items-start">
              <div>
                <h3 className="font-bold text-sm text-white">{ev.name}</h3>
                <p className="text-slate-400 text-xs font-sans mt-0.5">{ev.description}</p>
              </div>

              <button
                onClick={() => handleRunEvaluation(ev.evaluation_id)}
                disabled={runningId === ev.evaluation_id || ev.status === 'running'}
                className="px-3 py-1.5 rounded bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-400 border border-cyan-500/30 font-bold flex items-center gap-2 transition"
              >
                <Play className={`w-3.5 h-3.5 ${runningId === ev.evaluation_id ? 'animate-spin' : ''}`} />
                {runningId === ev.evaluation_id ? 'Executing Benchmark...' : 'Run Benchmark'}
              </button>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 bg-slate-950 p-3 rounded border border-slate-800 text-[11px]">
              <div>
                <span className="text-slate-500">Scenario Ref:</span> {ev.scenario_reference}
              </div>
              <div>
                <span className="text-slate-500 font-mono">Repetitions:</span> {ev.repetitions} Runs
              </div>
              <div>
                <span className="text-slate-500 font-mono">Max Latency Budget:</span> {ev.max_latency_ms} ms
              </div>
              <div>
                <span className="text-slate-500 font-mono">Pass Rate:</span>{' '}
                <span className="text-cyan-400 font-bold">{ev.last_pass_rate ?? 100}%</span>
              </div>
            </div>

            <div className="space-y-1">
              <span className="text-slate-400 font-semibold">Expected Public Telemetry Markers:</span>
              <div className="flex flex-wrap gap-1.5">
                {ev.expected_event_types.map((type) => (
                  <span key={type} className="px-2 py-0.5 rounded bg-slate-950 text-slate-300 border border-slate-800">
                    ✓ {type}
                  </span>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
