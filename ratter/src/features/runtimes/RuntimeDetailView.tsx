import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  Cpu, ChevronLeft, CheckCircle2, AlertTriangle, XCircle, 
  MinusCircle, Signal, Clock, Activity, Globe, ShieldAlert,
  Key, Link2, RefreshCw, MoreVertical, ChevronRight, 
  TrendingUp, TrendingDown, FileText, Command, Users,
  Heart,   Hash, AlertCircle
} from 'lucide-react';
import { Runtime, RuntimeStatus, TelemetryHealthState, SignatureState, SequenceState, RuntimeCapabilities } from '../../types.js';

// Status Badge
const StatusBadge: React.FC<{ status: RuntimeStatus }> = ({ status }) => {
  const config = {
    connected: { color: 'text-emerald-400', bg: 'bg-emerald-500/10', label: 'Connected', icon: CheckCircle2 },
    degraded: { color: 'text-amber-400', bg: 'bg-amber-500/10', label: 'Degraded', icon: AlertTriangle },
    disconnected: { color: 'text-red-400', bg: 'bg-red-500/10', label: 'Disconnected', icon: XCircle },
    never_connected: { color: 'text-slate-400', bg: 'bg-slate-500/10', label: 'Never Connected', icon: MinusCircle },
    disabled: { color: 'text-slate-500', bg: 'bg-slate-500/10', label: 'Disabled', icon: XCircle },
    unknown: { color: 'text-slate-400', bg: 'bg-slate-500/10', label: 'Unknown', icon: Signal },
  };
  
  const { color, bg, label, icon: Icon } = config[status] || config.unknown;
  
  return (
    <span className={`flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-mono font-semibold ${bg} ${color}`}>
      <Icon className="w-3.5 h-3.5" />
      {label}
    </span>
  );
};

// Health Badge
const HealthBadge: React.FC<{ label: string; state: TelemetryHealthState | SignatureState | SequenceState }> = ({ label, state }) => {
  const config: Record<string, { color: string; bg: string; icon: any }> = {
    healthy: { color: 'text-emerald-400', bg: 'bg-emerald-500/10', icon: CheckCircle2 },
    verified: { color: 'text-emerald-400', bg: 'bg-emerald-500/10', icon: ShieldAlert },
    continuous: { color: 'text-emerald-400', bg: 'bg-emerald-500/10', icon: Link2 },
    delayed: { color: 'text-amber-400', bg: 'bg-amber-500/10', icon: Clock },
    backlogged: { color: 'text-orange-400', bg: 'bg-orange-500/10', icon: AlertCircle },
    partial: { color: 'text-amber-400', bg: 'bg-amber-500/10', icon: Hash },
    gap_detected: { color: 'text-red-400', bg: 'bg-red-500/10', icon: XCircle },
    out_of_order: { color: 'text-red-400', bg: 'bg-red-500/10', icon: Signal },
    invalid: { color: 'text-red-400', bg: 'bg-red-500/10', icon: XCircle },
    unsigned: { color: 'text-slate-400', bg: 'bg-slate-500/10', icon: MinusCircle },
    unsupported: { color: 'text-slate-500', bg: 'bg-slate-500/10', icon: XCircle },
    paused: { color: 'text-slate-400', bg: 'bg-slate-500/10', icon: Signal },
    unavailable: { color: 'text-slate-500', bg: 'bg-slate-500/10', icon: XCircle },
    unknown: { color: 'text-slate-400', bg: 'bg-slate-500/10', icon: Signal },
  };
  
  const { color, bg, icon: Icon } = config[state] || config.unknown;
  
  return (
    <span className={`flex items-center gap-1.5 px-2.5 py-1 rounded text-[11px] font-mono ${bg} ${color}`}>
      <Icon className="w-3.5 h-3.5" />
      {label}: {state}
    </span>
  );
};

// Section Header
const SectionHeader: React.FC<{ title: string; icon: any }> = ({ title, icon: Icon }) => (
  <h3 className="text-sm font-bold font-mono text-white flex items-center gap-2 mb-4">
    <Icon className="w-4 h-4 text-cyan-400" />
    {title}
  </h3>
);

// Metric Card
const MetricCard: React.FC<{ label: string; value: string | number; icon: any; color?: string }> = ({ label, value, icon: Icon, color = 'text-slate-200' }) => (
  <div className="bg-slate-950 p-3 rounded border border-slate-800">
    <div className="flex items-center gap-2 mb-1">
      <Icon className="w-4 h-4 text-cyan-400" />
      <span className="text-[10px] text-slate-500 font-mono uppercase">{label}</span>
    </div>
    <div className={`text-xl font-mono font-bold ${color}`}>{value}</div>
  </div>
);

// Capability List
const CapabilityList: React.FC<{ capabilities: RuntimeCapabilities }> = ({ capabilities }) => {
  const allCategories = [
    'telemetry', 'sessions', 'jobs', 'exports', 'integrity', 
    'commands', 'approvals', 'policies', 'recovery', 'heartbeats',
    'causal_references', 'evaluation'
  ];
  
  return (
    <div className="space-y-4">
      {allCategories.map(category => {
        const categoryCaps = capabilities[category as keyof RuntimeCapabilities] || [];
        const hasCaps = categoryCaps.length > 0;
        
        return (
          <div key={category} className="space-y-2">
            <div className="flex items-center gap-2">
              <h4 className="text-[11px] font-semibold font-mono text-slate-300 uppercase">
                {category.replace('_', ' ')}
              </h4>
              <span className={`px-2 py-0.5 rounded text-[10px] font-mono ${
                hasCaps ? 'bg-emerald-500/10 text-emerald-400' : 'bg-slate-500/10 text-slate-500'
              }`}>
                {hasCaps ? 'Supported' : 'Not Supported'}
              </span>
            </div>
            {hasCaps && (
              <div className="flex flex-wrap gap-1.5 ml-4">
                {categoryCaps.map(cap => (
                  <span key={cap} className="px-2 py-0.5 rounded bg-slate-900 text-[11px] font-mono text-slate-300 border border-slate-800">
                    {cap}
                  </span>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};

// Event List Item
const EventListItem: React.FC<{ event: any }> = ({ event }) => {
  const severityColors: Record<string, string> = {
    debug: 'text-slate-500',
    info: 'text-cyan-400',
    notice: 'text-amber-400',
    warning: 'text-orange-400',
    error: 'text-red-400',
    critical: 'text-red-500',
  };
  
  const integrityColors: Record<string, string> = {
    verified: 'text-emerald-400',
    unverified: 'text-slate-500',
    invalid_hash: 'text-red-400',
    invalid_signature: 'text-red-400',
    broken_chain: 'text-red-500',
    sequence_gap: 'text-amber-400',
    duplicate: 'text-orange-400',
    out_of_order: 'text-orange-400',
    missing_reference: 'text-amber-400',
    verification_error: 'text-red-400',
  };
  
  const timeAgo = (timestamp: string) => {
    const date = new Date(timestamp);
    const now = new Date();
    const seconds = Math.floor((now.getTime() - date.getTime()) / 1000);
    
    if (seconds < 60) return `${seconds}s ago`;
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
    return `${Math.floor(seconds / 86400)}d ago`;
  };
  
  return (
    <div className="p-3 rounded border border-slate-800 hover:border-slate-700 transition group">
      <div className="flex justify-between items-start">
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-1">
            <span className={`text-xs font-mono ${severityColors[event.severity] || 'text-slate-400'}`}>
              {event.severity?.toUpperCase() || 'INFO'}
            </span>
            <span className="text-xs font-mono text-slate-400">{event.event_type}</span>
            <span className="text-xs font-mono text-slate-500">{event.event_category}</span>
          </div>
          <p className="text-sm font-mono text-slate-200">{event.public_summary}</p>
        </div>
        <div className="flex items-center gap-2">
          <span className={`text-[10px] font-mono ${integrityColors[event.integrity_status] || 'text-slate-500'}`}>
            {event.integrity_status}
          </span>
          <span className="text-[10px] font-mono text-slate-500">{timeAgo(event.received_at)}</span>
        </div>
      </div>
      {event.session_id && (
        <div className="mt-2">
          <span className="text-[10px] font-mono text-slate-500 uppercase">Session:</span>
          <Link to={`/sessions?sessionId=${event.session_id}`} className="text-[10px] font-mono text-cyan-400 ml-1 hover:underline">
            {event.session_id}
          </Link>
        </div>
      )}
    </div>
  );
};

// Alert List Item
const AlertListItem: React.FC<{ alert: any }> = ({ alert }) => {
  const severityColors: Record<string, string> = {
    info: 'text-cyan-400',
    warning: 'text-amber-400',
    error: 'text-red-400',
    critical: 'text-red-500',
  };
  
  const statusColors: Record<string, string> = {
    open: 'text-red-400',
    acknowledged: 'text-amber-400',
    investigating: 'text-orange-400',
    resolved: 'text-emerald-400',
    dismissed: 'text-slate-500',
  };
  
  return (
    <div className="p-3 rounded border border-slate-800 hover:border-slate-700 transition group">
      <div className="flex justify-between items-start">
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-1">
            <span className={`text-xs font-mono ${severityColors[alert.severity] || 'text-slate-400'}`}>
              {alert.severity?.toUpperCase() || 'INFO'}
            </span>
            <span className={`text-xs font-mono ${statusColors[alert.status] || 'text-slate-400'}`}>
              {alert.status?.toUpperCase() || 'OPEN'}
            </span>
            <span className="text-xs font-mono text-slate-400">{alert.alert_type}</span>
          </div>
          <p className="text-sm font-mono text-slate-200">{alert.title}</p>
          <p className="text-xs font-mono text-slate-400 mt-1">{alert.summary}</p>
        </div>
      </div>
      <div className="mt-2 text-[10px] font-mono text-slate-500">
        Detected: {new Date(alert.detected_at).toLocaleString()}
      </div>
    </div>
  );
};

// Main Component
export const RuntimeDetailView: React.FC = () => {
  const { runtimeId } = useParams<{ runtimeId: string }>();
  const navigate = useNavigate();
  const [runtime, setRuntime] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [recentEvents, setRecentEvents] = useState<any[]>([]);
  const [recentAlerts, setRecentAlerts] = useState<any[]>([]);
  const [recentSessions, setRecentSessions] = useState<any[]>([]);
  
  useEffect(() => {
    const fetchRuntimeDetail = async () => {
      try {
        setLoading(true);
        const res = await fetch(`/api/v1/runtimes/${runtimeId}`);
        if (!res.ok) {
          setError('Runtime not found');
          return;
        }
        const data = await res.json();
        setRuntime(data);
        
        // Fetch recent events
        const eventsRes = await fetch(`/api/v1/runtimes/${runtimeId}/events?limit=10`);
        if (eventsRes.ok) {
          const eventsData = await eventsRes.json();
          setRecentEvents(eventsData.events || []);
        }
        
        // Fetch recent alerts
        const alertsRes = await fetch(`/api/v1/runtimes/${runtimeId}/alerts?limit=10`);
        if (alertsRes.ok) {
          const alertsData = await alertsRes.json();
          setRecentAlerts(alertsData.alerts || []);
        }
        
        // Fetch recent sessions
        const sessionsRes = await fetch(`/api/v1/runtimes/${runtimeId}/sessions?limit=10`);
        if (sessionsRes.ok) {
          const sessionsData = await sessionsRes.json();
          setRecentSessions(sessionsData.sessions || []);
        }
      } catch (err) {
        setError('Failed to load runtime details');
        console.error(err);
      } finally {
        setLoading(false);
      }
    };
    
    if (runtimeId) {
      fetchRuntimeDetail();
    }
  }, [runtimeId]);
  
  if (loading) {
    return (
      <div className="p-6 space-y-4">
        <div className="flex items-center gap-2 text-cyan-400">
          <RefreshCw className="w-4 h-4 animate-spin" />
          <span className="text-sm font-mono text-slate-300">Loading runtime details...</span>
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
  
  // Calculate time ago
  const timeAgo = (timestamp?: string) => {
    if (!timestamp) return 'Never';
    const date = new Date(timestamp);
    const now = new Date();
    const seconds = Math.floor((now.getTime() - date.getTime()) / 1000);
    
    if (seconds < 60) return `${seconds}s ago`;
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
    return `${Math.floor(seconds / 86400)}d ago`;
  };
  
  const activity = runtime.activity_summary || {};
  const health = runtime.health_metrics || {};
  const trust = runtime.trust_metrics || {};
  
  return (
    <div className="space-y-6">
      {/* Breadcrumb */}
      <div className="flex items-center gap-2 text-xs font-mono text-slate-400">
        <Link to="/runtimes" className="hover:text-cyan-400 transition">
          Runtime Registry
        </Link>
        <ChevronRight className="w-3 h-3" />
        <span className="text-cyan-400">{runtime.name}</span>
      </div>
      
      {/* Header */}
      <div className="p-6 rounded-lg bg-slate-900/50 border border-slate-800">
        <div className="flex justify-between items-start">
          <div className="flex-1">
            <div className="flex items-center gap-3 mb-2">
              <Cpu className="w-6 h-6 text-cyan-400" />
              <h2 className="text-xl font-bold font-mono text-white">{runtime.name}</h2>
              <StatusBadge status={runtime.connection_status || 'unknown'} />
            </div>
            <p className="text-sm text-slate-400">{runtime.description}</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => navigate(`/runtimes/${runtime.runtime_id}/edit`)}
              className="px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono"
            >
              Edit
            </button>
            <button
              onClick={() => navigate('/runtimes')}
              className="px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono flex items-center gap-1.5"
            >
              <ChevronLeft className="w-3.5 h-3.5" />
              Back
            </button>
          </div>
        </div>
        
        {/* Runtime Identity */}
        <div className="mt-6 grid grid-cols-1 md:grid-cols-3 gap-6">
          <div>
            <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3">Runtime Identity</h4>
            <div className="space-y-2 text-sm font-mono">
              <div className="flex justify-between">
                <span className="text-slate-500">Runtime ID:</span>
                <span className="text-slate-200">{runtime.runtime_id}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Type:</span>
                <span className="text-slate-200">{runtime.runtime_type || 'unknown'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Environment:</span>
                <span className="text-slate-200">{runtime.environment}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Tenant:</span>
                <span className="text-slate-200">{runtime.tenant || runtime.tenant_id}</span>
              </div>
            </div>
          </div>
          
          <div>
            <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3">Registration</h4>
            <div className="space-y-2 text-sm font-mono">
              <div className="flex justify-between">
                <span className="text-slate-500">Registered:</span>
                <span className="text-slate-200">{new Date(runtime.registered_at).toLocaleString()}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Updated:</span>
                <span className="text-slate-200">{runtime.updated_at ? new Date(runtime.updated_at).toLocaleString() : 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Owner:</span>
                <span className="text-slate-200">{runtime.owner || 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Region:</span>
                <span className="text-slate-200">{runtime.region || 'N/A'}</span>
              </div>
            </div>
          </div>
          
          <div>
            <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3">Deployment</h4>
            <div className="space-y-2 text-sm font-mono">
              <div className="flex justify-between">
                <span className="text-slate-500">Deployment ID:</span>
                <span className="text-slate-200">{runtime.deployment_identifier || 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Base URL:</span>
                <span className="text-cyan-400 truncate">{runtime.base_url || 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Telemetry Source:</span>
                <span className="text-slate-200">{runtime.telemetry_source_type || 'N/A'}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
      
      {/* Connection Health Section */}
      <div className="p-6 rounded-lg bg-slate-900/50 border border-slate-800">
        <SectionHeader title="Connection Health" icon={Activity} />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div>
            <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3">Connection State</h4>
            <div className="space-y-3">
              <div className="flex items-center gap-3">
                <StatusBadge status={runtime.connection_status || 'unknown'} />
              </div>
              <div className="space-y-2 text-sm font-mono">
                <div className="flex justify-between">
                  <span className="text-slate-500">Last Heartbeat:</span>
                  <span className="text-slate-200">{timeAgo(runtime.last_heartbeat_at)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Last Event:</span>
                  <span className="text-slate-200">{timeAgo(runtime.last_event_at)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Disconnect Count:</span>
                  <span className="text-slate-200">{health.disconnect_count || 0}</span>
                </div>
              </div>
            </div>
          </div>
          
          <div>
            <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3">Event Metrics</h4>
            <div className="space-y-2 text-sm font-mono">
              <div className="flex justify-between">
                <span className="text-slate-500">Avg Receipt Delay:</span>
                <span className="text-slate-200">{health.average_receipt_delay_ms || 0}ms</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">P95 Receipt Delay:</span>
                <span className="text-slate-200">{health.p95_receipt_delay_ms || 0}ms</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Event Rate:</span>
                <span className="text-slate-200">{health.event_rate_per_minute || 0}/min</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Current Backlog:</span>
                <span className="text-slate-200">{health.current_backlog || 0}</span>
              </div>
            </div>
          </div>
          
          <div>
            <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3">Heartbeat</h4>
            <div className="space-y-2 text-sm font-mono">
              <div className="flex justify-between">
                <span className="text-slate-500">Supported:</span>
                <span className="text-slate-200">{runtime.heartbeat_supported ? 'Yes' : 'No'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Interval:</span>
                <span className="text-slate-200">{runtime.heartbeat_interval_seconds || 'N/A'}s</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Publisher State:</span>
                <span className="text-slate-200">{health.publisher_state || 'N/A'}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
      
      {/* Trust and Integrity Section */}
      <div className="p-6 rounded-lg bg-slate-900/50 border border-slate-800">
        <SectionHeader title="Trust and Integrity" icon={ShieldAlert} />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div>
            <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3">Signature Verification</h4>
            <div className="space-y-3">
              <HealthBadge label="Status" state={runtime.signature_status || 'unknown'} />
            </div>
            <div className="space-y-2 text-sm font-mono mt-3">
              <div className="flex justify-between">
                <span className="text-slate-500">Algorithm:</span>
                <span className="text-slate-200">{trust.signature_algorithm || 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Public Key ID:</span>
                <span className="text-slate-200">{trust.active_public_key_id || 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Verification Rate:</span>
                <span className="text-slate-200">{trust.signature_verification_rate ? (trust.signature_verification_rate * 100).toFixed(2) + '%' : 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Invalid Signatures:</span>
                <span className="text-slate-200">{trust.invalid_signature_count || 0}</span>
              </div>
            </div>
          </div>
          
          <div>
            <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3">Payload Integrity</h4>
            <div className="space-y-2 text-sm font-mono">
              <div className="flex justify-between">
                <span className="text-slate-500">Hash Verification Rate:</span>
                <span className="text-slate-200">{trust.payload_hash_verification_rate ? (trust.payload_hash_verification_rate * 100).toFixed(2) + '%' : 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Duplicate Events:</span>
                <span className="text-slate-200">{trust.duplicate_event_count || 0}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Unsupported Schemas:</span>
                <span className="text-slate-200">{trust.unsupported_schema_count || 0}</span>
              </div>
            </div>
          </div>
          
          <div>
            <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3">Sequence Integrity</h4>
            <div className="space-y-3">
              <HealthBadge label="State" state={runtime.sequence_status || 'unknown'} />
            </div>
            <div className="space-y-2 text-sm font-mono mt-3">
              <div className="flex justify-between">
                <span className="text-slate-500">Last Sequence #:</span>
                <span className="text-slate-200">{trust.last_sequence_number || 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Detected Gaps:</span>
                <span className="text-slate-200">{trust.detected_gaps?.length || 0}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
      
      {/* Protocol and Schema Section */}
      <div className="p-6 rounded-lg bg-slate-900/50 border border-slate-800">
        <SectionHeader title="Protocol and Schema" icon={Link2} />
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3">Protocol</h4>
            <div className="space-y-2 text-sm font-mono">
              <div className="flex justify-between">
                <span className="text-slate-500">Active Version:</span>
                <span className="text-slate-200">{runtime.active_protocol_version || 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Supported Versions:</span>
                <span className="text-slate-200">{runtime.protocol_versions?.join(', ') || 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Compatibility:</span>
                <span className="text-slate-200">{runtime.compatibility_status || 'N/A'}</span>
              </div>
            </div>
          </div>
          
          <div>
            <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3">Event Schema</h4>
            <div className="space-y-2 text-sm font-mono">
              <div className="flex justify-between">
                <span className="text-slate-500">Active Version:</span>
                <span className="text-slate-200">{runtime.active_event_schema_version || 'N/A'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Supported Versions:</span>
                <span className="text-slate-200">{runtime.event_schema_versions?.join(', ') || 'N/A'}</span>
              </div>
            </div>
            
            {runtime.command_schema_versions?.length > 0 && (
              <>
                <h4 className="text-[11px] font-semibold font-mono text-slate-500 uppercase mb-3 mt-4">Command Schema</h4>
                <div className="space-y-2 text-sm font-mono">
                  <div className="flex justify-between">
                    <span className="text-slate-500">Active Version:</span>
                    <span className="text-slate-200">{runtime.active_command_schema_version || 'N/A'}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Supported Versions:</span>
                    <span className="text-slate-200">{runtime.command_schema_versions?.join(', ') || 'N/A'}</span>
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
      
      {/* Activity Summary Section */}
      <div className="p-6 rounded-lg bg-slate-900/50 border border-slate-800">
        <SectionHeader title="Activity Summary" icon={Activity} />
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <MetricCard label="Events Today" value={activity.events_received_today || 0} icon={TrendingUp} color="text-cyan-400" />
          <MetricCard label="Events Last Hour" value={activity.events_received_last_hour || 0} icon={Clock} color="text-amber-400" />
          <MetricCard label="Active Sessions" value={activity.active_sessions || 0} icon={Globe} color="text-emerald-400" />
          <MetricCard label="Completed Sessions" value={activity.completed_sessions || 0} icon={CheckCircle2} color="text-emerald-400" />
          <MetricCard label="Failed Operations" value={activity.failed_operations || 0} icon={XCircle} color="text-red-400" />
          <MetricCard label="Warning Events" value={activity.warning_events || 0} icon={AlertTriangle} color="text-amber-400" />
          <MetricCard label="Critical Events" value={activity.critical_events || 0} icon={AlertCircle} color="text-red-400" />
          <MetricCard label="Open Alerts" value={activity.open_alerts || 0} icon={AlertCircle} color="text-red-400" />
          <MetricCard label="Pending Approvals" value={activity.pending_approvals || 0} icon={Users} color="text-amber-400" />
          <MetricCard label="Active Commands" value={activity.active_commands || 0} icon={Command} color="text-cyan-400" />
        </div>
      </div>
      
      {/* Capabilities Section */}
      <div className="p-6 rounded-lg bg-slate-900/50 border border-slate-800">
        <SectionHeader title="Capabilities" icon={Key} />
        <CapabilityList capabilities={runtime.capabilities || {}} />
      </div>
      
      {/* Recent Activity Section */}
      <div className="p-6 rounded-lg bg-slate-900/50 border border-slate-800">
        <SectionHeader title="Recent Events" icon={Activity} />
        {recentEvents.length === 0 ? (
          <p className="text-sm text-slate-500 font-mono">No recent events</p>
        ) : (
          <div className="space-y-2">
            {recentEvents.slice(0, 5).map(event => (
              <EventListItem key={event.event_id} event={event} />
            ))}
            {recentEvents.length > 5 && (
              <div className="pt-2">
                <button
                  onClick={() => navigate(`/events?runtime=${runtime.runtime_id}`)}
                  className="text-xs font-mono text-cyan-400 hover:underline"
                >
                  + {recentEvents.length - 5} more events
                </button>
              </div>
            )}
          </div>
        )}
      </div>
      
      {/* Recent Alerts Section */}
      <div className="p-6 rounded-lg bg-slate-900/50 border border-slate-800">
        <SectionHeader title="Recent Alerts" icon={AlertCircle} />
        {recentAlerts.length === 0 ? (
          <p className="text-sm text-slate-500 font-mono">No recent alerts</p>
        ) : (
          <div className="space-y-2">
            {recentAlerts.slice(0, 5).map(alert => (
              <AlertListItem key={alert.alert_id} alert={alert} />
            ))}
            {recentAlerts.length > 5 && (
              <div className="pt-2">
                <button
                  onClick={() => navigate(`/alerts?runtime=${runtime.runtime_id}`)}
                  className="text-xs font-mono text-cyan-400 hover:underline"
                >
                  + {recentAlerts.length - 5} more alerts
                </button>
              </div>
            )}
          </div>
        )}
      </div>
      
      {/* Quick Navigation */}
      <div className="p-6 rounded-lg bg-slate-900/50 border border-slate-800">
        <h3 className="text-sm font-bold font-mono text-white flex items-center gap-2 mb-4">
          <Link2 className="w-4 h-4 text-cyan-400" />
          Quick Links
        </h3>
        <div className="flex flex-wrap gap-2">
          <Link
            to={`/live?runtime=${runtime.runtime_id}`}
            className="px-3 py-1.5 rounded bg-slate-950 border border-slate-800 text-cyan-400 text-xs font-mono hover:bg-slate-800 transition"
          >
            Live Stream
          </Link>
          <Link
            to={`/events?runtime=${runtime.runtime_id}`}
            className="px-3 py-1.5 rounded bg-slate-950 border border-slate-800 text-cyan-400 text-xs font-mono hover:bg-slate-800 transition"
          >
            All Events
          </Link>
          <Link
            to={`/sessions?runtime=${runtime.runtime_id}`}
            className="px-3 py-1.5 rounded bg-slate-950 border border-slate-800 text-cyan-400 text-xs font-mono hover:bg-slate-800 transition"
          >
            All Sessions
          </Link>
          <Link
            to={`/alerts?runtime=${runtime.runtime_id}`}
            className="px-3 py-1.5 rounded bg-slate-950 border border-slate-800 text-cyan-400 text-xs font-mono hover:bg-slate-800 transition"
          >
            All Alerts
          </Link>
          <Link
            to={`/audit?runtime=${runtime.runtime_id}`}
            className="px-3 py-1.5 rounded bg-slate-950 border border-slate-800 text-cyan-400 text-xs font-mono hover:bg-slate-800 transition"
          >
            Audit Trail
          </Link>
          {runtime.capabilities?.causal_references && (
            <Link
              to={`/causal?runtime=${runtime.runtime_id}`}
              className="px-3 py-1.5 rounded bg-slate-950 border border-slate-800 text-cyan-400 text-xs font-mono hover:bg-slate-800 transition"
            >
              Causal Graph
            </Link>
          )}
        </div>
      </div>
    </div>
  );
};
