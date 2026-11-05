import crypto from 'crypto';
import {
  Runtime,
  RuntimeStatus,
  TelemetryHealthState,
  SignatureState,
  SequenceState,
  RuntimeCapabilities,
  RuntimeHeartbeat,
  IntegrityStatus,
} from '../types.js';

// Runtime Registry Configuration
const RUNTIME_CONFIG = {
  // Connection state thresholds (in seconds)
  heartbeat_timeout: 60,      // disconnected if no heartbeat for 60s
  degraded_threshold: 30,     // degraded if heartbeat > 30s
  backlog_threshold: 100,     // backlogged if > 100 events pending
  receipt_delay_threshold: 5000, // delayed if avg receipt > 5s
  
  // Default heartbeat interval
  default_heartbeat_interval: 30,
  
  // Sort priority for connection states
  status_priority: {
    invalid: 0,
    disconnected: 1,
    degraded: 2,
    unknown: 3,
    never_connected: 4,
    connected: 5,
    disabled: 6,
  } as Record<RuntimeStatus, number>,
};

// ==========================================================================
// RUNTIME REGISTRY HELPERS
// ==========================================================================

/**
 * Calculate connection status based on heartbeat and event activity
 */
export function calculateConnectionStatus(runtime: Runtime): RuntimeStatus {
  // If explicitly disabled
  if (runtime.disabled_at) {
    return 'disabled';
  }

  const now = Date.now();
  const lastHeartbeat = runtime.last_heartbeat_at ? new Date(runtime.last_heartbeat_at).getTime() : null;
  const lastEvent = runtime.last_event_at ? new Date(runtime.last_event_at).getTime() : null;
  const lastActivity = Math.max(lastHeartbeat || 0, lastEvent || 0);

  // Never connected
  if (!lastHeartbeat && !lastEvent) {
    return 'never_connected';
  }

  const secondsSinceActivity = (now - lastActivity) / 1000;

  // Disconnected
  if (secondsSinceActivity > RUNTIME_CONFIG.heartbeat_timeout) {
    return 'disconnected';
  }

  // Degraded (slow heartbeat or backlog)
  if (secondsSinceActivity > RUNTIME_CONFIG.degraded_threshold) {
    return 'degraded';
  }

  // Connected
  return 'connected';
}

/**
 * Calculate telemetry health state
 */
export function calculateTelemetryHealth(runtime: Runtime, events: any[]): TelemetryHealthState {
  const runtimeEvents = events.filter((e: any) => e.runtime_id === runtime.runtime_id);
  
  const newTelemetryCaps = runtime.capabilities?.telemetry;
  const legacyTelemetryFlag = runtime.public_capabilities?.telemetry;
  const hasTelemetry =
    (Array.isArray(newTelemetryCaps) && newTelemetryCaps.length > 0) || legacyTelemetryFlag === true;

  if (!hasTelemetry) {
    return 'unsupported';
  }

  if (runtimeEvents.length === 0) {
    return 'unknown';
  }

  // Check for backlog
  const pendingEvents = runtimeEvents.filter((e: any) => {
    const received = new Date(e.received_at).getTime();
    const occurred = new Date(e.occurred_at).getTime();
    return (received - occurred) > RUNTIME_CONFIG.receipt_delay_threshold;
  });

  if (pendingEvents.length > RUNTIME_CONFIG.backlog_threshold) {
    return 'backlogged';
  }

  // Check for delayed events
  const delayedEvents = runtimeEvents.filter((e: any) => {
    const received = new Date(e.received_at).getTime();
    const occurred = new Date(e.occurred_at).getTime();
    return (received - occurred) > RUNTIME_CONFIG.receipt_delay_threshold / 2;
  });

  if (delayedEvents.length > 0) {
    return 'delayed';
  }

  return 'healthy';
}

/**
 * Calculate signature verification state
 */
export function calculateSignatureStatus(runtime: Runtime, events: any[]): SignatureState {
  const runtimeEvents = events.filter((e: any) => e.runtime_id === runtime.runtime_id);
  
  if (!runtime.capabilities?.integrity?.includes('event.signing') && 
      !runtime.public_capabilities?.supports_signatures) {
    return 'unsupported';
  }

  if (runtimeEvents.length === 0) {
    return 'unknown';
  }

  const signedEvents = runtimeEvents.filter((e: any) => e.integrity.signature);
  const unsignedEvents = runtimeEvents.filter((e: any) => !e.integrity.signature);

  // Check for invalid signatures before partial/unsigned so the more
  // serious "invalid" state is never masked by a coexisting unsigned event.
  const invalidSigEvents = runtimeEvents.filter((e: any) =>
    e.integrity_status === 'invalid_signature'
  );

  if (invalidSigEvents.length > 0) {
    return 'invalid';
  }

  if (unsignedEvents.length > 0 && signedEvents.length === 0) {
    return 'unsigned';
  }

  if (unsignedEvents.length > 0) {
    return 'partial';
  }

  return 'verified';
}

/**
 * Calculate sequence state
 */
export function calculateSequenceStatus(runtime: Runtime, events: any[]): SequenceState {
  const runtimeEvents = events.filter((e: any) => e.runtime_id === runtime.runtime_id);
  
  if (!runtime.capabilities?.integrity?.includes('sequence.reporting') && 
      !runtime.public_capabilities?.supports_event_chains) {
    return 'unavailable';
  }

  if (runtimeEvents.length === 0) {
    return 'unknown';
  }

  // Check for sequence gaps
  const sequenceGaps = detectSequenceGaps(runtime.runtime_id, events);
  if (sequenceGaps.length > 0) {
    return 'gap_detected';
  }

  // Check for out of order
  const outOfOrderEvents = runtimeEvents.filter((e: any) => 
    e.integrity_status === 'out_of_order'
  );
  if (outOfOrderEvents.length > 0) {
    return 'out_of_order';
  }

  return 'continuous';
}

/**
 * Detect sequence gaps for a runtime
 */
export function detectSequenceGaps(runtimeId: string, events: any[]): number[] {
  const runtimeEvents = events
    .filter((e: any) => e.runtime_id === runtimeId && e.session_id)
    .sort((a: any, b: any) => a.sequence_number - b.sequence_number);
  
  const gaps: number[] = [];
  let expectedSeq = 1;
  
  for (const event of runtimeEvents) {
    if (event.sequence_number > expectedSeq) {
      for (let i = expectedSeq; i < event.sequence_number; i++) {
        gaps.push(i);
      }
    }
    expectedSeq = event.sequence_number + 1;
  }
  
  return gaps;
}

/**
 * Get runtime activity summary
 */
export function getRuntimeActivitySummary(runtimeId: string, 
  events: any[], 
  sessions: any[], 
  commands: any[], 
  alerts: any[]
): any {
  const now = new Date();
  const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const oneHourAgo = new Date(now.getTime() - 3600000);
  
  const runtimeEvents = events.filter((e: any) => e.runtime_id === runtimeId);
  const runtimeSessions = sessions.filter((s: any) => s.runtime_id === runtimeId);
  const runtimeCommands = commands.filter((c: any) => c.runtime_id === runtimeId);
  const runtimeAlerts = alerts.filter((a: any) => a.runtime_id === runtimeId);
  
  // Events today
  const eventsToday = runtimeEvents.filter((e: any) => new Date(e.received_at) >= todayStart);
  
  // Events last hour
  const eventsLastHour = runtimeEvents.filter((e: any) => new Date(e.received_at) >= oneHourAgo);
  
  // Active sessions
  const activeSessions = runtimeSessions.filter((s: any) => s.status === 'active');
  const completedSessions = runtimeSessions.filter((s: any) => s.status === 'completed');
  const failedSessions = runtimeSessions.filter((s: any) => s.status === 'failed');
  
  // Open alerts
  const openAlerts = runtimeAlerts.filter((a: any) => a.status === 'open');
  
  // Pending approvals
  const pendingApprovals = runtimeCommands.filter((c: any) => c.status === 'approval_pending');
  const activeCommands = runtimeCommands.filter((c: any) => 
    c.status === 'executing' || c.status === 'submitted'
  );
  
  // Warning and critical events
  const warningEvents = runtimeEvents.filter((e: any) => e.severity === 'warning');
  const criticalEvents = runtimeEvents.filter((e: any) => e.severity === 'critical' || e.severity === 'error');
  
  return {
    events_received_today: eventsToday.length,
    events_received_last_hour: eventsLastHour.length,
    active_sessions: activeSessions.length,
    completed_sessions: completedSessions.length,
    failed_operations: failedSessions.length,
    warning_events: warningEvents.length,
    critical_events: criticalEvents.length,
    open_alerts: openAlerts.length,
    pending_approvals: pendingApprovals.length,
    active_commands: activeCommands.length,
  };
}

/**
 * Get runtime health metrics
 */
export function getRuntimeHealthMetrics(runtimeId: string, events: any[]): any {
  const runtimeEvents = events.filter((e: any) => e.runtime_id === runtimeId);
  
  if (runtimeEvents.length === 0) {
    return {
      disconnect_count: 0,
      current_backlog: 0,
    };
  }

  // Calculate receipt delays
  const delays = runtimeEvents
    .filter((e: any) => e.occurred_at && e.received_at)
    .map((e: any) => {
      const received = new Date(e.received_at).getTime();
      const occurred = new Date(e.occurred_at).getTime();
      return received - occurred;
    })
    .filter((d: number) => d >= 0);
  
  const avgDelay = delays.length > 0 
    ? delays.reduce((a: number, b: number) => a + b, 0) / delays.length 
    : 0;
  
  const sortedDelays = [...delays].sort((a: number, b: number) => a - b);
  const p95Index = Math.ceil(sortedDelays.length * 0.95) - 1;
  const p95Delay = p95Index >= 0 ? sortedDelays[p95Index] : 0;
  
  // Event rate (per minute)
  const timeRange = runtimeEvents.length > 1 
    ? new Date(runtimeEvents[0].received_at).getTime() - 
      new Date(runtimeEvents[runtimeEvents.length - 1].received_at).getTime()
    : 0;
  const minutes = timeRange > 0 ? timeRange / 60000 : 1;
  const eventRate = runtimeEvents.length / minutes;
  
  // Backlog estimation
  const pendingEvents = runtimeEvents.filter((e: any) => {
    const received = new Date(e.received_at).getTime();
    const occurred = new Date(e.occurred_at).getTime();
    return (received - occurred) > RUNTIME_CONFIG.receipt_delay_threshold;
  });
  
  return {
    last_heartbeat_at: runtimeEvents[0]?.received_at,
    last_event_at: runtimeEvents[0]?.received_at,
    average_receipt_delay_ms: Math.round(avgDelay),
    p95_receipt_delay_ms: Math.round(p95Delay),
    event_rate_per_minute: Math.round(eventRate * 100) / 100,
    disconnect_count: 0, // Would track actual disconnections
    current_backlog: pendingEvents.length,
    oldest_pending_event_age_ms: pendingEvents.length > 0 
      ? Math.max(...pendingEvents.map((e: any) => {
          const received = new Date(e.received_at).getTime();
          const occurred = new Date(e.occurred_at).getTime();
          return received - occurred;
        }))
      : undefined,
  };
}

/**
 * Get runtime trust metrics
 */
export function getRuntimeTrustMetrics(runtimeId: string, events: any[]): any {
  const runtimeEvents = events.filter((e: any) => e.runtime_id === runtimeId);
  
  const signedEvents = runtimeEvents.filter((e: any) => e.integrity.signature);
  const unsignedEvents = runtimeEvents.filter((e: any) => !e.integrity.signature);
  const totalEvents = runtimeEvents.length;
  
  const signatureVerificationRate = totalEvents > 0 
    ? signedEvents.length / totalEvents 
    : 0;
  
  const invalidSigEvents = runtimeEvents.filter((e: any) => 
    e.integrity_status === 'invalid_signature'
  );
  
  const payloadHashVerified = runtimeEvents.filter((e: any) => 
    e.integrity.payload_hash && e.integrity.payload_hash.startsWith('sha256:')
  );
  const payloadHashVerificationRate = totalEvents > 0 
    ? payloadHashVerified.length / totalEvents 
    : 0;
  
  // Sequence metrics
  const sequenceGaps = detectSequenceGaps(runtimeId, events);
  const duplicateEvents = runtimeEvents.filter((e: any) => 
    e.integrity_status === 'duplicate'
  );
  const outOfOrderEvents = runtimeEvents.filter((e: any) => 
    e.integrity_status === 'out_of_order'
  );
  
  const lastSequenceNumber = runtimeEvents.length > 0 
    ? Math.max(...runtimeEvents.map((e: any) => e.sequence_number))
    : undefined;
  
  // Schema violations
  const unsupportedSchemaEvents = runtimeEvents.filter((e: any) => 
    e.integrity_status === 'verification_error'
  );
  
  return {
    signature_algorithm: 'Ed25519',
    active_public_key_id: runtimeId + '_pub_key',
    signature_verification_rate: Math.round(signatureVerificationRate * 10000) / 10000,
    invalid_signature_count: invalidSigEvents.length,
    last_invalid_signature_at: invalidSigEvents.length > 0 
      ? invalidSigEvents[0].received_at
      : undefined,
    payload_hash_verification_rate: Math.round(payloadHashVerificationRate * 10000) / 10000,
    sequence_state: calculateSequenceStatus({ runtime_id: runtimeId } as Runtime, events),
    last_sequence_number: lastSequenceNumber,
    detected_gaps: sequenceGaps,
    duplicate_event_count: duplicateEvents.length,
    unsupported_schema_count: unsupportedSchemaEvents.length,
  };
}

/**
 * Get complete runtime detail with computed metrics
 */
export function getRuntimeDetail(runtime: Runtime, 
  events: any[], 
  sessions: any[], 
  commands: any[], 
  alerts: any[]
): any {
  if (!runtime) return null;

  return {
    ...runtime,
    connection_status: calculateConnectionStatus(runtime),
    telemetry_health: calculateTelemetryHealth(runtime, events),
    signature_status: calculateSignatureStatus(runtime, events),
    sequence_status: calculateSequenceStatus(runtime, events),
    health_metrics: getRuntimeHealthMetrics(runtime.runtime_id, events),
    trust_metrics: getRuntimeTrustMetrics(runtime.runtime_id, events),
    activity_summary: getRuntimeActivitySummary(runtime.runtime_id, events, sessions, commands, alerts),
  };
}

/**
 * Convert new capabilities format to legacy format
 */
export function convertCapabilitiesToLegacy(runtimeId: string, capabilities?: RuntimeCapabilities): any {
  if (!capabilities) {
    return {
      telemetry: false,
      commands: [],
      event_categories: [],
      supports_signatures: false,
      supports_event_chains: false,
    };
  }

  const hasTelemetry = capabilities.telemetry && capabilities.telemetry.length > 0;
  const commands = capabilities.commands || [];
  const eventCategories = capabilities.telemetry || [];
  const hasSignatures = capabilities.integrity?.includes('event.signing');
  const hasChains = capabilities.integrity?.includes('sequence.reporting') || 
                   capabilities.integrity?.includes('payload.hashing');

  return {
    telemetry: hasTelemetry,
    commands: commands,
    event_categories: eventCategories,
    supports_signatures: !!hasSignatures,
    supports_event_chains: !!hasChains,
  };
}

/**
 * Register a new runtime with full capability support
 */
export function registerRuntime(registrationData: {
  name: string;
  runtime_id?: string;
  description?: string;
  runtime_type: any;
  environment: string;
  tenant_id?: string;
  base_url?: string;
  region?: string;
  deployment_identifier?: string;
  owner?: string;
  protocol_versions?: string[];
  active_protocol_version?: string;
  event_schema_versions?: string[];
  active_event_schema_version?: string;
  command_schema_versions?: string[];
  active_command_schema_version?: string;
  capabilities?: RuntimeCapabilities;
  heartbeat_supported?: boolean;
  heartbeat_interval_seconds?: number;
  public_key_id?: string;
  signature_algorithm?: string;
}, defaultTenantId: string): Runtime {
  const runtimeId = registrationData.runtime_id || `rt_${Date.now()}_${Math.random().toString(36).substr(2, 4)}`;
  const tenantId = registrationData.tenant_id || defaultTenantId;
  
  const runtime: Runtime = {
    runtime_id: runtimeId,
    tenant_id: tenantId,
    name: registrationData.name,
    description: registrationData.description || '',
    runtime_type: registrationData.runtime_type,
    environment: registrationData.environment as any,
    connection_status: 'never_connected',
    telemetry_health: 'unknown',
    signature_status: 'unknown',
    sequence_status: 'unknown',
    registered_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    protocol_versions: registrationData.protocol_versions || ['v1.0.0'],
    active_protocol_version: registrationData.active_protocol_version || 'v1.0.0',
    event_schema_versions: registrationData.event_schema_versions || ['1.0'],
    active_event_schema_version: registrationData.active_event_schema_version || '1.0',
    command_schema_versions: registrationData.command_schema_versions || [],
    active_command_schema_version: registrationData.active_command_schema_version || '',
    compatibility_status: 'compatible',
    capabilities: registrationData.capabilities || {},
    capability_descriptor_version: '1.0',
    heartbeat_supported: registrationData.heartbeat_supported !== false,
    heartbeat_interval_seconds: registrationData.heartbeat_interval_seconds || RUNTIME_CONFIG.default_heartbeat_interval,
    base_url: registrationData.base_url,
    telemetry_source_type: 'http_push',
    region: registrationData.region,
    deployment_identifier: registrationData.deployment_identifier,
    owner: registrationData.owner,
    tenant: registrationData.tenant_id,
    // Legacy fields for backwards compatibility
    status: 'online',
    command_support: true,
    public_version: registrationData.active_protocol_version || 'v1.0.0',
    public_key_id: registrationData.public_key_id || `${runtimeId}_pub`,
    public_capabilities: convertCapabilitiesToLegacy(runtimeId, registrationData.capabilities),
  };

  return runtime;
}

/**
 * Process a heartbeat from a runtime
 */
export function processHeartbeat(heartbeat: RuntimeHeartbeat, runtimes: Runtime[]): void {
  const runtime = runtimes.find(r => r.runtime_id === heartbeat.runtime_id);
  if (!runtime) return;

  runtime.last_heartbeat_at = heartbeat.occurred_at;
  runtime.updated_at = new Date().toISOString();

  // Update protocol/schema versions if provided
  if (heartbeat.protocol_version) {
    if (!runtime.protocol_versions.includes(heartbeat.protocol_version)) {
      runtime.protocol_versions.push(heartbeat.protocol_version);
    }
    runtime.active_protocol_version = heartbeat.protocol_version;
  }
  if (heartbeat.event_schema_version) {
    if (!runtime.event_schema_versions.includes(heartbeat.event_schema_version)) {
      runtime.event_schema_versions.push(heartbeat.event_schema_version);
    }
    runtime.active_event_schema_version = heartbeat.event_schema_version;
  }
}

/**
 * Disable a runtime
 */
export function disableRuntime(runtime: Runtime, disabledBy: string, reason?: string): void {
  runtime.disabled_at = new Date().toISOString();
  runtime.updated_at = new Date().toISOString();
}

/**
 * Enable a runtime
 */
export function enableRuntime(runtime: Runtime, enabledBy: string): void {
  runtime.disabled_at = undefined;
  runtime.updated_at = new Date().toISOString();
}

/**
 * Update runtime capabilities
 */
export function updateRuntimeCapabilities(
  runtime: Runtime,
  capabilities: RuntimeCapabilities,
  updatedBy: string
): void {
  runtime.capabilities = capabilities;
  runtime.capability_descriptor_version = '1.0';
  runtime.updated_at = new Date().toISOString();
  runtime.public_capabilities = convertCapabilitiesToLegacy(runtime.runtime_id, capabilities);
}

// Cryptographic utilities for runtime registry
export function canonicalizeJson(obj: any): string {
  if (obj === null || obj === undefined) {
    return JSON.stringify(obj);
  }
  if (typeof obj !== 'object') {
    return JSON.stringify(obj);
  }
  if (Array.isArray(obj)) {
    return '[' + obj.map(canonicalizeJson).join(',') + ']';
  }
  const keys = Object.keys(obj)
    .filter((k) => obj[k] !== undefined)
    .sort();
  const sortedPairs = keys.map((key) => JSON.stringify(key) + ':' + canonicalizeJson(obj[key]));
  return '{' + sortedPairs.join(',') + '}';
}

export function computePayloadHash(payload: Record<string, any>): string {
  const canonical = canonicalizeJson(payload);
  return 'sha256:' + crypto.createHash('sha256').update(canonical).digest('hex');
}

export function computeChainHash(prevChainHash: string, payloadHash: string, sequenceNumber: number): string {
  const input = `${prevChainHash}|${payloadHash}|${sequenceNumber}`;
  return 'sha256:' + crypto.createHash('sha256').update(input).digest('hex');
}

export function generateSignature(data: string, secretKey: string = 'ratter-secret-key-2026'): string {
  return crypto.createHmac('sha256', secretKey).update(data).digest('base64');
}
