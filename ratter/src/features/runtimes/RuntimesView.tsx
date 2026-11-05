import React, { useState, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Cpu, Plus, CheckCircle2, ShieldAlert, Key, Globe, Activity, 
  RefreshCw, AlertTriangle, XCircle, Clock, TrendingUp, 
  TrendingDown, MinusCircle, PlusCircle, Search, Filter, 
  MoreVertical, ChevronRight, Signal, Link2
} from 'lucide-react';
import { Runtime, RuntimeStatus, RuntimeType, TelemetryHealthState, SignatureState, SequenceState } from '../../types.js';

// Status indicators
const StatusIndicator: React.FC<{ status: RuntimeStatus }> = ({ status }) => {
  const config = {
    connected: { icon: CheckCircle2, color: 'text-emerald-400', bg: 'bg-emerald-500/10', label: 'Connected' },
    degraded: { icon: AlertTriangle, color: 'text-amber-400', bg: 'bg-amber-500/10', label: 'Degraded' },
    disconnected: { icon: XCircle, color: 'text-red-400', bg: 'bg-red-500/10', label: 'Disconnected' },
    never_connected: { icon: MinusCircle, color: 'text-slate-400', bg: 'bg-slate-500/10', label: 'Never Connected' },
    disabled: { icon: XCircle, color: 'text-slate-500', bg: 'bg-slate-500/10', label: 'Disabled' },
    unknown: { icon: Signal, color: 'text-slate-400', bg: 'bg-slate-500/10', label: 'Unknown' },
  };
  
  const { icon: Icon, color, bg, label } = config[status] || config.unknown;
  
  return (
    <span className={`flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold ${bg} ${color}`}>
      <Icon className="w-3 h-3" />
      {label}
    </span>
  );
};

// Health badges
const HealthBadge: React.FC<{ label: string; state: TelemetryHealthState | SignatureState | SequenceState }> = ({ label, state }) => {
  const config: Record<string, { color: string; bg: string }> = {
    healthy: { color: 'text-emerald-400', bg: 'bg-emerald-500/10' },
    verified: { color: 'text-emerald-400', bg: 'bg-emerald-500/10' },
    continuous: { color: 'text-emerald-400', bg: 'bg-emerald-500/10' },
    delayed: { color: 'text-amber-400', bg: 'bg-amber-500/10' },
    backlogged: { color: 'text-orange-400', bg: 'bg-orange-500/10' },
    partial: { color: 'text-amber-400', bg: 'bg-amber-500/10' },
    gap_detected: { color: 'text-red-400', bg: 'bg-red-500/10' },
    out_of_order: { color: 'text-red-400', bg: 'bg-red-500/10' },
    invalid: { color: 'text-red-400', bg: 'bg-red-500/10' },
    unsigned: { color: 'text-slate-400', bg: 'bg-slate-500/10' },
    unsupported: { color: 'text-slate-500', bg: 'bg-slate-500/10' },
    paused: { color: 'text-slate-400', bg: 'bg-slate-500/10' },
    unavailable: { color: 'text-slate-500', bg: 'bg-slate-500/10' },
    unknown: { color: 'text-slate-400', bg: 'bg-slate-500/10' },
  };
  
  const { color, bg } = config[state] || config.unknown;
  
  return (
    <span className={`px-2 py-0.5 rounded text-[10px] font-mono ${bg} ${color}`}>
      {label}: {state}
    </span>
  );
};

// Runtime type labels
const RuntimeTypeLabel: React.FC<{ type: RuntimeType }> = ({ type }) => {
  const labels: Record<RuntimeType, string> = {
    sherlock: 'SHERLOCK',
    archengine: 'ARCHEngine',
    chimera: 'CHIMERA',
    control_tower: 'CONTROL TOWER',
    external_agent: 'External Agent',
    customer_runtime: 'Customer Runtime',
    simulator: 'Simulator',
    test_harness: 'Test Harness',
    behavioral_runtime: 'Behavioral Runtime',
    agent_runtime: 'Agent Runtime',
    unknown: 'Unknown',
  };
  
  return (
    <span className="text-xs font-mono text-slate-300">
      {labels[type] || type}
    </span>
  );
};

// Time ago display
const TimeAgo: React.FC<{ timestamp?: string }> = ({ timestamp }) => {
  if (!timestamp) return <span className="text-slate-500 text-xs font-mono">Never</span>;
  
  const date = new Date(timestamp);
  const now = new Date();
  const seconds = Math.floor((now.getTime() - date.getTime()) / 1000);
  
  if (seconds < 60) {
    return <span className="text-emerald-400 text-xs font-mono">{seconds}s ago</span>;
  } else if (seconds < 3600) {
    const minutes = Math.floor(seconds / 60);
    return <span className="text-amber-400 text-xs font-mono">{minutes}m ago</span>;
  } else if (seconds < 86400) {
    const hours = Math.floor(seconds / 3600);
    return <span className="text-orange-400 text-xs font-mono">{hours}h ago</span>;
  } else {
    const days = Math.floor(seconds / 86400);
    return <span className="text-red-400 text-xs font-mono">{days}d ago</span>;
  }
};

// Runtime Card Component
interface RuntimeCardProps {
  runtime: any;
  onRefresh: () => void;
}

const RuntimeCard: React.FC<RuntimeCardProps> = ({ runtime, onRefresh }) => {
  const navigate = useNavigate();
  const [showMenu, setShowMenu] = useState(false);
  
  const activity = runtime.activity_summary || {};
  const health = runtime.health_metrics || {};
  
  const handleViewRuntime = () => {
    navigate(`/runtimes/${runtime.runtime_id}`);
  };
  
  const handleFilter = (type: string) => {
    const routes: Record<string, string> = {
      live: '/live',
      events: '/events',
      sessions: '/sessions',
      alerts: '/alerts',
    };
    const route = routes[type] ?? '/';
    navigate(`${route}?runtime=${runtime.runtime_id}`);
  };
  
  return (
    <div className="p-5 rounded-lg bg-slate-900/50 border border-slate-800 space-y-4 hover:border-slate-700 transition group">
      {/* Header */}
      <div className="flex justify-between items-start">
        <div className="flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            <h3 className="font-mono text-sm font-bold text-white">{runtime.name}</h3>
            <StatusIndicator status={runtime.connection_status || runtime.status || 'unknown'} />
          </div>
          <div className="flex items-center gap-3 mt-1">
            <RuntimeTypeLabel type={runtime.runtime_type || 'unknown'} />
            <span className="text-xs text-slate-500 font-mono">{runtime.environment}</span>
            {runtime.region && <span className="text-xs text-slate-500 font-mono">{runtime.region}</span>}
          </div>
        </div>
        
        <div className="relative">
          <button
            onClick={() => setShowMenu(!showMenu)}
            className="p-1.5 rounded hover:bg-slate-800 text-slate-400 transition"
          >
            <MoreVertical className="w-4 h-4" />
          </button>
          {showMenu && (
            <div className="absolute right-0 top-full mt-1 w-48 bg-slate-900 border border-slate-800 rounded-lg shadow-lg z-50">
              <button
                onClick={handleViewRuntime}
                className="w-full px-3 py-2 text-left text-xs font-mono text-slate-200 hover:bg-slate-800 flex items-center gap-2"
              >
                <ChevronRight className="w-3 h-3" />
                View Details
              </button>
              <button
                onClick={() => handleFilter('live')}
                className="w-full px-3 py-2 text-left text-xs font-mono text-slate-200 hover:bg-slate-800 flex items-center gap-2"
              >
                <Signal className="w-3 h-3" />
                Live Stream
              </button>
              <button
                onClick={() => handleFilter('events')}
                className="w-full px-3 py-2 text-left text-xs font-mono text-slate-200 hover:bg-slate-800 flex items-center gap-2"
              >
                <Activity className="w-3 h-3" />
                Events
              </button>
              <button
                onClick={() => handleFilter('sessions')}
                className="w-full px-3 py-2 text-left text-xs font-mono text-slate-200 hover:bg-slate-800 flex items-center gap-2"
              >
                <Globe className="w-3 h-3" />
                Sessions
              </button>
              <button
                onClick={() => handleFilter('alerts')}
                className="w-full px-3 py-2 text-left text-xs font-mono text-slate-200 hover:bg-slate-800 flex items-center gap-2"
              >
                <AlertTriangle className="w-3 h-3" />
                Alerts
              </button>
            </div>
          )}
        </div>
      </div>
      
      {/* Metrics Row */}
      <div className="grid grid-cols-4 gap-3">
        <div className="bg-slate-950 p-3 rounded border border-slate-800">
          <div className="text-[10px] text-slate-500 font-mono uppercase">Events Today</div>
          <div className="text-lg font-mono font-bold text-cyan-400">{activity.events_received_today || 0}</div>
        </div>
        <div className="bg-slate-950 p-3 rounded border border-slate-800">
          <div className="text-[10px] text-slate-500 font-mono uppercase">Active Sessions</div>
          <div className="text-lg font-mono font-bold text-emerald-400">{activity.active_sessions || 0}</div>
        </div>
        <div className="bg-slate-950 p-3 rounded border border-slate-800">
          <div className="text-[10px] text-slate-500 font-mono uppercase">Open Alerts</div>
          <div className="text-lg font-mono font-bold text-red-400">{activity.open_alerts || 0}</div>
        </div>
        <div className="bg-slate-950 p-3 rounded border border-slate-800">
          <div className="text-[10px] text-slate-500 font-mono uppercase">Receipt Delay</div>
          <div className="text-lg font-mono font-bold text-amber-400">
            {health.average_receipt_delay_ms ? `${health.average_receipt_delay_ms}ms` : 'N/A'}
          </div>
        </div>
      </div>
      
      {/* Health Status */}
      <div className="flex flex-wrap gap-1.5">
        <HealthBadge label="Telemetry" state={runtime.telemetry_health || 'unknown'} />
        <HealthBadge label="Signatures" state={runtime.signature_status || 'unknown'} />
        <HealthBadge label="Sequence" state={runtime.sequence_status || 'unknown'} />
      </div>
      
      {/* Footer */}
      <div className="flex justify-between items-center text-[10px] font-mono text-slate-500 pt-2 border-t border-slate-800">
        <div className="flex items-center gap-4">
          <span>Last Heartbeat: <TimeAgo timestamp={runtime.last_heartbeat_at} /></span>
          <span>Last Event: <TimeAgo timestamp={runtime.last_event_at} /></span>
        </div>
        <div className="flex items-center gap-4">
          <span>Protocol: {runtime.active_protocol_version || 'N/A'}</span>
          <span>Schema: {runtime.active_event_schema_version || 'N/A'}</span>
        </div>
      </div>
      
      {/* Quick Actions */}
      <button
        onClick={handleViewRuntime}
        className="w-full flex items-center justify-center gap-2 py-2.5 rounded bg-cyan-500/10 border border-cyan-500/30 text-cyan-400 text-xs font-mono font-medium hover:bg-cyan-500/20 transition"
      >
        <ChevronRight className="w-4 h-4" />
        Open Runtime Detail
      </button>
    </div>
  );
};

// Empty State
const EmptyState: React.FC<{ onRegister: () => void }> = ({ onRegister }) => (
  <div className="text-center py-12">
    <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-slate-900 border border-slate-800 flex items-center justify-center">
      <Cpu className="w-8 h-8 text-slate-500" />
    </div>
    <h3 className="text-lg font-bold font-mono text-white mb-2">No External Runtimes Registered</h3>
    <p className="text-sm text-slate-400 mb-4">
      RATTER observes public operational telemetry and declared capabilities.
    </p>
    <button
      onClick={onRegister}
      className="flex items-center gap-2 px-4 py-2 rounded bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-sm font-mono"
    >
      <Plus className="w-4 h-4" />
      Register New Runtime
    </button>
  </div>
);

// Filter Bar
interface FilterBarProps {
  filters: {
    status: RuntimeStatus[];
    runtime_type: RuntimeType[];
    environment: string[];
    search: string;
  };
  onFilterChange: (filters: any) => void;
  runtimeCount: number;
}

const FilterBar: React.FC<FilterBarProps> = ({ filters, onFilterChange, runtimeCount }) => {
  const statusOptions: RuntimeStatus[] = ['connected', 'degraded', 'disconnected', 'never_connected', 'disabled', 'unknown'];
  const typeOptions: RuntimeType[] = ['sherlock', 'archengine', 'chimera', 'control_tower', 'external_agent', 'customer_runtime', 'simulator', 'test_harness', 'behavioral_runtime', 'agent_runtime', 'unknown'];
  const envOptions = ['production', 'staging', 'development', 'evaluation', 'testing'];
  
  return (
    <div className="flex flex-wrap items-center gap-4 p-4 rounded-lg bg-slate-900/50 border border-slate-800">
      <div className="flex items-center gap-2">
        <Search className="w-4 h-4 text-slate-400" />
        <input
          type="text"
          placeholder="Search runtimes..."
          value={filters.search}
          onChange={(e) => onFilterChange({ ...filters, search: e.target.value })}
          className="px-3 py-1.5 rounded bg-slate-950 border border-slate-800 text-white text-sm font-mono focus:outline-none focus:border-cyan-500 w-64"
        />
      </div>
      
      <div className="flex items-center gap-2">
        <Filter className="w-4 h-4 text-slate-400" />
        <select
          value={filters.status.length > 0 ? 'custom' : 'all'}
          onChange={(e) => {
            if (e.target.value === 'all') {
              onFilterChange({ ...filters, status: [] });
            }
          }}
          className="px-3 py-1.5 rounded bg-slate-950 border border-slate-800 text-white text-sm font-mono"
        >
          <option value="all">All Statuses</option>
          <option value="custom">Filter by Status</option>
        </select>
      </div>
      
      <div className="flex items-center gap-2">
        <Cpu className="w-4 h-4 text-slate-400" />
        <select
          value={filters.runtime_type.length > 0 ? 'custom' : 'all'}
          onChange={(e) => {
            if (e.target.value === 'all') {
              onFilterChange({ ...filters, runtime_type: [] });
            }
          }}
          className="px-3 py-1.5 rounded bg-slate-950 border border-slate-800 text-white text-sm font-mono"
        >
          <option value="all">All Types</option>
          <option value="custom">Filter by Type</option>
        </select>
      </div>
      
      <div className="flex items-center gap-2">
        <Globe className="w-4 h-4 text-slate-400" />
        <select
          value={filters.environment.length > 0 ? 'custom' : 'all'}
          onChange={(e) => {
            if (e.target.value === 'all') {
              onFilterChange({ ...filters, environment: [] });
            }
          }}
          className="px-3 py-1.5 rounded bg-slate-950 border border-slate-800 text-white text-sm font-mono"
        >
          <option value="all">All Environments</option>
          <option value="custom">Filter by Environment</option>
        </select>
      </div>
      
      <div className="ml-auto">
        <span className="text-xs font-mono text-slate-400">
          {runtimeCount} runtime{runtimeCount !== 1 ? 's' : ''} registered
        </span>
      </div>
    </div>
  );
};

// Main Component
interface RuntimesViewProps {
  runtimes: Runtime[];
  onRefresh: () => void;
}

export const RuntimesView: React.FC<RuntimesViewProps> = ({ runtimes, onRefresh }) => {
  const [showRegisterModal, setShowRegisterModal] = useState(false);
  const [filters, setFilters] = useState({
    status: [] as RuntimeStatus[],
    runtime_type: [] as RuntimeType[],
    environment: [] as string[],
    search: '',
  });
  
  // Filter runtimes
  const filteredRuntimes = useMemo(() => {
    return runtimes
      .filter(runtime => {
        // Search filter
        if (filters.search) {
          const searchLower = filters.search.toLowerCase();
          const nameMatch = runtime.name?.toLowerCase().includes(searchLower);
          const idMatch = runtime.runtime_id?.toLowerCase().includes(searchLower);
          const typeMatch = runtime.runtime_type?.toLowerCase().includes(searchLower);
          const descMatch = runtime.description?.toLowerCase().includes(searchLower);
          if (!nameMatch && !idMatch && !typeMatch && !descMatch) return false;
        }
        
        // Status filter
        if (filters.status.length > 0) {
          const runtimeStatus = runtime.connection_status || runtime.status || 'unknown';
          if (!filters.status.includes(runtimeStatus as RuntimeStatus)) return false;
        }
        
        // Type filter
        if (filters.runtime_type.length > 0) {
          if (!filters.runtime_type.includes(runtime.runtime_type as RuntimeType)) return false;
        }
        
        // Environment filter
        if (filters.environment.length > 0) {
          if (!filters.environment.includes(runtime.environment)) return false;
        }
        
        return true;
      })
      .sort((a, b) => {
        // Sort by status priority (attention-required first)
        const statusPriority: Record<string, number> = {
          disconnected: 0,
          degraded: 1,
          never_connected: 2,
          unknown: 3,
          connected: 4,
          disabled: 5,
        };
        const aStatus = a.connection_status || a.status || 'unknown';
        const bStatus = b.connection_status || b.status || 'unknown';
        return (statusPriority[aStatus] ?? 99) - (statusPriority[bStatus] ?? 99);
      });
  }, [runtimes, filters]);
  
  // Form state
  const [formData, setFormData] = useState({
    name: '',
    runtime_id: '',
    description: '',
    runtime_type: 'sherlock' as RuntimeType,
    environment: 'production' as const,
    tenant_id: '',
    base_url: '',
    region: '',
    deployment_identifier: '',
    owner: '',
    protocol_versions: ['v1.0.0'],
    active_protocol_version: 'v1.0.0',
    event_schema_versions: ['1.0'],
    active_event_schema_version: '1.0',
    capabilities: {} as any,
    heartbeat_supported: true,
    heartbeat_interval_seconds: 30,
  });
  
  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await fetch('/api/v1/runtimes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(formData),
      });
      if (res.ok) {
        setShowRegisterModal(false);
        setFormData({
          name: '',
          runtime_id: '',
          description: '',
          runtime_type: 'sherlock',
          environment: 'production',
          tenant_id: '',
          base_url: '',
          region: '',
          deployment_identifier: '',
          owner: '',
          protocol_versions: ['v1.0.0'],
          active_protocol_version: 'v1.0.0',
          event_schema_versions: ['1.0'],
          active_event_schema_version: '1.0',
          capabilities: {},
          heartbeat_supported: true,
          heartbeat_interval_seconds: 30,
        });
        onRefresh();
      }
    } catch (err) {
      console.error(err);
    }
  };
  
  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-bold font-mono text-white flex items-center gap-2">
            <Cpu className="w-5 h-5 text-cyan-400" />
            Runtime Registry
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Operational directory of all external runtimes connected to RATTER
          </p>
        </div>

        <button
          onClick={() => setShowRegisterModal(true)}
          className="flex items-center gap-2 px-3 py-1.5 rounded bg-cyan-500/10 border border-cyan-500/30 text-cyan-400 text-xs font-mono font-medium hover:bg-cyan-500/20 transition"
        >
          <Plus className="w-4 h-4" />
          Register New Runtime
        </button>
      </div>

      {/* Guardrail Affirmation Box */}
      <div className="p-4 rounded-lg bg-slate-900/50 border border-slate-800 text-xs text-slate-300 space-y-1 font-mono">
        <div className="flex items-center gap-2 text-cyan-400 font-bold uppercase tracking-wider text-[11px]">
          <ShieldAlert className="w-4 h-4 text-cyan-400" />
          Runtime Trust Boundary
        </div>
        <p className="text-slate-400 font-sans">
          RATTER observes public operational telemetry and declared capabilities. It does not request, import, reverse-engineer, or store proprietary runtime algorithms, hidden prompts, weight configurations, or private behavioral state transition logic.
        </p>
      </div>

      {/* Filter Bar */}
      <FilterBar
        filters={filters}
        onFilterChange={setFilters}
        runtimeCount={runtimes.length}
      />

      {/* Runtime Cards Grid */}
      {filteredRuntimes.length === 0 ? (
        <EmptyState onRegister={() => setShowRegisterModal(true)} />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {filteredRuntimes.map((rt) => (
            <RuntimeCard key={rt.runtime_id} runtime={rt} onRefresh={onRefresh} />
          ))}
        </div>
      )}

      {/* Register Modal */}
      {showRegisterModal && (
        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 font-mono">
          <div className="bg-slate-900 border border-slate-800 rounded-lg max-w-2xl w-full p-6 space-y-4 shadow-2xl overflow-y-auto max-h-[90vh]">
            <div className="flex justify-between items-center">
              <h3 className="text-sm font-bold font-mono text-white flex items-center gap-2">
                <Cpu className="w-4 h-4 text-cyan-400" />
                Register External Runtime
              </h3>
              <button
                onClick={() => setShowRegisterModal(false)}
                className="p-1 rounded hover:bg-slate-800 text-slate-400"
              >
                <XCircle className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleRegister} className="space-y-4 text-xs font-mono">
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1">
                  <label className="text-slate-400">Runtime Name *</label>
                  <input
                    type="text"
                    required
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    placeholder="e.g. SHERLOCK Production"
                    className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-cyan-500"
                  />
                </div>
                
                <div className="space-y-1">
                  <label className="text-slate-400">Runtime ID</label>
                  <input
                    type="text"
                    value={formData.runtime_id}
                    onChange={(e) => setFormData({ ...formData, runtime_id: e.target.value })}
                    placeholder="Auto-generated if empty"
                    className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-cyan-500"
                  />
                </div>
              </div>

              <div className="space-y-1">
                <label className="text-slate-400">Description</label>
                <input
                  type="text"
                  value={formData.description}
                  onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                  placeholder="e.g. External investigative runtime for behavioral analysis"
                  className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1">
                  <label className="text-slate-400">Runtime Type *</label>
                  <select
                    value={formData.runtime_type}
                    onChange={(e) => setFormData({ ...formData, runtime_type: e.target.value as RuntimeType })}
                    className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none"
                  >
                    <option value="sherlock">SHERLOCK</option>
                    <option value="archengine">ARCHEngine</option>
                    <option value="chimera">CHIMERA</option>
                    <option value="control_tower">CONTROL TOWER</option>
                    <option value="external_agent">External Agent</option>
                    <option value="customer_runtime">Customer Runtime</option>
                    <option value="simulator">Simulator</option>
                    <option value="test_harness">Test Harness</option>
                    <option value="behavioral_runtime">Behavioral Runtime</option>
                    <option value="agent_runtime">Agent Runtime</option>
                    <option value="unknown">Unknown</option>
                  </select>
                </div>
                
                <div className="space-y-1">
                  <label className="text-slate-400">Environment *</label>
                  <select
                    value={formData.environment}
                    onChange={(e) => setFormData({ ...formData, environment: e.target.value as any })}
                    className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none"
                  >
                    <option value="production">Production</option>
                    <option value="staging">Staging</option>
                    <option value="development">Development</option>
                    <option value="evaluation">Evaluation</option>
                    <option value="testing">Testing</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1">
                  <label className="text-slate-400">Base URL</label>
                  <input
                    type="url"
                    value={formData.base_url}
                    onChange={(e) => setFormData({ ...formData, base_url: e.target.value })}
                    placeholder="https://runtime-node.internal:8443"
                    className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-cyan-500"
                  />
                </div>
                
                <div className="space-y-1">
                  <label className="text-slate-400">Region</label>
                  <input
                    type="text"
                    value={formData.region}
                    onChange={(e) => setFormData({ ...formData, region: e.target.value })}
                    placeholder="us-west1"
                    className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-cyan-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1">
                  <label className="text-slate-400">Deployment ID</label>
                  <input
                    type="text"
                    value={formData.deployment_identifier}
                    onChange={(e) => setFormData({ ...formData, deployment_identifier: e.target.value })}
                    placeholder="sherlock-prod-v2.4.1"
                    className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-cyan-500"
                  />
                </div>
                
                <div className="space-y-1">
                  <label className="text-slate-400">Owner</label>
                  <input
                    type="text"
                    value={formData.owner}
                    onChange={(e) => setFormData({ ...formData, owner: e.target.value })}
                    placeholder="Acme Defense & Research"
                    className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-cyan-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1">
                  <label className="text-slate-400">Protocol Version</label>
                  <input
                    type="text"
                    value={formData.active_protocol_version}
                    onChange={(e) => setFormData({ 
                      ...formData, 
                      active_protocol_version: e.target.value,
                      protocol_versions: [e.target.value]
                    })}
                    placeholder="v1.0.0"
                    className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-cyan-500"
                  />
                </div>
                
                <div className="space-y-1">
                  <label className="text-slate-400">Event Schema Version</label>
                  <input
                    type="text"
                    value={formData.active_event_schema_version}
                    onChange={(e) => setFormData({ 
                      ...formData, 
                      active_event_schema_version: e.target.value,
                      event_schema_versions: [e.target.value]
                    })}
                    placeholder="1.0"
                    className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-800 text-white focus:outline-none focus:border-cyan-500"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowRegisterModal(false)}
                  className="px-4 py-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold"
                >
                  Register Runtime
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
