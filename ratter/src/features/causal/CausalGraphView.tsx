import React, { useState } from 'react';
import { GitFork, ShieldAlert, ArrowRight, Eye, GitCommit, CornerDownRight } from 'lucide-react';
import { motion } from 'motion/react';
import { TelemetryEvent } from '../../types.js';

interface CausalGraphViewProps {
  events: TelemetryEvent[];
}

export const CausalGraphView: React.FC<CausalGraphViewProps> = ({ events }) => {
  const [selectedNode, setSelectedNode] = useState<TelemetryEvent | null>(events[0] || null);

  // Find parent node (caused_by) and child nodes (events caused by selected node)
  const parentNode = selectedNode?.causation_id
    ? events.find((e) => e.event_id === selectedNode.causation_id)
    : null;

  const childNodes = selectedNode
    ? events.filter((e) => e.causation_id === selectedNode.event_id)
    : [];

  const correlatedNodes = selectedNode?.correlation_id
    ? events.filter((e) => e.correlation_id === selectedNode.correlation_id && e.event_id !== selectedNode.event_id)
    : [];

  return (
    <div className="space-y-6 font-mono">
      <div>
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <GitFork className="w-5 h-5 text-cyan-400" />
          Explicit Event Causal Relationship Graph
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Displays explicit causal lineages (`causation_id`, `correlation_id`, `evidence_references`).
        </p>
      </div>

      {/* Guardrail Banner */}
      <div className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 text-xs text-slate-300 space-y-1">
        <div className="text-cyan-400 font-bold uppercase flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-cyan-400" />
          Causal Mapping Principle
        </div>
        <p className="text-slate-400 font-sans">
          RATTER maps only explicit causal pointers provided in event telemetry (`causation_id`, `evidence_references`). RATTER never infers, guesses, or fabricates causal connections based on timing proximity alone.
        </p>
      </div>

      {/* Lineage Summary Banner when Node is selected */}
      {selectedNode && (
        <div className="p-4 rounded-lg bg-slate-950 border border-slate-800 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2">
            <GitCommit className="w-4 h-4 text-cyan-400" />
            <span className="text-slate-400">Selected Node:</span>
            <span className="font-bold text-white">{selectedNode.event_id}</span>
            <span className="text-slate-500">(Seq #{selectedNode.sequence_number})</span>
          </div>

          <div className="flex items-center gap-4 text-[11px]">
            <div className="flex items-center gap-1.5">
              <span className="text-slate-500">Parent Cause:</span>
              {parentNode ? (
                <button
                  onClick={() => setSelectedNode(parentNode)}
                  className="px-2 py-0.5 rounded bg-indigo-500/10 text-indigo-400 border border-indigo-500/30 font-bold hover:bg-indigo-500/20 transition flex items-center gap-1"
                >
                  {parentNode.event_id} <ArrowRight className="w-3 h-3" />
                </button>
              ) : (
                <span className="text-slate-600">Root / None</span>
              )}
            </div>

            <div className="flex items-center gap-1.5">
              <span className="text-slate-500">Direct Children:</span>
              <span className="px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 font-bold">
                {childNodes.length} Nodes
              </span>
            </div>

            <div className="flex items-center gap-1.5">
              <span className="text-slate-500">Correlated Group:</span>
              <span className="px-2 py-0.5 rounded bg-amber-500/10 text-amber-400 border border-amber-500/30 font-bold">
                {correlatedNodes.length} Events
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Graph Visual Canvas */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4">
          <div className="flex justify-between items-center border-b border-slate-800 pb-2">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <GitFork className="w-4 h-4 text-cyan-400" />
              Causal Event Lineage Map ({events.length} Nodes)
            </h3>
            <span className="text-[10px] text-slate-500">Click node to inspect directional causality</span>
          </div>

          <div className="space-y-3 max-h-[520px] overflow-y-auto pr-2">
            {events.slice(0, 15).map((evt) => {
              const isSelected = selectedNode?.event_id === evt.event_id;
              const isParent = selectedNode?.causation_id === evt.event_id;
              const isChild = evt.causation_id === selectedNode?.event_id;

              let nodeBg = 'bg-slate-950 border-slate-800 hover:border-slate-700 text-slate-300';
              if (isSelected) {
                nodeBg = 'bg-cyan-500/10 border-cyan-400 text-white shadow-lg shadow-cyan-950/50';
              } else if (isParent) {
                nodeBg = 'bg-indigo-500/10 border-indigo-400 text-indigo-200';
              } else if (isChild) {
                nodeBg = 'bg-emerald-500/10 border-emerald-400 text-emerald-200';
              }

              return (
                <motion.div
                  key={evt.event_id}
                  onClick={() => setSelectedNode(evt)}
                  whileHover={{ scale: 1.01 }}
                  transition={{ duration: 0.15 }}
                  className={`p-3 rounded border cursor-pointer transition relative ${nodeBg}`}
                >
                  <div className="flex items-center justify-between text-xs">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-cyan-400">#{evt.sequence_number}</span>
                        <span className="font-semibold text-white">{evt.event_type}</span>
                        <span className="text-[10px] px-1.5 py-0.2 rounded bg-slate-900 border border-slate-800 text-slate-400 uppercase">
                          {evt.event_category}
                        </span>
                        {isParent && (
                          <span className="text-[10px] px-1.5 py-0.2 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 font-bold uppercase">
                            PARENT CAUSE
                          </span>
                        )}
                        {isChild && (
                          <span className="text-[10px] px-1.5 py-0.2 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 font-bold uppercase">
                            DIRECT EFFECT
                          </span>
                        )}
                      </div>
                      <p className="text-slate-400 text-[11px] font-sans">{evt.public_summary}</p>
                    </div>

                    <div className="flex items-center gap-2 text-[10px]">
                      {evt.causation_id && (
                        <div className="text-cyan-400 flex items-center gap-1 bg-cyan-500/10 px-2 py-1 rounded border border-cyan-500/20">
                          <span>caused_by</span>
                          <ArrowRight className="w-3 h-3" />
                          <span>{evt.causation_id}</span>
                        </div>
                      )}
                    </div>
                  </div>
                </motion.div>
              );
            })}
          </div>
        </div>

        {/* Node Inspector & Lineage Visualizer */}
        {selectedNode && (
          <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4 text-xs">
            <h3 className="font-bold text-white border-b border-slate-800 pb-2 flex items-center gap-2">
              <Eye className="w-4 h-4 text-cyan-400" />
              Node Inspector ({selectedNode.event_id})
            </h3>

            {/* Micro Causal Diagram */}
            <div className="p-3 bg-slate-950 rounded border border-slate-800 space-y-2">
              <div className="text-[10px] text-slate-500 uppercase tracking-widest font-bold">
                Causal Lineage Topology
              </div>

              {/* Ancestor Node */}
              <div className="flex items-center gap-2 text-xs">
                <span className="text-slate-500">Cause:</span>
                {parentNode ? (
                  <button
                    onClick={() => setSelectedNode(parentNode)}
                    className="p-1.5 rounded bg-indigo-500/10 text-indigo-300 border border-indigo-500/30 text-[11px] hover:bg-indigo-500/20 transition flex items-center gap-1 font-bold"
                  >
                    <CornerDownRight className="w-3 h-3 text-indigo-400" />
                    {parentNode.event_id} ({parentNode.event_type})
                  </button>
                ) : (
                  <span className="text-slate-600 italic">No parent causation_id</span>
                )}
              </div>

              {/* Current Node */}
              <div className="p-2 rounded bg-cyan-500/10 border border-cyan-500/40 text-cyan-300 font-bold flex items-center justify-between">
                <span>[Current] {selectedNode.event_id}</span>
                <span className="text-[10px] text-cyan-400">Seq #{selectedNode.sequence_number}</span>
              </div>

              {/* Child Nodes */}
              <div className="space-y-1">
                <span className="text-slate-500 text-[11px]">Direct Effects ({childNodes.length}):</span>
                {childNodes.length > 0 ? (
                  <div className="space-y-1">
                    {childNodes.map((child) => (
                      <button
                        key={child.event_id}
                        onClick={() => setSelectedNode(child)}
                        className="w-full text-left p-1.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 text-[11px] hover:bg-emerald-500/20 transition flex items-center justify-between font-bold"
                      >
                        <span className="flex items-center gap-1">
                          <CornerDownRight className="w-3 h-3 text-emerald-400" />
                          {child.event_id} ({child.event_type})
                        </span>
                        <ArrowRight className="w-3 h-3 text-emerald-400" />
                      </button>
                    ))}
                  </div>
                ) : (
                  <div className="text-slate-600 italic text-[11px]">No downstream child events recorded</div>
                )}
              </div>
            </div>

            <div className="space-y-2 bg-slate-950 p-3 rounded border border-slate-800 text-[11px]">
              <div>
                <span className="text-slate-500">Event Type:</span> {selectedNode.event_type}
              </div>
              <div>
                <span className="text-slate-500">Category:</span> {selectedNode.event_category}
              </div>
              <div>
                <span className="text-slate-500">Causation ID:</span> {selectedNode.causation_id || 'None'}
              </div>
              <div>
                <span className="text-slate-500">Correlation ID:</span> {selectedNode.correlation_id || 'None'}
              </div>
              <div>
                <span className="text-slate-500">Evidence References:</span>{' '}
                {selectedNode.evidence_references?.join(', ') || 'None'}
              </div>
            </div>

            <div className="space-y-1">
              <span className="text-slate-400">Public Explanation:</span>
              <p className="p-2.5 bg-slate-950 rounded border border-slate-800 text-slate-300 font-sans text-xs">
                {selectedNode.public_explanation || selectedNode.public_summary}
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
