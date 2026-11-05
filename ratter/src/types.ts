export type UserRole =
  | 'viewer'
  | 'analyst'
  | 'operator'
  | 'approver'
  | 'administrator'
  | 'auditor'
  | 'security_administrator';

export interface User {
  user_id: string;
  tenant_id: string;
  email: string;
  display_name: string;
  role: UserRole;
  status: 'active' | 'suspended';
  last_login_at: string;
}

export interface Tenant {
  tenant_id: string;
  name: string;
  slug: string;
  status: 'active' | 'archived';
  created_at: string;
  default_timezone: string;
}

// ============================================================================
// RUNTIME REGISTRY TYPES (Iteration 003)
// ============================================================================

export type RuntimeType =
  | 'sherlock'
  | 'archengine'
  | 'chimera'
  | 'control_tower'
  | 'external_agent'
  | 'customer_runtime'
  | 'simulator'
  | 'test_harness'
  | 'behavioral_runtime'
  | 'agent_runtime'
  | 'unknown';

export type RuntimeStatus =
  | 'connected'
  | 'degraded'
  | 'disconnected'
  | 'never_connected'
  | 'disabled'
  | 'unknown';

export type TelemetryHealthState =
  | 'healthy'
  | 'delayed'
  | 'backlogged'
  | 'invalid'
  | 'paused'
  | 'unsupported'
  | 'unknown';

export type SignatureState =
  | 'verified'
  | 'partial'
  | 'invalid'
  | 'unsigned'
  | 'unsupported'
  | 'unknown';

export type SequenceState =
  | 'continuous'
  | 'gap_detected'
  | 'out_of_order'
  | 'unavailable'
  | 'unknown';

export type CapabilityState =
  | 'supported'
  | 'unsupported'
  | 'disabled'
  | 'restricted'
  | 'unknown';

// Capability categories
export type CapabilityCategory =
  | 'telemetry'
  | 'sessions'
  | 'jobs'
  | 'exports'
  | 'integrity'
  | 'commands'
  | 'approvals'
  | 'policies'
  | 'recovery'
  | 'heartbeats'
  | 'causal_references'
  | 'evaluation';

// Runtime Capability Descriptor
export interface RuntimeCapabilities {
  telemetry?: string[];
  sessions?: string[];
  jobs?: string[];
  exports?: string[];
  integrity?: string[];
  commands?: string[];
  approvals?: string[];
  policies?: string[];
  recovery?: string[];
  heartbeats?: string[];
  causal_references?: string[];
  evaluation?: string[];
}

// Heartbeat payload
export interface RuntimeHeartbeat {
  runtime_id: string;
  occurred_at: string;
  status: 'online' | 'degraded' | 'offline';
  protocol_version: string;
  event_schema_version: string;
  // Optional safe health fields
  publisher_backlog_count?: number;
  oldest_pending_telemetry_age_ms?: number;
  publisher_state?: string;
  clock_offset_estimate_ms?: number;
}

// Runtime Health Metrics
export interface RuntimeHealthMetrics {
  last_heartbeat_at?: string;
  last_event_at?: string;
  average_receipt_delay_ms?: number;
  p95_receipt_delay_ms?: number;
  event_rate_per_minute?: number;
  disconnect_count: number;
  current_backlog: number;
  oldest_pending_event_age_ms?: number;
}

// Runtime Trust & Integrity Metrics
export interface RuntimeTrustMetrics {
  signature_algorithm?: string;
  active_public_key_id?: string;
  signature_verification_rate?: number; // 0.0 - 1.0
  invalid_signature_count: number;
  last_invalid_signature_at?: string;
  payload_hash_verification_rate?: number; // 0.0 - 1.0
  sequence_state: SequenceState;
  last_sequence_number?: number;
  detected_gaps: number[];
  duplicate_event_count: number;
  unsupported_schema_count: number;
}

// Runtime Protocol & Schema Info
export interface RuntimeProtocolInfo {
  protocol_versions: string[];
  active_protocol_version: string;
  event_schema_versions: string[];
  active_event_schema_version: string;
  command_schema_versions: string[];
  active_command_schema_version: string;
  compatibility_status: 'compatible' | 'deprecated' | 'incompatible' | 'unknown';
}

// Runtime Activity Summary
export interface RuntimeActivitySummary {
  events_received_today: number;
  events_received_last_hour: number;
  active_sessions: number;
  completed_sessions: number;
  failed_operations: number;
  warning_events: number;
  critical_events: number;
  open_alerts: number;
  pending_approvals: number;
  active_commands: number;
}

// Complete Runtime Model (Iteration 003)
export interface Runtime {
  runtime_id: string;
  tenant_id: string;
  name: string;
  description: string;
  runtime_type: RuntimeType;
  environment: 'production' | 'staging' | 'development' | 'evaluation' | 'testing';
  
  // Status states
  connection_status: RuntimeStatus;
  telemetry_health: TelemetryHealthState;
  signature_status: SignatureState;
  sequence_status: SequenceState;
  
  // Timestamps
  registered_at: string;
  updated_at?: string;
  last_heartbeat_at?: string;
  last_event_at?: string;
  disabled_at?: string;
  
  // Protocol & Schema
  protocol_versions: string[];
  active_protocol_version: string;
  event_schema_versions: string[];
  active_event_schema_version: string;
  command_schema_versions: string[];
  active_command_schema_version: string;
  compatibility_status: 'compatible' | 'deprecated' | 'incompatible' | 'unknown';
  
  // Capabilities
  capabilities: RuntimeCapabilities;
  capability_descriptor_version: string;
  
  // Heartbeat configuration
  heartbeat_supported: boolean;
  heartbeat_interval_seconds?: number;
  
  // Connection info (non-sensitive)
  base_url?: string;
  telemetry_source_type?: 'http_push' | 'stream_consumer' | 'websocket';
  region?: string;
  deployment_identifier?: string;
  
  // Ownership
  owner?: string;
  tenant?: string;
  
  // Legacy fields (deprecated but kept for backwards compatibility)
  status?: 'online' | 'degraded' | 'offline' | 'unregistered';
  command_support?: boolean;
  public_version?: string;
  public_capabilities?: {
    telemetry: boolean;
    commands: string[];
    event_categories: string[];
    supports_signatures: boolean;
    supports_event_chains: boolean;
  };
  public_key_id?: string;
  
  // Sensitive fields - should NOT be exposed to frontend
  secret_key?: string;
  private_verification_key?: string;
  transport_credentials?: Record<string, any>;
}

export interface RuntimeKey {
  key_id: string;
  runtime_id: string;
  public_key_pem: string;
  status: 'active' | 'retired';
  created_at: string;
  activated_at: string;
  retired_at?: string;
}

// Runtime Detail (extended runtime with computed metrics)
export interface RuntimeDetail extends Runtime {
  health_metrics: RuntimeHealthMetrics;
  trust_metrics: RuntimeTrustMetrics;
  activity_summary: RuntimeActivitySummary;
  
  // Computed display fields
  display_last_heartbeat_ago?: string;
  display_last_event_ago?: string;
  display_receipt_delay?: string;
}

// Runtime Instance (kept for backwards compatibility)
export interface RuntimeInstance {
  instance_id: string;
  runtime_id: string;
  tenant_id: string;
  name: string;
  environment: string;
  region: string;
  status: 'healthy' | 'warning' | 'critical' | 'offline';
  started_at: string;
  last_heartbeat_at: string;
  public_build_version: string;
  public_protocol_version: string;
}

// ============================================================================
// END RUNTIME REGISTRY TYPES
// ============================================================================

export interface Session {
  session_id: string;
  tenant_id: string;
  runtime_id: string;
  instance_id: string;
  external_session_id: string;
  status: 'active' | 'paused' | 'completed' | 'terminated' | 'failed';
  started_at: string;
  ended_at?: string;
  actor_reference?: string;
  subject_reference?: string;
  scenario_reference?: string;
  baseline_group?: string;
  comparison_group?: string;
  tags: string[];
  event_count: number;
  turn_count: number;
  integrity_status: IntegrityStatus;
}

export interface Turn {
  turn_id: string;
  tenant_id: string;
  session_id: string;
  external_turn_id: string;
  sequence_number: number;
  started_at: string;
  completed_at?: string;
  status: 'in_progress' | 'completed' | 'failed';
  input_reference?: string;
  output_reference?: string;
}

export type EventCategory =
  | 'runtime'
  | 'session'
  | 'turn'
  | 'state'
  | 'mode'
  | 'policy'
  | 'memory'
  | 'safety'
  | 'performance'
  | 'cost'
  | 'integration'
  | 'command'
  | 'operator'
  | 'security'
  | 'system'
  | 'unknown';

export type EventSeverity = 'debug' | 'info' | 'notice' | 'warning' | 'error' | 'critical';

export type IntegrityStatus =
  | 'unverified'
  | 'verified'
  | 'invalid_hash'
  | 'invalid_signature'
  | 'broken_chain'
  | 'sequence_gap'
  | 'duplicate'
  | 'out_of_order'
  | 'missing_reference'
  | 'verification_error';

export type SensitivityLevel = 'public' | 'internal' | 'confidential' | 'restricted';

export interface TelemetryEvent {
  schema_version: string;
  event_id: string;
  tenant_id: string;
  runtime_id: string;
  instance_id: string;
  session_id: string;
  turn_id?: string;
  external_event_id: string;
  sequence_number: number;
  occurred_at: string;
  received_at: string;
  event_type: string;
  event_category: EventCategory;
  severity: EventSeverity;
  component_category: string;
  component_reference?: string;
  reason_code?: string;
  public_summary: string;
  public_explanation?: string;
  previous_public_value?: string;
  new_public_value?: string;
  actor_type?: string;
  actor_reference?: string;
  correlation_id?: string;
  causation_id?: string;
  trace_id?: string;
  parent_event_id?: string;
  evidence_references?: string[];
  command_id?: string;
  payload: Record<string, any>;
  integrity: {
    payload_hash: string;
    previous_chain_hash: string;
    chain_hash: string;
    signature?: string;
    signature_key_id?: string;
  };
  integrity_status: IntegrityStatus;
  sensitivity: SensitivityLevel;
  retention_class: 'ephemeral' | 'standard' | 'extended' | 'legal_hold' | 'permanent_audit';
  tags: string[];
}

export interface TelemetryEnvelope {
  eventId: string;
  eventType: string;
  eventVersion: number;
  schemaVersion: number;
  runtimeId: string;
  service: string;
  environment: string;
  occurredAt: string;
  publishedAt: string;
  correlationId: string;
  causationId: string | null;
  orderingScope: string;
  orderingKey: string;
  sequence: number;
  producer: {
    application: string;
    version: string;
    gitCommit: string;
    deploymentId?: string;
    buildId?: string;
    region?: string;
    instanceId?: string;
  };
  subject: {
    caseId: string | null;
    investigationId: string | null;
    jobId: string | null;
    exportId: string | null;
  };
  payload: Record<string, any>;
  payloadHash: string;
  signatureAlgorithm: string;
  signatureKeyId: string;
  signature: string;
}

export interface StoredEvent {
  eventId: string;
  runtimeId: string;
  eventType: string;
  eventVersion: number;
  schemaVersion: number;
  occurredAt: string;
  publishedAt: string;
  receivedAt: string;
  persistedAt: string;
  correlationId: string;
  causationId: string | null;
  orderingScope: string;
  orderingKey: string;
  sequence: number;
  payloadHash: string;
  signatureKeyId: string;
  verification: {
    authenticated: boolean;
    hashValid: boolean;
    signatureValid: boolean;
    schemaValid: boolean;
    sequenceStatus: 'first' | 'in_order' | 'gap' | 'out_of_order' | 'duplicate' | 'conflict';
  };
  event: TelemetryEnvelope;
}

export type CommandRiskLevel = 'low' | 'moderate' | 'high' | 'critical';

export type ApprovalPolicy =
  | 'none'
  | 'single_approver'
  | 'two_person'
  | 'administrator_only'
  | 'security_administrator_only';

export type CommandStatus =
  | 'draft'
  | 'submitted'
  | 'approval_pending'
  | 'accepted'
  | 'rejected'
  | 'executing'
  | 'completed'
  | 'failed'
  | 'expired'
  | 'cancelled';

export interface CommandApproval {
  approval_id: string;
  command_id: string;
  tenant_id: string;
  approver_user_id: string;
  approver_name: string;
  decision: 'approved' | 'rejected';
  comment?: string;
  created_at: string;
}

export interface AdministrativeCommand {
  command_id: string;
  tenant_id: string;
  runtime_id: string;
  instance_id?: string;
  session_id?: string;
  requested_by_user_id: string;
  requested_by_user_name: string;
  command_type: string;
  command_category: string;
  target_type: 'runtime' | 'instance' | 'session' | 'configuration' | 'access';
  target_reference: string;
  requested_parameters: Record<string, any>;
  justification: string;
  risk_level: CommandRiskLevel;
  approval_policy: ApprovalPolicy;
  status: CommandStatus;
  created_at: string;
  submitted_at?: string;
  accepted_at?: string;
  completed_at?: string;
  expires_at: string;
  idempotency_key: string;
  correlation_id: string;
  runtime_command_reference?: string;
  result_summary?: string;
  result_payload?: Record<string, any>;
  failure_code?: string;
  failure_message?: string;
  approvals: CommandApproval[];
}

export type AlertSeverity = 'info' | 'warning' | 'error' | 'critical';
export type AlertStatus = 'open' | 'acknowledged' | 'investigating' | 'resolved' | 'dismissed';

export interface Alert {
  alert_id: string;
  tenant_id: string;
  runtime_id: string;
  instance_id?: string;
  session_id?: string;
  alert_type: string;
  severity: AlertSeverity;
  status: AlertStatus;
  title: string;
  summary: string;
  detected_at: string;
  acknowledged_at?: string;
  resolved_at?: string;
  assigned_to_user_id?: string;
  assigned_to_user_name?: string;
  source_event_ids: string[];
  is_ratter_generated: boolean;
  metadata?: Record<string, any>;
}

export interface Annotation {
  annotation_id: string;
  tenant_id: string;
  event_id?: string;
  session_id?: string;
  created_by_user_id: string;
  created_by_user_name: string;
  annotation_type: 'note' | 'investigation' | 'audit_tag';
  body: string;
  created_at: string;
  updated_at: string;
  visibility: 'tenant_public' | 'operator_only' | 'auditor_only';
}

export interface ComparisonResult {
  comparison_id: string;
  baseline_session_id: string;
  target_session_id: string;
  created_at: string;
  aligned_turns: Array<{
    turn_sequence: number;
    baseline_events: number;
    target_events: number;
    baseline_public_state?: string;
    target_public_state?: string;
    match_status: 'same' | 'different' | 'missing_left' | 'missing_right';
    differences_summary?: string;
  }>;
  summary_metrics: {
    total_events_diff: number;
    state_changes_baseline: number;
    state_changes_target: number;
    alerts_baseline: number;
    alerts_target: number;
    cost_diff_percentage: number;
    latency_diff_ms: number;
  };
}

export interface ExportPackage {
  export_id: string;
  tenant_id: string;
  requested_by_user_id: string;
  export_type: 'session_evidence' | 'timeline_json' | 'audit_report' | 'full_package';
  scope_type: 'session' | 'runtime' | 'date_range';
  scope_reference: string;
  format: 'zip' | 'json' | 'markdown';
  status: 'pending' | 'processing' | 'completed' | 'failed';
  created_at: string;
  completed_at?: string;
  checksum: string;
  download_url?: string;
  expires_at: string;
  redactions_applied: string[];
  record_count: number;
}

export interface AuditRecord {
  audit_id: string;
  tenant_id: string;
  occurred_at: string;
  actor_type: 'user' | 'system' | 'runtime';
  actor_id: string;
  actor_name: string;
  action: string;
  resource_type: string;
  resource_id: string;
  result: 'success' | 'failure' | 'denied';
  ip_address: string;
  user_agent: string;
  correlation_id: string;
  details: string;
  payload_hash: string;
  previous_chain_hash: string;
  chain_hash: string;
}

export interface EvaluationDefinition {
  evaluation_id: string;
  name: string;
  description: string;
  runtime_id: string;
  scenario_reference: string;
  repetitions: number;
  expected_event_types: string[];
  forbidden_outcomes: string[];
  max_latency_ms: number;
  max_cost_usd: number;
  status: 'idle' | 'running' | 'completed' | 'failed';
  last_run_at?: string;
  last_pass_rate?: number;
}

// Filter and sort types for runtime registry
export interface RuntimeFilter {
  status?: RuntimeStatus[];
  runtime_type?: RuntimeType[];
  environment?: string[];
  tenant?: string[];
  telemetry_health?: TelemetryHealthState[];
  signature_status?: SignatureState[];
  has_open_alerts?: boolean;
  capability?: string;
}

export type RuntimeSortField =
  | 'name'
  | 'status'
  | 'last_heartbeat'
  | 'events_today'
  | 'open_alerts'
  | 'receipt_delay'
  | 'registration_date';

export type RuntimeSortOrder = 'asc' | 'desc';

export interface CausalNode {
  nodeId: string;
  type: 'runtime' | 'case' | 'job' | 'ingestion' | 'reconstruction' | 'investigation' | 'export' | 'telemetry_event' | 'integrity_warning' | 'access_decision';
  label: string;
  runtimeId: string;
  metadata: Record<string, any>;
  createdAt: string;
}

export interface CausalEdge {
  edgeId: string;
  sourceNodeId: string;
  targetNodeId: string;
  type: 'emitted' | 'contains' | 'caused' | 'belongs_to' | 'follows' | 'recovery_after' | 'completion_after';
  metadata: Record<string, any>;
  createdAt: string;
}
