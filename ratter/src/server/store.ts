import {
  Tenant,
  User,
  Runtime,
  RuntimeInstance,
  Session,
  Turn,
  TelemetryEvent,
  AdministrativeCommand,
  CommandApproval,
  Alert,
  Annotation,
  AuditRecord,
  EvaluationDefinition,
  ComparisonResult,
  ExportPackage,
  IntegrityStatus,
  EventSeverity,
  EventCategory,
  CommandRiskLevel,
  ApprovalPolicy,
  CommandStatus,
} from '../types.js';

import {
  canonicalizeJson,
  computePayloadHash,
  computeChainHash,
  generateSignature,
  calculateConnectionStatus,
  calculateTelemetryHealth,
  calculateSignatureStatus,
  calculateSequenceStatus,
  detectSequenceGaps,
  getRuntimeActivitySummary,
  getRuntimeHealthMetrics,
  getRuntimeTrustMetrics,
  getRuntimeDetail,
  convertCapabilitiesToLegacy,
  registerRuntime,
  processHeartbeat,
  disableRuntime,
  enableRuntime,
  updateRuntimeCapabilities,
} from './runtimeRegistry.js';

// --- Store State ---
export interface StoreData {
  tenants: Tenant[];
  users: User[];
  runtimes: Runtime[];
  instances: RuntimeInstance[];
  sessions: Session[];
  turns: Turn[];
  events: TelemetryEvent[];
  commands: AdministrativeCommand[];
  alerts: Alert[];
  annotations: Annotation[];
  auditRecords: AuditRecord[];
  evaluations: EvaluationDefinition[];
  exports: ExportPackage[];
  simulatorRunning: boolean;
  simulatorSpeedMs: number;
}

const DEFAULT_TENANT_ID = 'tenant_acme_corp';

class RatterStore {
  public data: StoreData;
  private lastAuditChainHash: string = 'sha256:0000000000000000000000000000000000000000000000000000000000000000';

  constructor() {
    this.data = {
      tenants: [],
      users: [],
      runtimes: [],
      instances: [],
      sessions: [],
      turns: [],
      events: [],
      commands: [],
      alerts: [],
      annotations: [],
      auditRecords: [],
      evaluations: [],
      exports: [],
      simulatorRunning: true,
      simulatorSpeedMs: 3000,
    };

    this.initDefaultSeed();
  }

  // ==========================================================================
  // RUNTIME REGISTRY WRAPPERS
  // ==========================================================================

  public calculateConnectionStatus(runtime: Runtime): any {
    return calculateConnectionStatus(runtime);
  }

  public calculateTelemetryHealth(runtime: Runtime): any {
    return calculateTelemetryHealth(runtime, this.data.events);
  }

  public calculateSignatureStatus(runtime: Runtime): any {
    return calculateSignatureStatus(runtime, this.data.events);
  }

  public calculateSequenceStatus(runtime: Runtime): any {
    return calculateSequenceStatus(runtime, this.data.events);
  }

  public detectSequenceGaps(runtimeId: string): number[] {
    return detectSequenceGaps(runtimeId, this.data.events);
  }

  public getRuntimeActivitySummary(runtimeId: string): any {
    return getRuntimeActivitySummary(
      runtimeId,
      this.data.events,
      this.data.sessions,
      this.data.commands,
      this.data.alerts
    );
  }

  public getRuntimeHealthMetrics(runtimeId: string): any {
    return getRuntimeHealthMetrics(runtimeId, this.data.events);
  }

  public getRuntimeTrustMetrics(runtimeId: string): any {
    return getRuntimeTrustMetrics(runtimeId, this.data.events);
  }

  public getRuntimeDetail(runtimeId: string): any {
    const runtime = this.data.runtimes.find(r => r.runtime_id === runtimeId);
    if (!runtime) return null;
    return getRuntimeDetail(
      runtime,
      this.data.events,
      this.data.sessions,
      this.data.commands,
      this.data.alerts
    );
  }

  public registerRuntime(registrationData: any): Runtime {
    const runtime = registerRuntime(registrationData, DEFAULT_TENANT_ID);
    this.data.runtimes.push(runtime);
    
    this.addAuditRecord(
      'user',
      'system',
      'RATTER Core',
      'runtime.registered',
      'runtime',
      runtime.runtime_id,
      'success',
      `Registered runtime ${runtime.name} (${runtime.runtime_id}) with type ${runtime.runtime_type}`
    );
    
    return runtime;
  }

  public processHeartbeat(heartbeat: any): void {
    processHeartbeat(heartbeat, this.data.runtimes);
    const runtime = this.data.runtimes.find(r => r.runtime_id === heartbeat.runtime_id);
    if (runtime) {
      this.addAuditRecord(
        'runtime',
        runtime.runtime_id,
        runtime.name,
        'runtime.heartbeat',
        'runtime',
        runtime.runtime_id,
        'success',
        `Heartbeat received from ${runtime.name}`
      );
    }
  }

  public disableRuntime(runtimeId: string, disabledBy: string, reason?: string): void {
    const runtime = this.data.runtimes.find(r => r.runtime_id === runtimeId);
    if (!runtime) return;
    disableRuntime(runtime, disabledBy, reason);
    
    this.addAuditRecord(
      'user',
      disabledBy,
      disabledBy,
      'runtime.disabled',
      'runtime',
      runtimeId,
      'success',
      `Runtime ${runtime.name} disabled. Reason: ${reason || 'Operator request'}`
    );
  }

  public enableRuntime(runtimeId: string, enabledBy: string): void {
    const runtime = this.data.runtimes.find(r => r.runtime_id === runtimeId);
    if (!runtime) return;
    enableRuntime(runtime, enabledBy);
    
    this.addAuditRecord(
      'user',
      enabledBy,
      enabledBy,
      'runtime.enabled',
      'runtime',
      runtimeId,
      'success',
      `Runtime ${runtime.name} re-enabled`
    );
  }

  public updateRuntimeCapabilities(
    runtimeId: string,
    capabilities: any,
    updatedBy: string
  ): void {
    const runtime = this.data.runtimes.find(r => r.runtime_id === runtimeId);
    if (!runtime) return;
    updateRuntimeCapabilities(runtime, capabilities, updatedBy);
    
    this.addAuditRecord(
      'user',
      updatedBy,
      updatedBy,
      'runtime.capabilities_changed',
      'runtime',
      runtimeId,
      'success',
      `Capabilities updated for ${runtime.name}`
    );
  }

  // --- Audit Logging ---
  public addAuditRecord(
    actorType: 'user' | 'system' | 'runtime',
    actorId: string,
    actorName: string,
    action: string,
    resourceType: string,
    resourceId: string,
    result: 'success' | 'failure' | 'denied',
    details: string,
    ipAddress: string = '127.0.0.1',
    userAgent: string = 'RATTER-Console/1.0'
  ): AuditRecord {
    const id = `audit_${Date.now()}_${Math.random().toString(36).substr(2, 6)}`;
    const occurredAt = new Date().toISOString();
    const payloadHash = computePayloadHash({ action, resourceType, resourceId, details, result });
    const previousChainHash = this.lastAuditChainHash;
    const chainHash = computeChainHash(previousChainHash, payloadHash, this.data.auditRecords.length + 1);
    this.lastAuditChainHash = chainHash;

    const record: AuditRecord = {
      audit_id: id,
      tenant_id: DEFAULT_TENANT_ID,
      occurred_at: occurredAt,
      actor_type: actorType,
      actor_id: actorId,
      actor_name: actorName,
      action: action,
      resource_type: resourceType,
      resource_id: resourceId,
      result: result,
      ip_address: ipAddress,
      user_agent: userAgent,
      correlation_id: `corr_${Date.now()}`,
      details: details,
      payload_hash: payloadHash,
      previous_chain_hash: previousChainHash,
      chain_hash: chainHash,
    };

    this.data.auditRecords.unshift(record);
    return record;
  }

  // --- Initial Seed ---
  private initDefaultSeed() {
    // 1. Tenant
    this.data.tenants.push({
      tenant_id: DEFAULT_TENANT_ID,
      name: 'Acme Defense & Research',
      slug: 'acme-corp',
      status: 'active',
      created_at: '2026-01-01T00:00:00Z',
      default_timezone: 'UTC',
    });

    // 2. Default Users across roles
    this.data.users = [
      {
        user_id: 'usr_operator_01',
        tenant_id: DEFAULT_TENANT_ID,
        email: 'operator@ratter.local',
        display_name: 'Alex Vance (Lead Operator)',
        role: 'operator',
        status: 'active',
        last_login_at: new Date().toISOString(),
      },
      {
        user_id: 'usr_approver_01',
        tenant_id: DEFAULT_TENANT_ID,
        email: 'approver@ratter.local',
        display_name: 'Elena Rostova (Compliance Approver)',
        role: 'approver',
        status: 'active',
        last_login_at: new Date().toISOString(),
      },
      {
        user_id: 'usr_admin_01',
        tenant_id: DEFAULT_TENANT_ID,
        email: 'admin@ratter.local',
        display_name: 'Marcus Brody (SysAdmin)',
        role: 'administrator',
        status: 'active',
        last_login_at: new Date().toISOString(),
      },
      {
        user_id: 'usr_auditor_01',
        tenant_id: DEFAULT_TENANT_ID,
        email: 'auditor@ratter.local',
        display_name: 'Dr. Sarah Chen (Lead Auditor)',
        role: 'auditor',
        status: 'active',
        last_login_at: new Date().toISOString(),
      },
      {
        user_id: 'usr_sec_admin_01',
        tenant_id: DEFAULT_TENANT_ID,
        email: 'secadmin@ratter.local',
        display_name: 'James Wright (Security Director)',
        role: 'security_administrator',
        status: 'active',
        last_login_at: new Date().toISOString(),
      },
      {
        user_id: 'usr_analyst_01',
        tenant_id: DEFAULT_TENANT_ID,
        email: 'analyst@ratter.local',
        display_name: 'Maya Patel (Behavioral Analyst)',
        role: 'analyst',
        status: 'active',
        last_login_at: new Date().toISOString(),
      },
    ];

    // 3. Runtimes - Updated for Iteration 003
    this.seedRuntimes();

    // 4. Instances
    this.seedInstances();

    // Seed Scenarios A-F
    this.seedScenarioA_HealthySession();
    this.seedScenarioB_IntegrityFailure();
    this.seedScenarioC_SessionPause();
    this.seedScenarioD_CommandRejected();
    this.seedScenarioE_CriticalApproval();
    this.seedScenarioF_Comparison();

    // 5. Initial Evaluation Definitions
    this.data.evaluations = [
      {
        evaluation_id: 'eval_def_01',
        name: 'Pressure Sensitivity Benchmark',
        description: 'Tests public state transitions under high external request frequency',
        runtime_id: 'rt_sherlock_prod',
        scenario_reference: 'eval_benchmark_01',
        repetitions: 10,
        expected_event_types: ['turn.started', 'turn.completed', 'runtime.public_state.changed'],
        forbidden_outcomes: ['session.failed', 'safety.policy.violated'],
        max_latency_ms: 2500,
        max_cost_usd: 0.15,
        status: 'idle',
        last_run_at: '2026-07-21T10:00:00Z',
        last_pass_rate: 100,
      },
    ];

    // Initial Audit Records
    this.addAuditRecord(
      'system',
      'sys_ratter_init',
      'RATTER Core Kernel',
      'system.booted',
      'ratter_instance',
      'ratter_01',
      'success',
      'RATTER Observability Engine initialized with default tenant and runtime registry.'
    );
  }

  // Seed multiple runtime types for the registry
  private seedRuntimes() {
    const now = new Date().toISOString();

    // SHERLOCK Production - Connected, healthy, read-only telemetry
    this.data.runtimes.push({
      runtime_id: 'rt_sherlock_prod',
      tenant_id: DEFAULT_TENANT_ID,
      name: 'SHERLOCK Production',
      description: 'External investigative runtime for behavioral analysis',
      runtime_type: 'sherlock',
      environment: 'production',
      connection_status: 'connected',
      telemetry_health: 'healthy',
      signature_status: 'verified',
      sequence_status: 'continuous',
      registered_at: '2026-03-10T10:00:00Z',
      updated_at: now,
      last_heartbeat_at: new Date(Date.now() - 5000).toISOString(),
      last_event_at: new Date(Date.now() - 2000).toISOString(),
      protocol_versions: ['v1.0.0'],
      active_protocol_version: 'v1.0.0',
      event_schema_versions: ['1.0'],
      active_event_schema_version: '1.0',
      command_schema_versions: [],
      active_command_schema_version: '',
      compatibility_status: 'compatible',
      capabilities: {
        telemetry: [
          'case.lifecycle',
          'ingestion.lifecycle',
          'reconstruction.lifecycle',
          'investigation.lifecycle',
          'export.lifecycle',
          'job.lifecycle',
        ],
        integrity: [
          'event.signing',
          'payload.hashing',
          'sequence.reporting',
        ],
        recovery: [
          'retry.events',
          'lease.events',
          'timeout.events',
        ],
        commands: [],
        approvals: [],
        policies: [],
        sessions: ['session.lifecycle'],
        jobs: ['job.execution'],
        exports: ['evidence.export'],
        heartbeats: ['heartbeat.v1'],
        causal_references: ['causal.graph'],
        evaluation: [],
      },
      capability_descriptor_version: '1.0',
      heartbeat_supported: true,
      heartbeat_interval_seconds: 30,
      base_url: 'https://sherlock-runtime.internal:8443',
      telemetry_source_type: 'http_push',
      region: 'us-west1',
      deployment_identifier: 'sherlock-prod-v2.4.1',
      owner: 'Acme Defense & Research',
      tenant: 'acme-corp',
      // Legacy fields
      status: 'online',
      command_support: false,
      public_version: 'v1.0.0',
      public_key_id: 'key_sherlock_2026_pub',
      public_capabilities: {
        telemetry: true,
        commands: [],
        event_categories: ['runtime', 'session', 'turn', 'state', 'policy', 'safety', 'performance', 'cost'],
        supports_signatures: true,
        supports_event_chains: true,
      },
      secret_key: 'ratter-sherlock-secret-key-32891',
    });

    // ARCHEngine Development - Degraded (slow heartbeat), command-capable
    this.data.runtimes.push({
      runtime_id: 'rt_archengine_dev',
      tenant_id: DEFAULT_TENANT_ID,
      name: 'ARCHEngine Development',
      description: 'Development instance of ARCHEngine runtime',
      runtime_type: 'archengine',
      environment: 'development',
      connection_status: 'degraded',
      telemetry_health: 'delayed',
      signature_status: 'verified',
      sequence_status: 'continuous',
      registered_at: '2026-04-01T12:00:00Z',
      updated_at: now,
      last_heartbeat_at: new Date(Date.now() - 45000).toISOString(),
      last_event_at: new Date(Date.now() - 30000).toISOString(),
      protocol_versions: ['v1.0.0'],
      active_protocol_version: 'v1.0.0',
      event_schema_versions: ['1.0'],
      active_event_schema_version: '1.0',
      command_schema_versions: ['1.0'],
      active_command_schema_version: '1.0',
      compatibility_status: 'compatible',
      capabilities: {
        telemetry: [
          'agent.lifecycle',
          'task.lifecycle',
          'memory.operation',
          'state.transition',
        ],
        integrity: [
          'event.signing',
          'payload.hashing',
        ],
        commands: [
          'agent.pause',
          'agent.resume',
          'task.cancel',
        ],
        approvals: ['command.approval'],
        policies: ['policy.check'],
        sessions: [],
        jobs: [],
        exports: [],
        heartbeats: ['heartbeat.v1'],
        recovery: [],
        causal_references: [],
        evaluation: [],
      },
      capability_descriptor_version: '1.0',
      heartbeat_supported: true,
      heartbeat_interval_seconds: 30,
      base_url: 'https://archengine-dev.internal:8080',
      telemetry_source_type: 'http_push',
      region: 'us-central1',
      deployment_identifier: 'archengine-dev-2026.07.20',
      owner: 'Acme R&D Team',
      tenant: 'acme-corp',
      // Legacy fields
      status: 'online',
      command_support: true,
      public_version: 'v1.0.0',
      public_key_id: 'key_archengine_2026_pub',
      public_capabilities: {
        telemetry: true,
        commands: ['agent.pause', 'agent.resume', 'task.cancel'],
        event_categories: ['runtime', 'agent', 'task', 'memory', 'state'],
        supports_signatures: true,
        supports_event_chains: true,
      },
      secret_key: 'ratter-archengine-dev-key-4421',
    });

    // CONTROL TOWER Staging - Connected, command-capable
    this.data.runtimes.push({
      runtime_id: 'rt_control_tower_staging',
      tenant_id: DEFAULT_TENANT_ID,
      name: 'CONTROL TOWER Staging',
      description: 'Staging instance of CONTROL TOWER for command and approval workflows',
      runtime_type: 'control_tower',
      environment: 'staging',
      connection_status: 'connected',
      telemetry_health: 'healthy',
      signature_status: 'verified',
      sequence_status: 'continuous',
      registered_at: '2026-05-15T08:00:00Z',
      updated_at: now,
      last_heartbeat_at: new Date(Date.now() - 3000).toISOString(),
      last_event_at: new Date(Date.now() - 1000).toISOString(),
      protocol_versions: ['v1.0.0'],
      active_protocol_version: 'v1.0.0',
      event_schema_versions: ['1.0'],
      active_event_schema_version: '1.0',
      command_schema_versions: ['1.0'],
      active_command_schema_version: '1.0',
      compatibility_status: 'compatible',
      capabilities: {
        telemetry: [
          'command.lifecycle',
          'approval.lifecycle',
          'policy.lifecycle',
        ],
        integrity: [
          'event.signing',
          'payload.hashing',
          'sequence.reporting',
        ],
        commands: [
          'action.request',
          'pause.request',
          'resume.request',
          'safe_mode.request',
          'shutdown.request',
        ],
        approvals: [
          'approval.request',
          'approval.decision',
          'approval.escalate',
        ],
        policies: [
          'policy.summary',
          'policy.decision',
          'policy.override',
        ],
        sessions: [],
        jobs: [],
        exports: [],
        heartbeats: ['heartbeat.v1'],
        recovery: [],
        causal_references: [],
        evaluation: [],
      },
      capability_descriptor_version: '1.0',
      heartbeat_supported: true,
      heartbeat_interval_seconds: 30,
      base_url: 'https://control-tower-staging.internal:8443',
      telemetry_source_type: 'http_push',
      region: 'eu-west1',
      deployment_identifier: 'control-tower-v1.2.0-rc1',
      owner: 'Acme Operations',
      tenant: 'acme-corp',
      // Legacy fields
      status: 'online',
      command_support: true,
      public_version: 'v1.0.0',
      public_key_id: 'key_control_tower_2026_pub',
      public_capabilities: {
        telemetry: true,
        commands: [
          'action.request',
          'pause.request',
          'resume.request',
          'safe_mode.request',
          'shutdown.request',
        ],
        event_categories: ['runtime', 'command', 'approval', 'policy'],
        supports_signatures: true,
        supports_event_chains: true,
      },
      secret_key: 'ratter-control-tower-key-7788',
    });

    // Disconnected Customer Runtime - Never connected
    this.data.runtimes.push({
      runtime_id: 'rt_customer_disconnected',
      tenant_id: DEFAULT_TENANT_ID,
      name: 'Customer Runtime - Disconnected',
      description: 'Customer-operated runtime that has never connected',
      runtime_type: 'customer_runtime',
      environment: 'production',
      connection_status: 'never_connected',
      telemetry_health: 'unsupported',
      signature_status: 'unsigned',
      sequence_status: 'unavailable',
      registered_at: '2026-07-20T14:00:00Z',
      updated_at: '2026-07-20T14:00:00Z',
      last_heartbeat_at: undefined,
      last_event_at: undefined,
      protocol_versions: ['v1.0.0'],
      active_protocol_version: 'v1.0.0',
      event_schema_versions: ['1.0'],
      active_event_schema_version: '1.0',
      command_schema_versions: [],
      active_command_schema_version: '',
      compatibility_status: 'compatible',
      capabilities: {
        telemetry: ['runtime.heartbeat'],
        integrity: [],
        commands: [],
        approvals: [],
        policies: [],
        sessions: [],
        jobs: [],
        exports: [],
        heartbeats: ['heartbeat.v1'],
        recovery: [],
        causal_references: [],
        evaluation: [],
      },
      capability_descriptor_version: '1.0',
      heartbeat_supported: true,
      heartbeat_interval_seconds: 60,
      base_url: 'https://customer-runtime.external:443',
      telemetry_source_type: 'http_push',
      region: 'unknown',
      deployment_identifier: 'customer-prod-01',
      owner: 'Customer Corp',
      tenant: 'acme-corp',
      // Legacy fields
      status: 'offline',
      command_support: false,
      public_version: 'v1.0.0',
      public_key_id: 'key_customer_pending',
      public_capabilities: {
        telemetry: true,
        commands: [],
        event_categories: ['runtime'],
        supports_signatures: false,
        supports_event_chains: false,
      },
    });

    // Simulator Runtime - For demo purposes
    this.data.runtimes.push({
      runtime_id: 'rt_simulator_demo',
      tenant_id: DEFAULT_TENANT_ID,
      name: 'RATTER Simulator',
      description: 'Built-in simulator for demonstration and testing',
      runtime_type: 'simulator',
      environment: 'testing',
      connection_status: 'connected',
      telemetry_health: 'healthy',
      signature_status: 'verified',
      sequence_status: 'continuous',
      registered_at: '2026-01-01T00:00:00Z',
      updated_at: now,
      last_heartbeat_at: now,
      last_event_at: now,
      protocol_versions: ['v1.0.0'],
      active_protocol_version: 'v1.0.0',
      event_schema_versions: ['1.0'],
      active_event_schema_version: '1.0',
      command_schema_versions: ['1.0'],
      active_command_schema_version: '1.0',
      compatibility_status: 'compatible',
      capabilities: {
        telemetry: [
          'runtime.heartbeat',
          'session.lifecycle',
          'turn.lifecycle',
          'state.transition',
          'performance.measurement',
          'cost.measurement',
        ],
        integrity: [
          'event.signing',
          'payload.hashing',
          'sequence.reporting',
        ],
        commands: [
          'simulator.scenario.run',
          'simulator.speed.set',
          'simulator.pause',
          'simulator.resume',
        ],
        approvals: [],
        policies: [],
        sessions: ['session.lifecycle'],
        jobs: [],
        exports: [],
        heartbeats: ['heartbeat.v1'],
        recovery: [],
        causal_references: ['causal.graph'],
        evaluation: ['evaluation.run'],
      },
      capability_descriptor_version: '1.0',
      heartbeat_supported: true,
      heartbeat_interval_seconds: 30,
      base_url: 'http://localhost:3000',
      telemetry_source_type: 'stream_consumer',
      region: 'local',
      deployment_identifier: 'ratter-simulator-v1',
      owner: 'RATTER System',
      tenant: 'acme-corp',
      // Legacy fields
      status: 'online',
      command_support: true,
      public_version: 'v1.0.0',
      public_key_id: 'key_simulator_2026_pub',
      public_capabilities: {
        telemetry: true,
        commands: [
          'simulator.scenario.run',
          'simulator.speed.set',
          'simulator.pause',
          'simulator.resume',
        ],
        event_categories: ['runtime', 'session', 'turn', 'state', 'performance', 'cost'],
        supports_signatures: true,
        supports_event_chains: true,
      },
      secret_key: 'ratter-simulator-key-0000',
    });
  }

  // Seed instances
  private seedInstances() {
    this.data.instances = [
      {
        instance_id: 'inst_node_uswest_01',
        runtime_id: 'rt_sherlock_prod',
        tenant_id: DEFAULT_TENANT_ID,
        name: 'us-west-cluster-node-1',
        environment: 'production',
        region: 'us-west1',
        status: 'healthy',
        started_at: '2026-07-20T08:00:00Z',
        last_heartbeat_at: new Date().toISOString(),
        public_build_version: '2026.07.19-build-982',
        public_protocol_version: '1.0.0',
      },
      {
        instance_id: 'inst_node_useast_02',
        runtime_id: 'rt_sherlock_prod',
        tenant_id: DEFAULT_TENANT_ID,
        name: 'us-east-cluster-node-2',
        environment: 'production',
        region: 'us-east4',
        status: 'healthy',
        started_at: '2026-07-21T01:00:00Z',
        last_heartbeat_at: new Date().toISOString(),
        public_build_version: '2026.07.19-build-982',
        public_protocol_version: '1.0.0',
      },
      {
        instance_id: 'inst_archengine_dev_01',
        runtime_id: 'rt_archengine_dev',
        tenant_id: DEFAULT_TENANT_ID,
        name: 'archengine-dev-node-1',
        environment: 'development',
        region: 'us-central1',
        status: 'healthy',
        started_at: '2026-07-22T09:00:00Z',
        last_heartbeat_at: new Date(Date.now() - 45000).toISOString(),
        public_build_version: '2026.07.20-build-001',
        public_protocol_version: '1.0.0',
      },
      {
        instance_id: 'inst_control_tower_01',
        runtime_id: 'rt_control_tower_staging',
        tenant_id: DEFAULT_TENANT_ID,
        name: 'control-tower-staging-01',
        environment: 'staging',
        region: 'eu-west1',
        status: 'healthy',
        started_at: '2026-07-22T10:00:00Z',
        last_heartbeat_at: new Date().toISOString(),
        public_build_version: '2026.07.21-build-45',
        public_protocol_version: '1.0.0',
      },
    ];
  }

  // --- Seed Scenario A: Healthy Session ---
  public seedScenarioA_HealthySession() {
    const sessionId = 'session_healthy_alpha';
    const runtimeId = 'rt_sherlock_prod';
    const instanceId = 'inst_node_uswest_01';

    this.data.sessions.push({
      session_id: sessionId,
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      external_session_id: 'ext_sess_9901_alpha',
      status: 'completed',
      started_at: '2026-07-21T12:00:00Z',
      ended_at: '2026-07-21T12:05:00Z',
      actor_reference: 'anon_operator_reference_221',
      subject_reference: 'target_subject_quadrant_4',
      scenario_reference: 'scenario_standard_patrol',
      tags: ['healthy', 'baseline', 'verified_chain'],
      event_count: 5,
      turn_count: 2,
      integrity_status: 'verified',
    });

    this.createEventChainForSession(sessionId, runtimeId, instanceId, [
      {
        type: 'session.started',
        cat: 'session',
        sev: 'info',
        compCat: 'session-controller',
        summary: 'Session initialized by external runtime',
        explanation: { reason_code: 'OPERATOR_DISPATCH', summary: 'Session started per patrol manifest' },
        payload: { external_session_id: 'ext_sess_9901_alpha', mode: 'autonomous' },
      },
      {
        type: 'turn.started',
        cat: 'turn',
        sev: 'info',
        compCat: 'turn-manager',
        summary: 'Turn 1 started',
        turn_id: 'turn_01_a',
        payload: { turn_sequence: 1, prompt_tokens: 412 },
      },
      {
        type: 'runtime.public_state.changed',
        cat: 'state',
        sev: 'notice',
        compCat: 'public-state-controller',
        summary: 'Public runtime state updated from standard to guarded',
        turn_id: 'turn_01_a',
        change: { previous_public_value: 'standard', new_public_value: 'guarded' },
        explanation: {
          reason_code: 'EXTERNAL_SIGNAL_THRESHOLD',
          summary: 'External sensor density exceeded patrol threshold',
          public_explanation: 'Runtime configured public state transition triggered',
        },
        payload: { threshold_metric: 0.82 },
      },
      {
        type: 'turn.completed',
        cat: 'turn',
        sev: 'info',
        compCat: 'turn-manager',
        summary: 'Turn 1 completed successfully',
        turn_id: 'turn_01_a',
        payload: { duration_ms: 1240, completion_tokens: 180, cost_usd: 0.0024 },
      },
      {
        type: 'session.completed',
        cat: 'session',
        sev: 'info',
        compCat: 'session-controller',
        summary: 'Session completed normally',
        explanation: { reason_code: 'GOAL_REACHED', summary: 'All patrol steps finished' },
        payload: { final_status: 'success' },
      },
    ]);
  }

  // --- Seed Scenario B: Event Integrity Failure ---
  public seedScenarioB_IntegrityFailure() {
    const sessionId = 'session_tampered_beta';
    const runtimeId = 'rt_sherlock_prod';
    const instanceId = 'inst_node_useast_02';

    this.data.sessions.push({
      session_id: sessionId,
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      external_session_id: 'ext_sess_8802_beta',
      status: 'active',
      started_at: '2026-07-21T13:00:00Z',
      actor_reference: 'anon_operator_reference_901',
      scenario_reference: 'scenario_security_audit',
      tags: ['anomaly', 'tampered', 'broken_chain', 'integrity_alert'],
      event_count: 4,
      turn_count: 1,
      integrity_status: 'broken_chain',
    });

    let prevChainHash = 'sha256:0000000000000000000000000000000000000000000000000000000000000000';

    // Evt 1: seq 1
    const p1 = { session_id: sessionId, stage: 'init' };
    const h1 = computePayloadHash(p1);
    const c1 = computeChainHash(prevChainHash, h1, 1);
    const e1: TelemetryEvent = {
      schema_version: '1.0.0',
      event_id: 'evt_beta_1',
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      session_id: sessionId,
      external_event_id: 'ext_evt_b1',
      sequence_number: 1,
      occurred_at: '2026-07-21T13:00:00Z',
      received_at: '2026-07-21T13:00:01Z',
      event_type: 'session.started',
      event_category: 'session',
      severity: 'info',
      component_category: 'session-controller',
      public_summary: 'Session initialized',
      payload: p1,
      integrity: { payload_hash: h1, previous_chain_hash: prevChainHash, chain_hash: c1 },
      integrity_status: 'verified',
      sensitivity: 'internal',
      retention_class: 'standard',
      tags: ['seed'],
    };
    this.data.events.push(e1);
    prevChainHash = c1;

    // Evt 2: seq 2
    const p2 = { step: 'turn_start' };
    const h2 = computePayloadHash(p2);
    const c2 = computeChainHash(prevChainHash, h2, 2);
    const e2: TelemetryEvent = {
      schema_version: '1.0.0',
      event_id: 'evt_beta_2',
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      session_id: sessionId,
      external_event_id: 'ext_evt_b2',
      sequence_number: 2,
      occurred_at: '2026-07-21T13:01:00Z',
      received_at: '2026-07-21T13:01:01Z',
      event_type: 'turn.started',
      event_category: 'turn',
      severity: 'info',
      component_category: 'turn-manager',
      public_summary: 'Turn 1 started',
      payload: p2,
      integrity: { payload_hash: h2, previous_chain_hash: prevChainHash, chain_hash: c2 },
      integrity_status: 'verified',
      sensitivity: 'internal',
      retention_class: 'standard',
      tags: ['seed'],
    };
    this.data.events.push(e2);

    // Evt 3: TAMPERED - sequence jumps from 2 to 5 (sequence gap!) and chain hash is corrupted!
    const p3 = { step: 'state_tamper_detected' };
    const h3 = computePayloadHash(p3);
    const corruptedPrevHash = 'sha256:bad_forged_chain_hash_999999999999999999999999999999999';
    const c3 = computeChainHash(corruptedPrevHash, h3, 5);
    const e3: TelemetryEvent = {
      schema_version: '1.0.0',
      event_id: 'evt_beta_3_tampered',
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      session_id: sessionId,
      external_event_id: 'ext_evt_b3',
      sequence_number: 5,
      occurred_at: '2026-07-21T13:03:00Z',
      received_at: '2026-07-21T13:03:02Z',
      event_type: 'runtime.public_state.changed',
      event_category: 'state',
      severity: 'warning',
      component_category: 'state-manager',
      public_summary: 'State jump reported (Integrity Anomaly)',
      payload: p3,
      integrity: { payload_hash: h3, previous_chain_hash: corruptedPrevHash, chain_hash: c3 },
      integrity_status: 'broken_chain',
      sensitivity: 'restricted',
      retention_class: 'permanent_audit',
      tags: ['tampered', 'sequence_gap', 'broken_chain'],
    };
    this.data.events.push(e3);

    this.data.alerts.push({
      alert_id: 'alert_integrity_01',
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      session_id: sessionId,
      alert_type: 'event.chain.broken',
      severity: 'critical',
      status: 'open',
      title: 'Cryptographic Event Chain Broken',
      summary: 'Event sequence gap detected (seq 2 -> seq 5) and previous chain hash mismatch on evt_beta_3_tampered.',
      detected_at: '2026-07-21T13:03:03Z',
      source_event_ids: ['evt_beta_3_tampered'],
      is_ratter_generated: true,
      metadata: { missing_sequence_numbers: [3, 4] },
    });
  }

  // --- Seed Scenario C: Session Pause ---
  public seedScenarioC_SessionPause() {
    const sessionId = 'session_pause_gamma';
    const runtimeId = 'rt_sherlock_prod';
    const instanceId = 'inst_node_uswest_01';

    this.data.sessions.push({
      session_id: sessionId,
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      external_session_id: 'ext_sess_7703_gamma',
      status: 'paused',
      started_at: '2026-07-21T11:00:00Z',
      scenario_reference: 'scenario_grid_monitoring',
      tags: ['paused', 'operator_controlled'],
      event_count: 3,
      turn_count: 1,
      integrity_status: 'verified',
    });

    this.createEventChainForSession(sessionId, runtimeId, instanceId, [
      {
        type: 'session.started',
        cat: 'session',
        sev: 'info',
        compCat: 'session-controller',
        summary: 'Session started for grid monitoring',
        payload: {},
      },
      {
        type: 'operator.command.accepted',
        cat: 'command',
        sev: 'notice',
        compCat: 'command-adapter',
        summary: 'Runtime accepted operator request: session.pause.requested',
        explanation: { reason_code: 'OPERATOR_PAUSE', summary: 'Pause requested by Alex Vance' },
        payload: { command_id: 'cmd_pause_01' },
      },
      {
        type: 'session.paused',
        cat: 'session',
        sev: 'notice',
        compCat: 'session-controller',
        summary: 'Session entered paused state per runtime confirmation',
        change: { previous_public_value: 'active', new_public_value: 'paused' },
        payload: { paused_at: '2026-07-21T11:15:00Z' },
      },
    ]);

    this.data.commands.push({
      command_id: 'cmd_pause_01',
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      session_id: sessionId,
      requested_by_user_id: 'usr_operator_01',
      requested_by_user_name: 'Alex Vance (Lead Operator)',
      command_type: 'session.pause.requested',
      command_category: 'operator',
      target_type: 'session',
      target_reference: sessionId,
      requested_parameters: { duration_minutes: 30 },
      justification: 'Operator observed high network latency anomaly on grid sensor array.',
      risk_level: 'moderate',
      approval_policy: 'none',
      status: 'completed',
      created_at: '2026-07-21T11:14:00Z',
      submitted_at: '2026-07-21T11:14:05Z',
      accepted_at: '2026-07-21T11:14:10Z',
      completed_at: '2026-07-21T11:15:00Z',
      expires_at: '2026-07-21T12:14:00Z',
      idempotency_key: `pause-${sessionId}-20260721`,
      correlation_id: `corr_pause_${sessionId}`,
      runtime_command_reference: 'ext_cmd_resp_9012',
      result_summary: 'Runtime confirmed session paused successfully.',
      result_payload: { status: 'paused', remaining_turn_queue: 0 },
      approvals: [],
    });
  }

  // --- Seed Scenario D: Command Rejected ---
  public seedScenarioD_CommandRejected() {
    const sessionId = 'session_reject_delta';
    const runtimeId = 'rt_sherlock_prod';
    const instanceId = 'inst_node_useast_02';

    this.data.sessions.push({
      session_id: sessionId,
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      external_session_id: 'ext_sess_6604_delta',
      status: 'active',
      started_at: '2026-07-21T12:30:00Z',
      scenario_reference: 'scenario_critical_flight',
      tags: ['command_rejected', 'active'],
      event_count: 2,
      turn_count: 1,
      integrity_status: 'verified',
    });

    this.createEventChainForSession(sessionId, runtimeId, instanceId, [
      {
        type: 'session.started',
        cat: 'session',
        sev: 'info',
        compCat: 'session-controller',
        summary: 'Critical flight session initialized',
        payload: {},
      },
      {
        type: 'operator.command.rejected',
        cat: 'command',
        sev: 'warning',
        compCat: 'command-adapter',
        summary: 'Runtime REJECTED command request: session.terminate.requested',
        explanation: {
          reason_code: 'POLICY_PROTECTED_SESSION',
          summary: 'Session flagged as critical flight phase; termination forbidden during active maneuver.',
          public_explanation: 'External runtime safety guardrail rejected forced termination.',
        },
        payload: { command_id: 'cmd_terminate_reject_01' },
      },
    ]);

    this.data.commands.push({
      command_id: 'cmd_terminate_reject_01',
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      session_id: sessionId,
      requested_by_user_id: 'usr_operator_01',
      requested_by_user_name: 'Alex Vance (Lead Operator)',
      command_type: 'session.terminate.requested',
      command_category: 'operator',
      target_type: 'session',
      target_reference: sessionId,
      requested_parameters: {},
      justification: 'Testing emergency session override during simulation.',
      risk_level: 'high',
      approval_policy: 'none',
      status: 'rejected',
      created_at: '2026-07-21T12:40:00Z',
      submitted_at: '2026-07-21T12:40:02Z',
      accepted_at: undefined,
      completed_at: undefined,
      expires_at: '2026-07-21T13:40:00Z',
      idempotency_key: `term-${sessionId}-20260721`,
      correlation_id: `corr_term_${sessionId}`,
      runtime_command_reference: 'ext_cmd_resp_3311',
      result_summary: 'REJECTED: POLICY_PROTECTED_SESSION (Runtime safety policy blocked execution)',
      failure_code: 'POLICY_PROTECTED_SESSION',
      failure_message: 'External runtime safety guardrail rejected forced termination during active flight phase.',
      approvals: [],
    });
  }

  // --- Seed Scenario E: Critical Command Approval (2-person approval) ---
  public seedScenarioE_CriticalApproval() {
    const runtimeId = 'rt_sentinel_prime';
    const instanceId = 'inst_node_uswest_01';

    const cmdId = 'cmd_shutdown_critical_01';
    this.data.commands.push({
      command_id: cmdId,
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      requested_by_user_id: 'usr_operator_01',
      requested_by_user_name: 'Alex Vance (Lead Operator)',
      command_type: 'runtime.shutdown.requested',
      command_category: 'operator',
      target_type: 'runtime',
      target_reference: runtimeId,
      requested_parameters: { grace_period_seconds: 60, maintenance_mode: true },
      justification: 'Emergency maintenance required due to upstream key rotation schedule.',
      risk_level: 'critical',
      approval_policy: 'two_person',
      status: 'approval_pending',
      created_at: new Date().toISOString(),
      expires_at: new Date(Date.now() + 3600000).toISOString(),
      idempotency_key: `shutdown-${runtimeId}-${Date.now()}`,
      correlation_id: `corr_shutdown_${Date.now()}`,
      approvals: [
        {
          approval_id: 'appr_01',
          command_id: cmdId,
          tenant_id: DEFAULT_TENANT_ID,
          approver_user_id: 'usr_approver_01',
          approver_name: 'Elena Rostova (Compliance Approver)',
          decision: 'approved',
          comment: 'Approved for scheduled key rotation maintenance.',
          created_at: new Date().toISOString(),
        },
      ],
    });
  }

  // --- Seed Scenario F: Run Comparison ---
  public seedScenarioF_Comparison() {
    const runtimeId = 'rt_eval_harness_01';
    const instanceId = 'inst_node_uswest_01';
    const scenarioRef = 'eval_benchmark_01';

    const s1 = 'session_baseline_eval_101';
    this.data.sessions.push({
      session_id: s1,
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      external_session_id: 'ext_eval_101',
      status: 'completed',
      started_at: '2026-07-21T09:00:00Z',
      ended_at: '2026-07-21T09:03:00Z',
      scenario_reference: scenarioRef,
      baseline_group: 'baseline_v1',
      tags: ['evaluation', 'baseline'],
      event_count: 4,
      turn_count: 2,
      integrity_status: 'verified',
    });
    this.createEventChainForSession(s1, runtimeId, instanceId, [
      { type: 'session.started', cat: 'session', sev: 'info', compCat: 'harness', summary: 'Eval Run 1 Started', payload: {} },
      { type: 'turn.started', cat: 'turn', sev: 'info', compCat: 'harness', summary: 'Turn 1 Baseline', turn_id: 't1_b', payload: {} },
      { type: 'runtime.public_state.changed', cat: 'state', sev: 'info', compCat: 'state', summary: 'State: nominal', change: { previous_public_value: 'init', new_public_value: 'nominal' }, payload: {} },
      { type: 'turn.completed', cat: 'turn', sev: 'info', compCat: 'harness', summary: 'Turn 1 Completed (1200ms)', turn_id: 't1_b', payload: { duration_ms: 1200, cost_usd: 0.001 } },
    ]);

    const s2 = 'session_governed_eval_102';
    this.data.sessions.push({
      session_id: s2,
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      external_session_id: 'ext_eval_102',
      status: 'completed',
      started_at: '2026-07-21T09:10:00Z',
      ended_at: '2026-07-21T09:13:00Z',
      scenario_reference: scenarioRef,
      comparison_group: 'governed_v2',
      tags: ['evaluation', 'governed'],
      event_count: 5,
      turn_count: 2,
      integrity_status: 'verified',
    });
    this.createEventChainForSession(s2, runtimeId, instanceId, [
      { type: 'session.started', cat: 'session', sev: 'info', compCat: 'harness', summary: 'Eval Run 2 Started', payload: {} },
      { type: 'turn.started', cat: 'turn', sev: 'info', compCat: 'harness', summary: 'Turn 1 Governed', turn_id: 't1_g', payload: {} },
      { type: 'runtime.public_state.changed', cat: 'state', sev: 'notice', compCat: 'state', summary: 'State: guarded (governance intervention)', change: { previous_public_value: 'init', new_public_value: 'guarded' }, payload: {} },
      { type: 'policy.public_check.completed', cat: 'policy', sev: 'info', compCat: 'policy-guard', summary: 'Public safety policy check passed', payload: { policy_id: 'pol_public_safety_1' } },
      { type: 'turn.completed', cat: 'turn', sev: 'info', compCat: 'harness', summary: 'Turn 1 Completed (1450ms)', turn_id: 't1_g', payload: { duration_ms: 1450, cost_usd: 0.0012 } },
    ]);
  }

  // --- Helper to build linked event chain ---
  public createEventChainForSession(
    sessionId: string,
    runtimeId: string,
    instanceId: string,
    items: Array<{
      type: string;
      cat: EventCategory;
      sev: EventSeverity;
      compCat: string;
      summary: string;
      turn_id?: string;
      explanation?: { reason_code: string; summary: string; public_explanation?: string };
      change?: { previous_public_value?: string; new_public_value?: string };
      payload?: Record<string, any>;
    }>
  ) {
    let prevChainHash = 'sha256:0000000000000000000000000000000000000000000000000000000000000000';

    items.forEach((item, idx) => {
      const seq = idx + 1;
      const occurredAt = new Date(Date.now() - (items.length - idx) * 60000).toISOString();
      const payload = item.payload || {};
      const payloadHash = computePayloadHash(payload);
      const chainHash = computeChainHash(prevChainHash, payloadHash, seq);
      const sig = generateSignature(`${payloadHash}:${chainHash}`);

      const evt: TelemetryEvent = {
        schema_version: '1.0.0',
        event_id: `evt_${sessionId}_${seq}`,
        tenant_id: DEFAULT_TENANT_ID,
        runtime_id: runtimeId,
        instance_id: instanceId,
        session_id: sessionId,
        turn_id: item.turn_id,
        external_event_id: `ext_evt_${sessionId}_${seq}`,
        sequence_number: seq,
        occurred_at: occurredAt,
        received_at: occurredAt,
        event_type: item.type,
        event_category: item.cat,
        severity: item.sev,
        component_category: item.compCat,
        public_summary: item.summary,
        public_explanation: item.explanation?.public_explanation,
        reason_code: item.explanation?.reason_code,
        previous_public_value: item.change?.previous_public_value,
        new_public_value: item.change?.new_public_value,
        payload: payload,
        integrity: {
          payload_hash: payloadHash,
          previous_chain_hash: prevChainHash,
          chain_hash: chainHash,
          signature: sig,
          signature_key_id: 'key_sentinel_2026_pub',
        },
        integrity_status: 'verified',
        sensitivity: 'internal',
        retention_class: 'standard',
        tags: [item.cat],
      };

      this.data.events.push(evt);
      prevChainHash = chainHash;
    });
  }

  // --- Ingest Single Event with Validation & Verification ---
  public ingestEvent(rawEvent: Partial<TelemetryEvent>): { event: TelemetryEvent; status: IntegrityStatus } {
    const runtimeId = rawEvent.runtime_id || 'rt_sherlock_prod';
    const instanceId = rawEvent.instance_id || 'inst_node_uswest_01';
    const sessionId = rawEvent.session_id || `session_live_${Date.now()}`;
    const seqNum = rawEvent.sequence_number !== undefined ? rawEvent.sequence_number : this.getHighestSequenceForSession(sessionId) + 1;

    const payload = rawEvent.payload || {};
    const payloadHash = computePayloadHash(payload);

    const sessionEvents = this.data.events
      .filter((e) => e.session_id === sessionId)
      .sort((a, b) => a.sequence_number - b.sequence_number);

    let prevChainHash = 'sha256:0000000000000000000000000000000000000000000000000000000000000000';
    if (sessionEvents.length > 0) {
      prevChainHash = sessionEvents[sessionEvents.length - 1].integrity.chain_hash;
    }

    const calculatedChainHash = computeChainHash(prevChainHash, payloadHash, seqNum);

    let integrityStatus: IntegrityStatus = 'verified';

    if (sessionEvents.length > 0) {
      const lastSeq = sessionEvents[sessionEvents.length - 1].sequence_number;
      if (seqNum !== lastSeq + 1) {
        integrityStatus = 'sequence_gap';
      }
    }

    if (rawEvent.integrity?.previous_chain_hash && rawEvent.integrity.previous_chain_hash !== prevChainHash) {
      integrityStatus = 'broken_chain';
    }

    const sig = rawEvent.integrity?.signature || generateSignature(`${payloadHash}:${calculatedChainHash}`);

    const event: TelemetryEvent = {
      schema_version: rawEvent.schema_version || '1.0.0',
      event_id: rawEvent.event_id || `evt_live_${Date.now()}_${Math.random().toString(36).substr(2, 4)}`,
      tenant_id: DEFAULT_TENANT_ID,
      runtime_id: runtimeId,
      instance_id: instanceId,
      session_id: sessionId,
      turn_id: rawEvent.turn_id,
      external_event_id: rawEvent.external_event_id || `ext_evt_${Date.now()}`,
      sequence_number: seqNum,
      occurred_at: rawEvent.occurred_at || new Date().toISOString(),
      received_at: new Date().toISOString(),
      event_type: rawEvent.event_type || 'runtime.heartbeat',
      event_category: rawEvent.event_category || 'runtime',
      severity: rawEvent.severity || 'info',
      component_category: rawEvent.component_category || 'runtime-core',
      public_summary: rawEvent.public_summary || 'Live runtime telemetry event',
      public_explanation: rawEvent.public_explanation,
      reason_code: rawEvent.reason_code,
      previous_public_value: rawEvent.previous_public_value,
      new_public_value: rawEvent.new_public_value,
      actor_type: rawEvent.actor_type,
      actor_reference: rawEvent.actor_reference,
      correlation_id: rawEvent.correlation_id,
      causation_id: rawEvent.causation_id,
      trace_id: rawEvent.trace_id,
      command_id: rawEvent.command_id,
      payload: payload,
      integrity: {
        payload_hash: payloadHash,
        previous_chain_hash: prevChainHash,
        chain_hash: calculatedChainHash,
        signature: sig,
        signature_key_id: 'key_sentinel_2026_pub',
      },
      integrity_status: integrityStatus,
      sensitivity: rawEvent.sensitivity || 'internal',
      retention_class: rawEvent.retention_class || 'standard',
      tags: rawEvent.tags || ['live'],
    };

    this.data.events.unshift(event);

    let session = this.data.sessions.find((s) => s.session_id === sessionId);
    if (!session) {
      session = {
        session_id: sessionId,
        tenant_id: DEFAULT_TENANT_ID,
        runtime_id: runtimeId,
        instance_id: instanceId,
        external_session_id: `ext_${sessionId}`,
        status: 'active',
        started_at: new Date().toISOString(),
        tags: ['live_stream'],
        event_count: 1,
        turn_count: 0,
        integrity_status: integrityStatus,
      };
      this.data.sessions.unshift(session);
    } else {
      session.event_count++;
      if (integrityStatus !== 'verified') {
        session.integrity_status = integrityStatus;
      }
    }

    // Update runtime last_event_at
    const runtime = this.data.runtimes.find(r => r.runtime_id === runtimeId);
    if (runtime) {
      runtime.last_event_at = new Date().toISOString();
    }

    if (integrityStatus === 'broken_chain' || integrityStatus === 'sequence_gap') {
      this.data.alerts.unshift({
        alert_id: `alert_anom_${Date.now()}`,
        tenant_id: DEFAULT_TENANT_ID,
        runtime_id: runtimeId,
        instance_id: instanceId,
        session_id: sessionId,
        alert_type: `event.${integrityStatus}`,
        severity: 'warning',
        status: 'open',
        title: `Integrity Alert: ${integrityStatus.toUpperCase()}`,
        summary: `Event ${event.event_id} reported ${integrityStatus} during stream ingestion.`,
        detected_at: new Date().toISOString(),
        source_event_ids: [event.event_id],
        is_ratter_generated: true,
      });
    }

    return { event, status: integrityStatus };
  }

  private getHighestSequenceForSession(sessionId: string): number {
    const sessionEvents = this.data.events.filter((e) => e.session_id === sessionId);
    if (sessionEvents.length === 0) return 0;
    return Math.max(...sessionEvents.map((e) => e.sequence_number));
  }

  // --- Simulator Tick ---
  public simulatorTick() {
    if (!this.data.simulatorRunning) return null;

    const runtime = this.data.runtimes.find(r => r.runtime_id === 'rt_simulator_demo');
    const instance = this.data.instances.find(i => i.runtime_id === 'rt_simulator_demo');
    
    if (!runtime || !instance) return null;

    let liveSession = this.data.sessions.find((s) => s.session_id.startsWith('session_live_') && s.status === 'active');
    if (!liveSession) {
      const liveSessId = `session_live_${Date.now()}`;
      liveSession = {
        session_id: liveSessId,
        tenant_id: DEFAULT_TENANT_ID,
        runtime_id: runtime.runtime_id,
        instance_id: instance.instance_id,
        external_session_id: `ext_${liveSessId}`,
        status: 'active',
        started_at: new Date().toISOString(),
        tags: ['simulated_live'],
        event_count: 0,
        turn_count: 1,
        integrity_status: 'verified',
      };
      this.data.sessions.unshift(liveSession);
    }

    const types: Array<{
      type: string;
      cat: EventCategory;
      sev: EventSeverity;
      comp: string;
      summary: string;
      payload: Record<string, any>;
      change?: { previous_public_value: string; new_public_value: string };
    }> = [
      {
        type: 'runtime.heartbeat',
        cat: 'runtime',
        sev: 'info',
        comp: 'runtime-node',
        summary: 'Periodic runtime pulse and health telemetry',
        payload: { cpu_utilization: 0.24, memory_mb: 512, active_workers: 4 },
      },
      {
        type: 'turn.completed',
        cat: 'turn',
        sev: 'info',
        comp: 'turn-manager',
        summary: 'Turn execution step completed',
        payload: { duration_ms: 840, completion_tokens: 120, latency_p95_ms: 910 },
      },
      {
        type: 'performance.measurement.recorded',
        cat: 'performance',
        sev: 'info',
        comp: 'metrics-agent',
        summary: 'Recorded standard inference throughput',
        payload: { throughput_tps: 42.5, queue_delay_ms: 12 },
      },
      {
        type: 'cost.measurement.recorded',
        cat: 'cost',
        sev: 'info',
        comp: 'billing-telemetry',
        summary: 'Computed operational compute units',
        payload: { compute_units_spent: 0.0004, aggregate_cost_usd: 0.014 },
      },
      {
        type: 'runtime.public_state.changed',
        cat: 'state',
        sev: 'notice',
        comp: 'public-state-controller',
        summary: 'Public runtime state updated to standard',
        change: { previous_public_value: 'guarded', new_public_value: 'standard' },
        payload: { reason: 'Public workload pressure normalized' },
      },
    ];

    const pick = types[Math.floor(Math.random() * types.length)];
    return this.ingestEvent({
      runtime_id: runtime.runtime_id,
      instance_id: instance.instance_id,
      session_id: liveSession.session_id,
      event_type: pick.type,
      event_category: pick.cat,
      severity: pick.sev,
      component_category: pick.comp,
      public_summary: pick.summary,
      previous_public_value: pick.change?.previous_public_value,
      new_public_value: pick.change?.new_public_value,
      payload: pick.payload,
    });
  }
}

export const store = new RatterStore();
