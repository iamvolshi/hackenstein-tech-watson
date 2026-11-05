import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { ChevronLeft, Save, RefreshCw, Cpu } from 'lucide-react';

export const RuntimeEditView: React.FC = () => {
  const { runtimeId } = useParams<{ runtimeId: string }>();
  const navigate = useNavigate();
  const [runtime, setRuntime] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formData, setFormData] = useState<any>({});

  useEffect(() => {
    if (!runtimeId) return;
    const fetchRuntime = async () => {
      setLoading(true);
      try {
        const res = await fetch(`/api/v1/runtimes/${runtimeId}`);
        if (!res.ok) {
          setError('Runtime not found');
          return;
        }
        const data = await res.json();
        setRuntime(data);
        setFormData({
          name: data.name || '',
          description: data.description || '',
          environment: data.environment || '',
          base_url: data.base_url || '',
          region: data.region || '',
          deployment_identifier: data.deployment_identifier || '',
          owner: data.owner || '',
        });
      } catch (err) {
        setError('Failed to load runtime');
        console.error(err);
      } finally {
        setLoading(false);
      }
    };
    fetchRuntime();
  }, [runtimeId]);

  const handleChange = (field: string, value: string) => {
    setFormData({ ...formData, [field]: value });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await fetch(`/api/v1/runtimes/${runtimeId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(formData),
      });
      if (res.ok) {
        navigate(`/runtimes/${runtimeId}`);
      } else {
        const data = await res.json();
        setError(data.error || 'Failed to save');
      }
    } catch (err) {
      setError('Failed to save runtime');
      console.error(err);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="p-6 space-y-4">
        <div className="flex items-center gap-2 text-cyan-400">
          <RefreshCw className="w-4 h-4 animate-spin" />
          <span className="text-sm font-mono text-slate-300">Loading runtime editor...</span>
        </div>
      </div>
    );
  }

  if (error || !runtime) {
    return (
      <div className="p-6 space-y-4">
        <div className="p-4 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-sm font-mono">
          {error || 'Runtime not found'}
        </div>
        <button
          onClick={() => navigate('/runtimes')}
          className="flex items-center gap-2 px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono"
        >
          <ChevronLeft className="w-4 h-4" />
          Back to Runtime Registry
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2 text-xs font-mono text-slate-400">
        <Link to="/runtimes" className="hover:text-cyan-400 transition">
          Runtime Registry
        </Link>
        <ChevronLeft className="w-3 h-3" />
        <Link
          to={`/runtimes/${runtimeId}`}
          className="hover:text-cyan-400 transition"
        >
          {runtime.name}
        </Link>
        <ChevronLeft className="w-3 h-3" />
        <span className="text-cyan-400">Edit</span>
      </div>

      <form onSubmit={handleSave} className="space-y-6">
        <div className="bg-slate-900/50 border border-slate-800 rounded-lg p-6">
          <div className="flex items-center gap-3 mb-4">
            <Cpu className="w-5 h-5 text-cyan-400" />
            <h2 className="text-lg font-bold font-mono text-white">Edit Runtime</h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="space-y-1">
              <label className="text-xs font-mono text-slate-500 uppercase">Runtime Name *</label>
              <input
                type="text"
                required
                value={formData.name}
                onChange={(e) => handleChange('name', e.target.value)}
                className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-700 text-white text-sm font-mono focus:outline-none focus:border-cyan-500"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-mono text-slate-500 uppercase">Runtime ID (read-only)</label>
              <input
                type="text"
                value={runtime.runtime_id}
                disabled
                className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-700 text-slate-400 text-sm font-mono"
              />
            </div>
          </div>

          <div className="mt-4 space-y-1">
            <label className="text-xs font-mono text-slate-500 uppercase">Description</label>
            <input
              type="text"
              value={formData.description}
              onChange={(e) => handleChange('description', e.target.value)}
              className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-700 text-white text-sm font-mono focus:outline-none focus:border-cyan-500"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-4">
            <div className="space-y-1">
              <label className="text-xs font-mono text-slate-500 uppercase">Environment</label>
              <input
                type="text"
                value={formData.environment}
                onChange={(e) => handleChange('environment', e.target.value)}
                className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-700 text-white text-sm font-mono focus:outline-none focus:border-cyan-500"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-mono text-slate-500 uppercase">Base URL</label>
              <input
                type="url"
                value={formData.base_url}
                onChange={(e) => handleChange('base_url', e.target.value)}
                className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-700 text-white text-sm font-mono focus:outline-none focus:border-cyan-500"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-mono text-slate-500 uppercase">Region</label>
              <input
                type="text"
                value={formData.region}
                onChange={(e) => handleChange('region', e.target.value)}
                className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-700 text-white text-sm font-mono focus:outline-none focus:border-cyan-500"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-mono text-slate-500 uppercase">Deployment ID</label>
              <input
                type="text"
                value={formData.deployment_identifier}
                onChange={(e) => handleChange('deployment_identifier', e.target.value)}
                className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-700 text-white text-sm font-mono focus:outline-none focus:border-cyan-500"
              />
            </div>

            <div className="space-y-1 md:col-span-2">
              <label className="text-xs font-mono text-slate-500 uppercase">Owner</label>
              <input
                type="text"
                value={formData.owner}
                onChange={(e) => handleChange('owner', e.target.value)}
                className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-700 text-white text-sm font-mono focus:outline-none focus:border-cyan-500"
              />
            </div>
          </div>
        </div>

        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={() => navigate(`/runtimes/${runtimeId}`)}
            className="px-4 py-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm font-mono"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={saving}
            className="flex items-center gap-2 px-4 py-2 rounded bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-sm font-mono disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Saving...' : 'Save Changes'}
          </button>
        </div>
      </form>
    </div>
  );
};
