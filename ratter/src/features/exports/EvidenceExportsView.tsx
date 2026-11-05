import React, { useState } from 'react';
import { DownloadCloud, ShieldCheck, FileCheck, Lock, Download, FileText } from 'lucide-react';
import { ExportPackage, Session } from '../../types.js';

interface EvidenceExportsViewProps {
  exportsList: ExportPackage[];
  sessions: Session[];
  onRefresh: () => void;
}

export const EvidenceExportsView: React.FC<EvidenceExportsViewProps> = ({ exportsList, sessions, onRefresh }) => {
  const [selectedSession, setSelectedSession] = useState(sessions[0]?.session_id || '');
  const [applyRedaction, setApplyRedaction] = useState(true);
  const [exportFormat, setExportFormat] = useState<'zip' | 'json'>('json');
  const [isGenerating, setIsGenerating] = useState(false);

  const handleGenerateExport = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsGenerating(true);
    try {
      const res = await fetch('/api/v1/exports', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scope_type: 'session',
          scope_reference: selectedSession,
          format: exportFormat,
          apply_redaction: applyRedaction,
        }),
      });

      if (res.ok) {
        onRefresh();
      }
    } catch (err) {
      console.error(err);
    } finally {
      setIsGenerating(false);
    }
  };

  return (
    <div className="space-y-6 font-mono">
      <div>
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <DownloadCloud className="w-5 h-5 text-cyan-400" />
          Verifiable Cryptographic Evidence Package Exporter
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Export standardized evidence packages containing `manifest.json`, `events.jsonl`, `checksums.txt`, and independent CLI verification instructions.
        </p>
      </div>

      {/* Export Configurator Form */}
      <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4 text-xs">
        <h3 className="font-bold text-white border-b border-slate-800 pb-2">
          Configure Evidence Export Scope
        </h3>

        <form onSubmit={handleGenerateExport} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-1">
              <label className="text-slate-400">Target Session Scope</label>
              <select
                value={selectedSession}
                onChange={(e) => setSelectedSession(e.target.value)}
                className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none"
              >
                {sessions.map((s) => (
                  <option key={s.session_id} value={s.session_id}>
                    {s.session_id} ({s.event_count} Events)
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1">
              <label className="text-slate-400">Export Package Format</label>
              <select
                value={exportFormat}
                onChange={(e) => setExportFormat(e.target.value as any)}
                className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none"
              >
                <option value="json">Verifiable Evidence Bundle (JSON)</option>
                <option value="zip">Standard ZIP Evidence Package</option>
              </select>
            </div>
          </div>

          <div className="flex items-center gap-2 pt-1">
            <input
              type="checkbox"
              id="redaction"
              checked={applyRedaction}
              onChange={(e) => setApplyRedaction(e.target.checked)}
              className="rounded bg-slate-950 border-slate-800 text-cyan-500 focus:ring-0 cursor-pointer"
            />
            <label htmlFor="redaction" className="text-slate-300 cursor-pointer font-sans text-xs">
              Apply Export Redaction Policy (Stamps restricted fields with <code className="text-amber-400">[REDACTED BY EXPORT POLICY]</code>)
            </label>
          </div>

          <button
            type="submit"
            disabled={isGenerating}
            className="px-4 py-2 rounded bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold transition flex items-center gap-2"
          >
            <DownloadCloud className="w-4 h-4" />
            {isGenerating ? 'Packaging Evidence...' : 'Generate Signed Evidence Package'}
          </button>
        </form>
      </div>

      {/* Export Packages List */}
      <div className="space-y-3">
        <h3 className="font-bold text-sm text-white">Generated Evidence Packages ({exportsList.length})</h3>

        <div className="space-y-3">
          {exportsList.map((exp) => (
            <div
              key={exp.export_id}
              className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 flex justify-between items-center text-xs space-y-1"
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-cyan-400">{exp.export_id}</span>
                  <span className="px-2 py-0.5 rounded text-[10px] uppercase bg-slate-950 border border-slate-800 text-slate-300">
                    Scope: {exp.scope_reference}
                  </span>
                  <span className="text-slate-500 text-[11px]">{new Date(exp.created_at).toLocaleString()}</span>
                </div>
                <div className="text-slate-400 text-[11px] font-mono">
                  SHA-256 Checksum: <span className="text-slate-200">{exp.checksum}</span>
                </div>
              </div>

              {exp.download_url && (
                <a
                  href={exp.download_url}
                  download
                  className="px-3 py-1.5 rounded bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-400 border border-cyan-500/30 font-bold flex items-center gap-1.5 transition"
                >
                  <Download className="w-3.5 h-3.5" /> Download Package
                </a>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
