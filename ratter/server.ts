import express from 'express';
import path from 'path';
import * as crypto from 'crypto';
import { createServer as createViteServer } from 'vite';
import { store } from './src/server/store.js';
import { computePayloadHash, computeChainHash } from './src/server/runtimeRegistry.js';
import { registerRuntimeApiEndpoints, setActiveUserId } from './src/server/runtimeApi.js';
import { createTelemetryRouter } from './src/server/telemetry/routes.js';
import {
  UserRole,
  TelemetryEvent,
  AdministrativeCommand,
  CommandRiskLevel,
  ApprovalPolicy,
  ExportPackage,
} from './src/types.js';

let activeRole: UserRole = 'administrator';
let activeUserId = 'usr_admin_01';

async function startServer() {
  const app = express();

  // Register Runtime Registry API endpoints
  registerRuntimeApiEndpoints(app);
  setActiveUserId(activeUserId);
  const PORT = 3000;

  app.use(express.json({ limit: '10mb' }));

  // --- SSE Clients Array for Real-Time Event Stream ---
  const sseClients: express.Response[] = [];

  const broadcastEvent = (event: TelemetryEvent) => {
    sseClients.forEach((res) => {
      res.write(`data: ${JSON.stringify(event)}\n\n`);
    });
  };

  // Background Simulator Interval (every 4 seconds)
  setInterval(() => {
    const res = store.simulatorTick();
    if (res && res.event) {
      broadcastEvent(res.event);
    }
  }, store.data.simulatorSpeedMs);

  // --- Auth & Role Switcher ---
  app.get('/api/v1/auth/me', (req, res) => {
    const user = store.data.users.find((u) => u.user_id === activeUserId) || store.data.users[2];
    res.json({
      user: { ...user, role: activeRole },
      roles: [
        'viewer',
        'analyst',
        'operator',
        'approver',
        'administrator',
        'auditor',
        'security_administrator',
      ],
    });
  });

  app.post('/api/v1/auth/switch-role', (req, res) => {
    const { role, user_id } = req.body;

    const validRoles: UserRole[] = [
      'viewer', 'analyst', 'operator', 'approver',
      'administrator', 'auditor', 'security_administrator',
    ];

    if (role && !validRoles.includes(role)) {
      return res.status(400).json({
        error: `Invalid role: ${role}. Must be one of: ${validRoles.join(', ')}`,
      });
    }

    if (role) activeRole = role;
    if (user_id) activeUserId = user_id;
    setActiveUserId(activeUserId);
    const user = store.data.users.find((u) => u.user_id === activeUserId);

    if (!user && user_id) {
      return res.status(404).json({ error: `User not found: ${user_id}` });
    }

    store.addAuditRecord(
      'user',
      activeUserId,
      user?.display_name || 'Operator',
      'user.switch_role',
      'user',
      activeUserId,
      'success',
      `Switched active operator context to role: ${activeRole}`
    );

    res.json({ success: true, activeRole, activeUserId });
  });

  app.get('/api/v1/auth/users', (req, res) => {
    res.json(store.data.users);
  });

  // Runtime Registry API endpoints are now in runtimeApi.ts

  // --- Instances API ---
  app.get('/api/v1/instances', (req, res) => {
    res.json(store.data.instances);
  });

  // --- Telemetry Ingestion API ---
  app.post('/api/v1/ingest/events', (req, res) => {
    const body = req.body;
    let eventsToIngest = Array.isArray(body.events) ? body.events : [body];

    const results = eventsToIngest.map((e) => store.ingestEvent(e));
    results.forEach((r) => broadcastEvent(r.event));

    store.addAuditRecord(
      'runtime',
      eventsToIngest[0]?.runtime_id || 'rt_sentinel_prime',
      'External Runtime Telemetry Producer',
      'telemetry.ingest',
      'event_batch',
      `batch_${Date.now()}`,
      'success',
      `Ingested batch of ${eventsToIngest.length} events`
    );

    res.json({
      accepted: results.length,
      rejected: 0,
      duplicates: 0,
      results: results.map((r) => ({ event_id: r.event.event_id, status: r.status })),
    });
  });

  app.post('/api/v1/ingest/command-results', (req, res) => {
    const { command_id, status, result_summary, failure_code, failure_message, result_payload } = req.body;
    const command = store.data.commands.find((c) => c.command_id === command_id);

    if (!command) {
      return res.status(404).json({ error: 'Command not found' });
    }

    command.status = status || 'completed';
    command.result_summary = result_summary || 'Command result received from external runtime.';
    command.failure_code = failure_code;
    command.failure_message = failure_message;
    command.result_payload = result_payload;
    command.completed_at = new Date().toISOString();

    // Ingest operator command result event
    const eventRes = store.ingestEvent({
      runtime_id: command.runtime_id,
      session_id: command.session_id,
      event_type: status === 'completed' ? 'operator.command.completed' : 'operator.command.failed',
      event_category: 'command',
      severity: status === 'completed' ? 'info' : 'error',
      component_category: 'command-adapter',
      public_summary: `Command ${command.command_type} outcome: ${status.toUpperCase()}`,
      payload: { command_id, status, result_summary, failure_code },
    });

    broadcastEvent(eventRes.event);

    store.addAuditRecord(
      'runtime',
      command.runtime_id,
      'External Runtime Command Authority',
      'command.result_reported',
      'command',
      command_id,
      'success',
      `Runtime reported status ${status} for command ${command_id}`
    );

    res.json({ success: true, command });
  });

  // --- Real-time SSE Stream ---
  app.get('/api/v1/events/stream', (req, res) => {
    res.setHeader('Content-Type', 'text/event-stream');
    res.setHeader('Cache-Control', 'no-cache');
    res.setHeader('Connection', 'keep-alive');
    res.flushHeaders();

    sseClients.push(res);

    req.on('close', () => {
      const idx = sseClients.indexOf(res);
      if (idx !== -1) sseClients.splice(idx, 1);
    });
  });

  // --- Sessions API ---
  app.get('/api/v1/sessions', (req, res) => {
    res.json(store.data.sessions);
  });

  app.get('/api/v1/sessions/:id', (req, res) => {
    const session = store.data.sessions.find((s) => s.session_id === req.params.id);
    if (!session) return res.status(404).json({ error: 'Session not found' });
    res.json(session);
  });

  app.get('/api/v1/sessions/:id/timeline', (req, res) => {
    const sessionEvents = store.data.events
      .filter((e) => e.session_id === req.params.id)
      .sort((a, b) => a.sequence_number - b.sequence_number);
    res.json(sessionEvents);
  });

  app.get('/api/v1/sessions/:id/integrity', (req, res) => {
    const sessionEvents = store.data.events
      .filter((e) => e.session_id === req.params.id)
      .sort((a, b) => a.sequence_number - b.sequence_number);

    let verified = true;
    let sequenceGaps: number[] = [];
    let brokenLinks: string[] = [];

    sessionEvents.forEach((evt, idx) => {
      if (idx > 0) {
        const prev = sessionEvents[idx - 1];
        if (evt.sequence_number !== prev.sequence_number + 1) {
          verified = false;
          sequenceGaps.push(evt.sequence_number);
        }
        if (evt.integrity.previous_chain_hash !== prev.integrity.chain_hash) {
          verified = false;
          brokenLinks.push(evt.event_id);
        }
      }
    });

    res.json({
      session_id: req.params.id,
      total_events: sessionEvents.length,
      is_verified: verified && sessionEvents.length > 0,
      sequence_gaps: sequenceGaps,
      broken_links: brokenLinks,
      integrity_status: verified ? 'verified' : 'broken_chain',
    });
  });

  // --- Events API ---
  app.get('/api/v1/events', (req, res) => {
    const { category, severity, runtime_id, session_id, limit } = req.query;
    let events = store.data.events;

    if (category) events = events.filter((e) => e.event_category === category);
    if (severity) events = events.filter((e) => e.severity === severity);
    if (runtime_id) events = events.filter((e) => e.runtime_id === runtime_id);
    if (session_id) events = events.filter((e) => e.session_id === session_id);

    const max = limit ? parseInt(limit as string, 10) : 200;
    res.json(events.slice(0, max));
  });

  app.get('/api/v1/events/:id', (req, res) => {
    const event = store.data.events.find((e) => e.event_id === req.params.id);
    if (!event) return res.status(404).json({ error: 'Event not found' });
    res.json(event);
  });

  app.post('/api/v1/events/:id/verify', (req, res) => {
    const event = store.data.events.find((e) => e.event_id === req.params.id);
    if (!event) return res.status(404).json({ error: 'Event not found' });

    const calculatedHash = computePayloadHash(event.payload);
    const isValid = calculatedHash === event.integrity.payload_hash;

    res.json({
      event_id: event.event_id,
      computed_payload_hash: calculatedHash,
      stored_payload_hash: event.integrity.payload_hash,
      is_valid: isValid,
      integrity_status: isValid ? event.integrity_status : 'invalid_hash',
    });
  });

  // --- Commands API ---
  app.get('/api/v1/commands', (req, res) => {
    res.json(store.data.commands);
  });

  app.post('/api/v1/commands', (req, res) => {
    const {
      runtime_id,
      session_id,
      command_type,
      target_type,
      target_reference,
      requested_parameters,
      justification,
    } = req.body;

    if (!justification || justification.trim().length < 5) {
      return res.status(400).json({ error: 'Explicit justification required (min 5 chars).' });
    }

    if (!command_type) {
      return res.status(400).json({ error: 'command_type is required.' });
    }

    const effectiveRuntimeId = runtime_id || 'rt_sentinel_prime';
    const runtimeExists = store.data.runtimes.some((r) => r.runtime_id === effectiveRuntimeId);
    if (!runtimeExists) {
      return res.status(400).json({ error: `Runtime not found: ${effectiveRuntimeId}` });
    }

    // Determine risk level and approval policy
    let risk_level: CommandRiskLevel = 'moderate';
    let approval_policy: ApprovalPolicy = 'none';

    if (command_type === 'runtime.shutdown.requested') {
      risk_level = 'critical';
      approval_policy = 'two_person';
    } else if (
      command_type === 'session.terminate.requested' ||
      command_type === 'runtime.safe_mode.requested' ||
      command_type === 'access.revoke.requested'
    ) {
      risk_level = 'high';
      approval_policy = 'single_approver';
    } else if (
      command_type === 'runtime.status.refresh' ||
      command_type === 'session.snapshot.requested'
    ) {
      risk_level = 'low';
      approval_policy = 'none';
    }

    const commandId = `cmd_${Date.now()}`;
    const initialStatus = approval_policy !== 'none' ? 'approval_pending' : 'accepted';

    const user = store.data.users.find((u) => u.user_id === activeUserId) || store.data.users[0];

    const command: AdministrativeCommand = {
      command_id: commandId,
      tenant_id: 'tenant_acme_corp',
      runtime_id: effectiveRuntimeId,
      session_id: session_id,
      requested_by_user_id: user.user_id,
      requested_by_user_name: user.display_name,
      command_type: command_type || 'session.pause.requested',
      command_category: 'operator',
      target_type: target_type || 'session',
      target_reference: target_reference || session_id || effectiveRuntimeId,
      requested_parameters: requested_parameters || {},
      justification: justification,
      risk_level: risk_level,
      approval_policy: approval_policy,
      status: initialStatus,
      created_at: new Date().toISOString(),
      expires_at: new Date(Date.now() + 3600000).toISOString(),
      idempotency_key: `cmd-${commandId}-${Date.now()}`,
      correlation_id: `corr_${commandId}`,
      approvals: [],
    };

    store.data.commands.unshift(command);

    store.addAuditRecord(
      'user',
      user.user_id,
      user.display_name,
      'command.create',
      'command',
      commandId,
      'success',
      `Submitted ${risk_level} risk command ${command.command_type}. Justification: ${justification}`
    );

    // Ingest operator command request event
    const eventRes = store.ingestEvent({
      runtime_id: command.runtime_id,
      session_id: command.session_id,
      event_type: 'operator.command.received',
      event_category: 'command',
      severity: risk_level === 'critical' ? 'warning' : 'info',
      component_category: 'ratter-command-console',
      public_summary: `Operator requested ${command.command_type} (${risk_level} risk)`,
      payload: { command_id: commandId, risk_level, justification },
    });
    broadcastEvent(eventRes.event);

    // If no approval required, simulate immediate runtime acceptance
    if (approval_policy === 'none') {
      setTimeout(() => {
        command.status = 'completed';
        command.accepted_at = new Date().toISOString();
        command.completed_at = new Date().toISOString();
        command.result_summary = 'Runtime executed request successfully.';

        if (command_type === 'session.pause.requested' && command.session_id) {
          const sess = store.data.sessions.find((s) => s.session_id === command.session_id);
          if (sess) sess.status = 'paused';
        }

        const compEvt = store.ingestEvent({
          runtime_id: command.runtime_id,
          session_id: command.session_id,
          event_type: 'operator.command.completed',
          event_category: 'command',
          severity: 'info',
          component_category: 'command-adapter',
          public_summary: `Runtime completed command ${command.command_type}`,
          payload: { command_id: commandId },
        });
        broadcastEvent(compEvt.event);
      }, 1000);
    }

    res.status(201).json(command);
  });

  app.post('/api/v1/commands/:id/approve', (req, res) => {
    const command = store.data.commands.find((c) => c.command_id === req.params.id);
    if (!command) return res.status(404).json({ error: 'Command not found' });

    const { decision, comment } = req.body;
    const user = store.data.users.find((u) => u.user_id === activeUserId) || store.data.users[1];

    // Separation of duties rule: Requester cannot approve own command when 2-person approval required
    if (command.approval_policy === 'two_person' && command.requested_by_user_id === user.user_id) {
      store.addAuditRecord(
        'user',
        user.user_id,
        user.display_name,
        'command.approve',
        'command',
        command.command_id,
        'denied',
        'Separation of duties violation: Requester attempted self-approval on 2-person approval command.'
      );
      return res.status(403).json({
        error: 'Separation of duties violation: You cannot approve a critical command you requested.',
      });
    }

    const approval = {
      approval_id: `appr_${Date.now()}`,
      command_id: command.command_id,
      tenant_id: 'tenant_acme_corp',
      approver_user_id: user.user_id,
      approver_name: user.display_name,
      decision: decision || 'approved',
      comment: comment || 'Compliance approval granted.',
      created_at: new Date().toISOString(),
    };

    command.approvals.push(approval);

    if (decision === 'rejected') {
      command.status = 'rejected';
      command.result_summary = `Command rejected by approver ${user.display_name}.`;
    } else {
      // Check if threshold met
      if (command.approval_policy === 'two_person' && command.approvals.length < 2) {
        command.status = 'approval_pending';
      } else {
        command.status = 'accepted';
        command.accepted_at = new Date().toISOString();

        setTimeout(() => {
          command.status = 'completed';
          command.completed_at = new Date().toISOString();
          command.result_summary = 'Command executed following full multi-person approval.';

          const compEvt = store.ingestEvent({
            runtime_id: command.runtime_id,
            session_id: command.session_id,
            event_type: 'operator.command.completed',
            event_category: 'command',
            severity: 'notice',
            component_category: 'command-adapter',
            public_summary: `Command ${command.command_type} executed after approval.`,
            payload: { command_id: command.command_id },
          });
          broadcastEvent(compEvt.event);
        }, 1500);
      }
    }

    store.addAuditRecord(
      'user',
      user.user_id,
      user.display_name,
      'command.approval_decision',
      'command',
      command.command_id,
      'success',
      `Decision: ${decision.toUpperCase()} on command ${command.command_id}`
    );

    res.json(command);
  });

  // --- Pending Approvals API ---
  app.get('/api/v1/approvals/pending', (req, res) => {
    const pending = store.data.commands.filter((c) => c.status === 'approval_pending');
    res.json(pending);
  });

  // --- Alerts API ---
  app.get('/api/v1/alerts', (req, res) => {
    res.json(store.data.alerts);
  });

  app.post('/api/v1/alerts/:id/acknowledge', (req, res) => {
    const alert = store.data.alerts.find((a) => a.alert_id === req.params.id);
    if (!alert) return res.status(404).json({ error: 'Alert not found' });

    alert.status = 'acknowledged';
    alert.acknowledged_at = new Date().toISOString();
    alert.assigned_to_user_id = activeUserId;

    store.addAuditRecord(
      'user',
      activeUserId,
      'Operator',
      'alert.acknowledge',
      'alert',
      alert.alert_id,
      'success',
      `Acknowledged alert ${alert.title}`
    );

    res.json(alert);
  });

  app.post('/api/v1/alerts/:id/resolve', (req, res) => {
    const alert = store.data.alerts.find((a) => a.alert_id === req.params.id);
    if (!alert) return res.status(404).json({ error: 'Alert not found' });

    alert.status = 'resolved';
    alert.resolved_at = new Date().toISOString();

    store.addAuditRecord(
      'user',
      activeUserId,
      'Operator',
      'alert.resolve',
      'alert',
      alert.alert_id,
      'success',
      `Resolved alert ${alert.title}`
    );

    res.json(alert);
  });

  // --- Run Comparison API ---
  app.post('/api/v1/comparisons', (req, res) => {
    const { baseline_session_id, target_session_id } = req.body;

    const bEvents = store.data.events
      .filter((e) => e.session_id === baseline_session_id)
      .sort((a, b) => a.sequence_number - b.sequence_number);
    const tEvents = store.data.events
      .filter((e) => e.session_id === target_session_id)
      .sort((a, b) => a.sequence_number - b.sequence_number);

    const maxTurns = Math.max(
      ...bEvents.map((e) => (e.turn_id ? 1 : 0)),
      ...tEvents.map((e) => (e.turn_id ? 1 : 0)),
      1
    );

    const aligned_turns = [];
    for (let t = 1; t <= maxTurns; t++) {
      const bE = bEvents.filter((e) => e.sequence_number === t);
      const tE = tEvents.filter((e) => e.sequence_number === t);

      const bState = bE.find((e) => e.new_public_value)?.new_public_value;
      const tState = tE.find((e) => e.new_public_value)?.new_public_value;

      const match =
        bE.length > 0 && tE.length > 0
          ? bState === tState
            ? 'same'
            : 'different'
          : bE.length > 0
          ? 'missing_right'
          : 'missing_left';

      aligned_turns.push({
        turn_sequence: t,
        baseline_events: bE.length,
        target_events: tE.length,
        baseline_public_state: bState || 'nominal',
        target_public_state: tState || 'nominal',
        match_status: match as any,
        differences_summary:
          match === 'different' ? 'Public state value delta detected between runs' : undefined,
      });
    }

    res.json({
      comparison_id: `comp_${Date.now()}`,
      baseline_session_id,
      target_session_id,
      created_at: new Date().toISOString(),
      aligned_turns,
      summary_metrics: {
        total_events_diff: tEvents.length - bEvents.length,
        state_changes_baseline: bEvents.filter((e) => e.event_category === 'state').length,
        state_changes_target: tEvents.filter((e) => e.event_category === 'state').length,
        alerts_baseline: 0,
        alerts_target: 0,
        cost_diff_percentage: +15.2,
        latency_diff_ms: +210,
      },
    });
  });

  // --- Evaluations API ---
  app.get('/api/v1/evaluations', (req, res) => {
    res.json(store.data.evaluations);
  });

  app.post('/api/v1/evaluations/:id/run', (req, res) => {
    const evalDef = store.data.evaluations.find((e) => e.evaluation_id === req.params.id);
    if (!evalDef) return res.status(404).json({ error: 'Evaluation definition not found' });

    evalDef.status = 'running';

    setTimeout(() => {
      evalDef.status = 'completed';
      evalDef.last_run_at = new Date().toISOString();
      evalDef.last_pass_rate = 100;

      store.addAuditRecord(
        'user',
        activeUserId,
        'Analyst',
        'evaluation.run',
        'evaluation',
        evalDef.evaluation_id,
        'success',
        `Executed benchmark ${evalDef.name} across ${evalDef.repetitions} runs. Pass rate: 100%.`
      );
    }, 2000);

    res.json({ success: true, message: 'Evaluation benchmark started asynchronously.' });
  });

  // --- Export Evidence Packages API ---
  app.get('/api/v1/exports', (req, res) => {
    res.json(store.data.exports);
  });

  app.post('/api/v1/exports', (req, res) => {
    const { scope_type, scope_reference, format, apply_redaction } = req.body;

    const exportId = `exp_${Date.now()}`;
    const user = store.data.users.find((u) => u.user_id === activeUserId) || store.data.users[0];

    const expPkg: ExportPackage = {
      export_id: exportId,
      tenant_id: 'tenant_acme_corp',
      requested_by_user_id: user.user_id,
      export_type: 'session_evidence',
      scope_type: scope_type || 'session',
      scope_reference: scope_reference || 'session_healthy_alpha',
      format: format || 'zip',
      status: 'completed',
      created_at: new Date().toISOString(),
      completed_at: new Date().toISOString(),
      checksum: 'sha256:' + crypto.createHash('sha256').update(exportId).digest('hex'),
      download_url: `/api/v1/exports/${exportId}/download`,
      expires_at: new Date(Date.now() + 86400000).toISOString(),
      redactions_applied: apply_redaction ? ['[REDACTED BY EXPORT POLICY]'] : [],
      record_count: store.data.events.length,
    };

    store.data.exports.unshift(expPkg);

    store.addAuditRecord(
      'user',
      user.user_id,
      user.display_name,
      'export.create',
      'export',
      exportId,
      'success',
      `Generated evidence package ${exportId} for scope ${scope_reference}`
    );

    res.status(201).json(expPkg);
  });

  app.get('/api/v1/exports/:id/download', (req, res) => {
    const exp = store.data.exports.find((e) => e.export_id === req.params.id);
    if (!exp) return res.status(404).json({ error: 'Export package not found' });

    const manifest = {
      export_id: exp.export_id,
      tenant_id: exp.tenant_id,
      created_at: exp.created_at,
      scope: { type: exp.scope_type, reference: exp.scope_reference },
      checksum: exp.checksum,
      guardrail_notice: 'RATTER evidence package. Preserves raw black-box telemetry without internal algorithms.',
      record_count: exp.record_count,
    };

    res.setHeader('Content-Disposition', `attachment; filename="ratter_evidence_${exp.export_id}.json"`);
    res.setHeader('Content-Type', 'application/json');
    res.send(JSON.stringify({ manifest, events: store.data.events, commands: store.data.commands }, null, 2));
  });

  // --- Audit Trail API ---
  app.get('/api/v1/audit', (req, res) => {
    res.json(store.data.auditRecords);
  });

  // --- Simulator Control API ---
  app.post('/api/v1/simulator/seed-scenario', (req, res) => {
    const { scenario } = req.body;

    if (scenario === 'A') store.seedScenarioA_HealthySession();
    else if (scenario === 'B') store.seedScenarioB_IntegrityFailure();
    else if (scenario === 'C') store.seedScenarioC_SessionPause();
    else if (scenario === 'D') store.seedScenarioD_CommandRejected();
    else if (scenario === 'E') store.seedScenarioE_CriticalApproval();
    else if (scenario === 'F') store.seedScenarioF_Comparison();

    store.addAuditRecord(
      'user',
      activeUserId,
      'Operator',
      'simulator.seed_scenario',
      'simulator',
      scenario,
      'success',
      `Seeded Scenario ${scenario}`
    );

    res.json({ success: true, scenario, message: `Scenario ${scenario} seeded successfully.` });
  });

  app.post('/api/v1/simulator/inject-anomaly', (req, res) => {
    const { anomaly_type } = req.body;

    const runtime = store.data.runtimes[0];
    const instance = store.data.instances[0];

    let session = store.data.sessions.find((s) => s.status === 'active');
    const sessionId = session ? session.session_id : `session_anom_${Date.now()}`;

    let status: any = 'verified';
    if (anomaly_type === 'sequence_gap') {
      const resEvt = store.ingestEvent({
        runtime_id: runtime.runtime_id,
        instance_id: instance.instance_id,
        session_id: sessionId,
        sequence_number: 99, // Unanticipated gap!
        event_type: 'runtime.anomaly.sequence_gap',
        event_category: 'safety',
        severity: 'warning',
        component_category: 'simulator',
        public_summary: 'Injected sequence gap anomaly',
        payload: { simulated_anomaly: 'sequence_gap' },
      });
      status = resEvt.status;
      broadcastEvent(resEvt.event);
    } else if (anomaly_type === 'corrupted_chain') {
      const resEvt = store.ingestEvent({
        runtime_id: runtime.runtime_id,
        instance_id: instance.instance_id,
        session_id: sessionId,
        event_type: 'runtime.anomaly.corrupted_chain',
        event_category: 'safety',
        severity: 'critical',
        component_category: 'simulator',
        public_summary: 'Injected corrupted chain hash anomaly',
        payload: { simulated_anomaly: 'corrupted_chain' },
        integrity: {
          payload_hash: 'sha256:forged',
          previous_chain_hash: 'sha256:corrupted_prev_hash_123',
          chain_hash: 'sha256:forged_chain',
        },
      });
      status = resEvt.status;
      broadcastEvent(resEvt.event);
    }

    res.json({ success: true, anomaly_type, status });
  });

  app.post('/api/v1/simulator/toggle', (req, res) => {
    store.data.simulatorRunning = !store.data.simulatorRunning;
    res.json({ running: store.data.simulatorRunning });
  });

  // --- Health Endpoints ---
  app.get('/health/live', (req, res) => res.json({ status: 'ok', service: 'RATTER' }));
  app.get('/health/ready', (req, res) => res.json({ status: 'ready', database: 'connected', queue: 'healthy' }));
  app.get('/health/dependencies', (req, res) =>
    res.json({
      runtime_connection: 'connected',
      store: 'online',
      audit_engine: 'active',
    })
  );

  // --- SHERLOCK Telemetry Integration Routes ---
  const telemetryRouter = createTelemetryRouter();
  app.use('/api/v1/telemetry', telemetryRouter);

  // --- Vite Dev Middleware or Static File Serve ---
  if (process.env.NODE_ENV !== 'production') {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distPath = path.join(process.cwd(), 'dist');
    app.use(express.static(distPath));
    app.get('*', (req, res) => {
      res.sendFile(path.join(distPath, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`[RATTER] Operator Console running on http://0.0.0.0:${PORT}`);
  });
}

startServer();
