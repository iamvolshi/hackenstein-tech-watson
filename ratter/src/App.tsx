import React, { useState, useEffect } from 'react';
import { Routes, Route, useNavigate, useLocation } from 'react-router-dom';
import { Header } from './components/Header.tsx';
import { SidebarNavigation, NavTab } from './components/SidebarNavigation.tsx';
import { OverviewDashboard } from './features/overview/OverviewDashboard.tsx';
import { RuntimesView } from './features/runtimes/RuntimesView.tsx';
import { RuntimeDetailView } from './features/runtimes/RuntimeDetailView.tsx';
import { RuntimeEditView } from './features/runtimes/RuntimeEditView.tsx';
import { LiveStreamView } from './features/live/LiveStreamView.tsx';
import { SessionsView } from './features/sessions/SessionsView.tsx';
import { EventsView } from './features/events/EventsView.tsx';
import { CommandsView } from './features/commands/CommandsView.tsx';
import { ApprovalsView } from './features/approvals/ApprovalsView.tsx';
import { AlertsView } from './features/alerts/AlertsView.tsx';
import { CausalGraphView } from './features/causal/CausalGraphView.tsx';
import { RunComparisonsView } from './features/comparisons/RunComparisonsView.tsx';
import { EvaluationHarnessView } from './features/evaluations/EvaluationHarnessView.tsx';
import { EvidenceExportsView } from './features/exports/EvidenceExportsView.tsx';
import { AuditTrailView } from './features/audit/AuditTrailView.tsx';
import { SimulatorControlPanel } from './features/simulator/SimulatorControlPanel.tsx';
import { TelemetryView } from './features/telemetry/TelemetryView.tsx';
import {
  UserRole,
  Runtime,
  Session,
  TelemetryEvent,
  AdministrativeCommand,
  Alert,
  AuditRecord,
  EvaluationDefinition,
  ExportPackage,
} from './types.ts';

// Tab to path mapping
const TAB_TO_PATH: Record<NavTab, string> = {
  overview: '/',
  runtimes: '/runtimes',
  telemetry: '/telemetry',
  live: '/live',
  sessions: '/sessions',
  events: '/events',
  commands: '/commands',
  approvals: '/approvals',
  alerts: '/alerts',
  causal: '/causal',
  comparisons: '/comparisons',
  evaluations: '/evaluations',
  exports: '/exports',
  audit: '/audit',
  simulator: '/simulator',
};

// Path to tab mapping
const PATH_TO_TAB: Record<string, NavTab> = {
  '/': 'overview',
  '/runtimes': 'runtimes',
  '/telemetry': 'telemetry',
  '/live': 'live',
  '/sessions': 'sessions',
  '/events': 'events',
  '/commands': 'commands',
  '/approvals': 'approvals',
  '/alerts': 'alerts',
  '/causal': 'causal',
  '/comparisons': 'comparisons',
  '/evaluations': 'evaluations',
  '/exports': 'exports',
  '/audit': 'audit',
  '/simulator': 'simulator',
};

export default function App() {
  const navigate = useNavigate();
  const location = useLocation();
  
  // Get active tab from path
  const getActiveTab = (): NavTab => {
    const path = location.pathname.split('?')[0].split('#')[0];
    return PATH_TO_TAB[path] || 'overview';
  };
  
  const [activeTab, setActiveTab] = useState<NavTab>(getActiveTab());
  const [activeRole, setActiveRole] = useState<UserRole>('administrator');
  const [simulatorRunning, setSimulatorRunning] = useState(true);

  const [runtimes, setRuntimes] = useState<Runtime[]>([]);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [events, setEvents] = useState<TelemetryEvent[]>([]);
  const [commands, setCommands] = useState<AdministrativeCommand[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [auditRecords, setAuditRecords] = useState<AuditRecord[]>([]);
  const [evaluations, setEvaluations] = useState<EvaluationDefinition[]>([]);
  const [exportsList, setExportsList] = useState<ExportPackage[]>([]);

  const [showScenarioModal, setShowScenarioModal] = useState(false);

  // Sync tab with path
  useEffect(() => {
    setActiveTab(getActiveTab());
  }, [location.pathname]);

  // Navigate when tab changes
  const handleTabChange = (tab: NavTab) => {
    setActiveTab(tab);
    navigate(TAB_TO_PATH[tab]);
  };

  // Fetch all state
  const fetchData = async () => {
    try {
      const [rRes, sRes, eRes, cRes, aRes, auRes, evRes, exRes] = await Promise.all([
        fetch('/api/v1/runtimes'),
        fetch('/api/v1/sessions'),
        fetch('/api/v1/events'),
        fetch('/api/v1/commands'),
        fetch('/api/v1/alerts'),
        fetch('/api/v1/audit'),
        fetch('/api/v1/evaluations'),
        fetch('/api/v1/exports'),
      ]);

      if (rRes.ok) setRuntimes(await rRes.json());
      if (sRes.ok) setSessions(await sRes.json());
      if (eRes.ok) setEvents(await eRes.json());
      if (cRes.ok) setCommands(await cRes.json());
      if (aRes.ok) setAlerts(await aRes.json());
      if (auRes.ok) setAuditRecords(await auRes.json());
      if (evRes.ok) setEvaluations(await evRes.json());
      if (exRes.ok) setExportsList(await exRes.json());
    } catch (err) {
      console.error('Fetch error:', err);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 3000);
    return () => clearInterval(interval);
  }, []);

  const handleRoleChange = async (role: UserRole) => {
    setActiveRole(role);
    try {
      await fetch('/api/v1/auth/switch-role', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role }),
      });
      fetchData();
    } catch (err) {
      console.error(err);
    }
  };

  const handleToggleSimulator = async () => {
    try {
      const res = await fetch('/api/v1/simulator/toggle', { method: 'POST' });
      const data = await res.json();
      setSimulatorRunning(data.running);
    } catch (err) {
      console.error(err);
    }
  };

  const handleSeedScenario = async (scenario: string) => {
    try {
      await fetch('/api/v1/simulator/seed-scenario', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario }),
      });
      setShowScenarioModal(false);
      fetchData();
    } catch (err) {
      console.error(err);
    }
  };

  const handleInjectAnomaly = async (anomaly_type: string) => {
    try {
      await fetch('/api/v1/simulator/inject-anomaly', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ anomaly_type }),
      });
      fetchData();
    } catch (err) {
      console.error(err);
    }
  };

  const pendingApprovalsCount = commands.filter((c) => c.status === 'approval_pending').length;
  const openAlertsCount = alerts.filter((a) => a.status === 'open').length;

  return (
    <div className="min-h-screen bg-[#020617] text-slate-200 flex flex-col font-sans selection:bg-cyan-500 selection:text-slate-950">
      <Header
        activeRole={activeRole}
        onRoleChange={handleRoleChange}
        simulatorRunning={simulatorRunning}
        onToggleSimulator={handleToggleSimulator}
        openScenarioModal={() => setShowScenarioModal(true)}
      />

      <div className="flex flex-1">
        <SidebarNavigation
          activeTab={activeTab}
          onTabChange={handleTabChange}
          pendingApprovalsCount={pendingApprovalsCount}
          openAlertsCount={openAlertsCount}
        />

        <main className="flex-1 p-6 overflow-y-auto max-w-7xl">
          <Routes>
            <Route path="/" element={<OverviewDashboard
              runtimes={runtimes}
              sessions={sessions}
              events={events}
              commands={commands}
              alerts={alerts}
              onNavigate={(tab) => handleTabChange(tab as NavTab)}
              onSeedScenario={handleSeedScenario}
            />} />

            <Route path="/runtimes" element={<RuntimesView runtimes={runtimes} onRefresh={fetchData} />} />
            <Route path="/runtimes/:runtimeId" element={<RuntimeDetailView />} />
            <Route path="/runtimes/:runtimeId/edit" element={<RuntimeEditView />} />

            <Route path="/live" element={<LiveStreamView initialEvents={events} onInjectAnomaly={handleInjectAnomaly} />} />

            <Route path="/sessions" element={<SessionsView sessions={sessions} events={events} commands={commands} />} />

            <Route path="/events" element={<EventsView events={events} />} />

            <Route path="/commands" element={<CommandsView
              commands={commands}
              runtimes={runtimes}
              sessions={sessions}
              onRefresh={fetchData}
            />} />

            <Route path="/approvals" element={<ApprovalsView
              pendingCommands={commands.filter((c) => c.status === 'approval_pending')}
              activeRole={activeRole}
              onRefresh={fetchData}
            />} />

            <Route path="/alerts" element={<AlertsView alerts={alerts} onRefresh={fetchData} />} />

            <Route path="/causal" element={<CausalGraphView events={events} />} />

            <Route path="/comparisons" element={<RunComparisonsView sessions={sessions} />} />

            <Route path="/evaluations" element={<EvaluationHarnessView evaluations={evaluations} onRefresh={fetchData} />} />

            <Route path="/exports" element={<EvidenceExportsView exports={exportsList} onRefresh={fetchData} />} />

            <Route path="/audit" element={<AuditTrailView records={auditRecords} onRefresh={fetchData} />} />

            <Route path="/simulator" element={<SimulatorControlPanel
              runtimes={runtimes}
              onSeedScenario={handleSeedScenario}
              onInjectAnomaly={handleInjectAnomaly}
              onRefresh={fetchData}
            />} />

            <Route path="/telemetry" element={<TelemetryView />} />
          </Routes>
        </main>
      </div>

      {showScenarioModal && (
        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-800 rounded-lg max-w-lg w-full p-6 space-y-4 shadow-2xl">
            <div className="flex justify-between items-center">
              <h3 className="text-sm font-bold font-mono text-white">Seed Scenario (A–F)</h3>
              <button
                onClick={() => setShowScenarioModal(false)}
                className="p-1 rounded hover:bg-slate-800 text-slate-400 text-xs font-mono"
              >
                [Close]
              </button>
            </div>
            <p className="text-xs text-slate-400 font-mono">
              Select a demo scenario to seed into the runtime:
            </p>
            <div className="grid grid-cols-2 gap-3">
              {['A', 'B', 'C', 'D', 'E', 'F'].map((s) => (
                <button
                  key={s}
                  onClick={() => handleSeedScenario(s)}
                  className="px-4 py-3 rounded bg-slate-950 border border-slate-800 text-slate-200 text-xs font-mono text-left hover:bg-slate-800 transition"
                >
                  Scenario {s}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
