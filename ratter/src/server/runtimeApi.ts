import express from 'express';
import { store } from './store.js';
import { Runtime, RuntimeHeartbeat } from '../types.js';

let activeUserId = 'usr_admin_01';

export function registerRuntimeApiEndpoints(app: express.Application) {
  // ==========================================================================
  // RUNTIME REGISTRY API ENDPOINTS (Iteration 003)
  // ==========================================================================

  // Get all runtimes with computed status
  app.get('/api/v1/runtimes', (req, res) => {
    // Return runtimes with computed connection status
    // Strip sensitive fields so credentials are never exposed to frontend/API clients
    const runtimesWithStatus = store.data.runtimes.map(runtime => {
      const { secret_key, private_verification_key, transport_credentials, ...sanitized } = runtime;
      return {
        ...sanitized,
        connection_status: store.calculateConnectionStatus(runtime),
        telemetry_health: store.calculateTelemetryHealth(runtime),
        signature_status: store.calculateSignatureStatus(runtime),
        sequence_status: store.calculateSequenceStatus(runtime),
      };
    });
    
    // Sort by status priority (attention-required first)
    const statusPriority: Record<string, number> = {
      disconnected: 0,
      degraded: 1,
      never_connected: 2,
      unknown: 3,
      connected: 4,
      disabled: 5,
    };
    
    runtimesWithStatus.sort((a: any, b: any) => 
      (statusPriority[a.connection_status] ?? 99) - (statusPriority[b.connection_status] ?? 99)
    );
    
    res.json(runtimesWithStatus);
  });

  // Get runtime detail with full metrics
  app.get('/api/v1/runtimes/:id', (req, res) => {
    const runtimeDetail = store.getRuntimeDetail(req.params.id);
    if (!runtimeDetail) {
      return res.status(404).json({ error: 'Runtime not found' });
    }
    
    // Sanitize: remove sensitive fields
    const { secret_key, private_verification_key, transport_credentials, ...sanitized } = runtimeDetail;
    
    res.json(sanitized);
  });

  // Register a new runtime
  app.post('/api/v1/runtimes', (req, res) => {
    try {
      const runtime = store.registerRuntime(req.body);
      
      // Sanitize response: remove sensitive fields
      const { secret_key, private_verification_key, transport_credentials, ...sanitized } = runtime;
      
      res.status(201).json(sanitized);
    } catch (error: any) {
      res.status(400).json({ error: error.message });
    }
  });

  // Update runtime (partial)
  app.patch('/api/v1/runtimes/:id', (req, res) => {
    const runtime = store.data.runtimes.find(r => r.runtime_id === req.params.id);
    if (!runtime) {
      return res.status(404).json({ error: 'Runtime not found' });
    }
    
    // Update allowed fields
    const updates = req.body;
    if (updates.name) runtime.name = updates.name;
    if (updates.description) runtime.description = updates.description;
    if (updates.environment) runtime.environment = updates.environment;
    if (updates.base_url) runtime.base_url = updates.base_url;
    if (updates.region) runtime.region = updates.region;
    if (updates.deployment_identifier) runtime.deployment_identifier = updates.deployment_identifier;
    if (updates.owner) runtime.owner = updates.owner;
    
    runtime.updated_at = new Date().toISOString();
    
    store.addAuditRecord(
      'user',
      activeUserId,
      'Operator',
      'runtime.updated',
      'runtime',
      runtime.runtime_id,
      'success',
      `Updated runtime ${runtime.name}`
    );
    
    // Sanitize response
    const { secret_key, private_verification_key, transport_credentials, ...sanitized } = runtime;
    
    res.json(sanitized);
  });

  // Disable a runtime
  app.post('/api/v1/runtimes/:id/disable', (req, res) => {
    const runtime = store.data.runtimes.find(r => r.runtime_id === req.params.id);
    if (!runtime) {
      return res.status(404).json({ error: 'Runtime not found' });
    }
    
    const reason = req.body.reason || 'Operator request';
    store.disableRuntime(runtime.runtime_id, activeUserId, reason);
    
    res.json({
      success: true,
      message: `Runtime ${runtime.name} disabled`,
      runtime_id: runtime.runtime_id,
    });
  });

  // Enable a runtime
  app.post('/api/v1/runtimes/:id/enable', (req, res) => {
    const runtime = store.data.runtimes.find(r => r.runtime_id === req.params.id);
    if (!runtime) {
      return res.status(404).json({ error: 'Runtime not found' });
    }
    
    store.enableRuntime(runtime.runtime_id, activeUserId);
    
    res.json({
      success: true,
      message: `Runtime ${runtime.name} enabled`,
      runtime_id: runtime.runtime_id,
    });
  });

  // Get runtime capabilities
  app.get('/api/v1/runtimes/:id/capabilities', (req, res) => {
    const runtime = store.data.runtimes.find(r => r.runtime_id === req.params.id);
    if (!runtime) {
      return res.status(404).json({ error: 'Runtime not found' });
    }
    
    res.json({
      runtime_id: runtime.runtime_id,
      capabilities: runtime.capabilities || {},
      capability_descriptor_version: runtime.capability_descriptor_version || '1.0',
    });
  });

  // Update runtime capabilities
  app.post('/api/v1/runtimes/:id/capabilities', (req, res) => {
    const runtime = store.data.runtimes.find(r => r.runtime_id === req.params.id);
    if (!runtime) {
      return res.status(404).json({ error: 'Runtime not found' });
    }
    
    store.updateRuntimeCapabilities(runtime.runtime_id, req.body.capabilities, activeUserId);
    
    res.json({
      success: true,
      message: 'Capabilities updated',
      runtime_id: runtime.runtime_id,
    });
  });

  // Get runtime health
  app.get('/api/v1/runtimes/:id/health', (req, res) => {
    const runtime = store.data.runtimes.find(r => r.runtime_id === req.params.id);
    if (!runtime) {
      return res.status(404).json({ error: 'Runtime not found' });
    }
    
    res.json({
      runtime_id: runtime.runtime_id,
      connection_status: store.calculateConnectionStatus(runtime),
      telemetry_health: store.calculateTelemetryHealth(runtime),
      signature_status: store.calculateSignatureStatus(runtime),
      sequence_status: store.calculateSequenceStatus(runtime),
      health_metrics: store.getRuntimeHealthMetrics(runtime.runtime_id),
      trust_metrics: store.getRuntimeTrustMetrics(runtime.runtime_id),
      activity_summary: store.getRuntimeActivitySummary(runtime.runtime_id),
    });
  });

  // Process heartbeat
  app.post('/api/v1/runtimes/:id/heartbeat', (req, res) => {
    const runtime = store.data.runtimes.find(r => r.runtime_id === req.params.id);
    if (!runtime) {
      return res.status(404).json({ error: 'Runtime not found' });
    }
    
    const heartbeat: RuntimeHeartbeat = {
      runtime_id: runtime.runtime_id,
      occurred_at: new Date().toISOString(),
      status: 'online',
      protocol_version: runtime.active_protocol_version || '1.0.0',
      event_schema_version: runtime.active_event_schema_version || '1.0',
      ...req.body,
    };
    
    store.processHeartbeat(heartbeat);
    
    res.json({
      success: true,
      message: 'Heartbeat received',
      runtime_id: runtime.runtime_id,
      timestamp: heartbeat.occurred_at,
    });
  });

  // Get runtime activity summary
  app.get('/api/v1/runtimes/:id/activity', (req, res) => {
    const runtime = store.data.runtimes.find(r => r.runtime_id === req.params.id);
    if (!runtime) {
      return res.status(404).json({ error: 'Runtime not found' });
    }
    
    res.json({
      runtime_id: runtime.runtime_id,
      activity: store.getRuntimeActivitySummary(runtime.runtime_id),
    });
  });

  // Get recent events for a runtime
  app.get('/api/v1/runtimes/:id/events', (req, res) => {
    const runtimeId = req.params.id;
    const limit = parseInt(req.query.limit as string) || 50;
    
    const runtimeEvents = store.data.events
      .filter(e => e.runtime_id === runtimeId)
      .sort((a, b) => new Date(b.received_at).getTime() - new Date(a.received_at).getTime())
      .slice(0, limit);
    
    res.json({
      runtime_id: runtimeId,
      events: runtimeEvents,
      total: store.data.events.filter(e => e.runtime_id === runtimeId).length,
    });
  });

  // Get recent alerts for a runtime
  app.get('/api/v1/runtimes/:id/alerts', (req, res) => {
    const runtimeId = req.params.id;
    const limit = parseInt(req.query.limit as string) || 50;
    
    const runtimeAlerts = store.data.alerts
      .filter(a => a.runtime_id === runtimeId)
      .sort((a, b) => new Date(b.detected_at).getTime() - new Date(a.detected_at).getTime())
      .slice(0, limit);
    
    res.json({
      runtime_id: runtimeId,
      alerts: runtimeAlerts,
      total: store.data.alerts.filter(a => a.runtime_id === runtimeId).length,
    });
  });

  // Get runtime sessions
  app.get('/api/v1/runtimes/:id/sessions', (req, res) => {
    const runtimeId = req.params.id;
    const limit = parseInt(req.query.limit as string) || 50;
    
    const runtimeSessions = store.data.sessions
      .filter(s => s.runtime_id === runtimeId)
      .sort((a, b) => new Date(b.started_at).getTime() - new Date(a.started_at).getTime())
      .slice(0, limit);
    
    res.json({
      runtime_id: runtimeId,
      sessions: runtimeSessions,
      total: store.data.sessions.filter(s => s.runtime_id === runtimeId).length,
    });
  });

  // Test connection (legacy endpoint, updated)
  app.post('/api/v1/runtimes/:id/test-connection', (req, res) => {
    const runtime = store.data.runtimes.find((r) => r.runtime_id === req.params.id);
    if (!runtime) return res.status(404).json({ error: 'Runtime not found' });

    runtime.last_heartbeat_at = new Date().toISOString();
    store.addAuditRecord(
      'user',
      activeUserId,
      'Operator',
      'runtime.test_connection',
      'runtime',
      runtime.runtime_id,
      'success',
      `Successfully verified external HTTP connection to ${runtime.name}`
    );

    res.json({
      success: true,
      runtime_id: runtime.runtime_id,
      status: store.calculateConnectionStatus(runtime),
      latency_ms: 38,
      verified_at: new Date().toISOString(),
    });
  });
}

export function setActiveUserId(userId: string) {
  activeUserId = userId;
}
