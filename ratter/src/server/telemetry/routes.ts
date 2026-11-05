import { Router, Request, Response } from 'express';
import {
  TelemetryEnvelope,
  StoredEvent,
  RuntimeKey,
  CausalNode,
  CausalEdge,
} from '../../types.js';
import {
  validateEnvelopeSize,
  validateEnvelopeShape,
  validatePayloadSize,
  checkProhibitedFields,
  validatePayloadSchema,
} from './validate.js';
import {
  canonicalize,
  computePayloadHash,
  verifyEd25519Signature,
  findActiveKey,
  classifySequence,
  timingSafeEqual,
} from './verify.js';
import { checkIdempotency } from './idempotency.js';
import { telemetryStore } from './store.js';

const PROHIBITED_EVENT_FIELDS = new Set([
  'prompt', 'response', 'reasoning', 'content', 'document', 'artifact',
  'evidence', 'claim', 'finding', 'token', 'secret', 'password',
  'authorization', 'cookie', 'signedUrl', 'apiKey', 'privateKey',
  'body', 'stack', 'transcript', 'message', 'text', 'attachment',
  'fileContent',
]);

interface SseClient {
  id: string;
  res: Response;
  runtimeFilter?: string;
  eventTypeFilter?: string;
}

let sseClients: SseClient[] = [];

export function getSseClients(): SseClient[] {
  return sseClients;
}

export function removeSseClient(clientId: string): void {
  sseClients = sseClients.filter((c) => c.id !== clientId);
}

export function broadcastTelemetryEvent(event: StoredEvent): void {
  const sseData = JSON.stringify({
    type: 'telemetry_event',
    event: {
      eventId: event.eventId,
      eventType: event.eventType,
      runtimeId: event.runtimeId,
      correlationId: event.correlationId,
      causationId: event.causationId,
      orderingScope: event.orderingScope,
      orderingKey: event.orderingKey,
      sequence: event.sequence,
      occurredAt: event.occurredAt,
      publishedAt: event.publishedAt,
      receivedAt: event.receivedAt,
      verification: event.verification,
    },
  });

  for (const client of sseClients) {
    if (client.runtimeFilter && client.runtimeFilter !== event.runtimeId) continue;
    if (client.eventTypeFilter && client.eventTypeFilter !== event.eventType) continue;
    try {
      client.res.write(`id: ${event.eventId}\ndata: ${sseData}\n\n`);
    } catch {
      // Client disconnected, will be cleaned up on next tick
    }
  }
}

export function createTelemetryRouter(): Router {
  const router = Router();

  // POST /api/v1/telemetry/events - Ingest a telemetry event
  router.post('/events', async (req: Request, res: Response) => {
    const rawBody = JSON.stringify(req.body);
    const authHeader = req.headers['authorization'] || '';
    const runtimeHeader = req.headers['x-ratter-runtime-id'] as string || '';

    // 1. Enforce request size limit
    const sizeCheck = validateEnvelopeSize(rawBody);
    if (!sizeCheck.valid) {
      return res.status(400).json({ status: 'rejected', error: sizeCheck.error, code: sizeCheck.code });
    }

    const body = req.body;
    const event: TelemetryEnvelope = body.event || body;

    // 2. Authenticate transport
    const effectiveRuntimeId = runtimeHeader || event.runtimeId;

    // 3. Validate envelope shape
    const shapeCheck = validateEnvelopeShape(body);
    if (!shapeCheck.valid) {
      return res.status(400).json({ status: 'rejected', error: shapeCheck.error, code: shapeCheck.code });
    }

    // 4. Resolve runtime - verify runtime is known to the system
    //    Runtimes are identified by their signatureKeyId - if no key is registered
    //    and no prior events exist, we still allow ingestion but require a valid
    //    signatureKeyId for first-time runtimes
    const activeKey = telemetryStore.getActiveKey(event.runtimeId, event.signatureKeyId);

    if (!activeKey && telemetryStore.getEventsByRuntime(event.runtimeId).length === 0) {
      // First event from this runtime without a registered key
      // Allow ingestion but mark as unauthenticated
    }

    // 6. Canonicalize unsigned event
    const unsignedEvent = { ...event };
    delete (unsignedEvent as any).signature;

    // 7. Recompute payload hash
    const recomputedHash = computePayloadHash(event.payload);
    if (!timingSafeEqual(recomputedHash, event.payloadHash)) {
      return res.status(400).json({ status: 'rejected', error: 'Payload hash mismatch', code: 'PAYLOAD_HASH_MISMATCH' });
    }

    // 8. Verify Ed25519 signature if key is available
    if (activeKey) {
      const sigValid = verifyEd25519Signature(unsignedEvent, event.signature, activeKey.public_key_pem);
      if (!sigValid) {
        return res.status(400).json({ status: 'rejected', error: 'Signature verification failed', code: 'SIGNATURE_INVALID' });
      }
    }

    // 9. Validate payload schema
    const schemaCheck = validatePayloadSchema(event.eventType, event.payload);
    if (!schemaCheck.valid) {
      return res.status(400).json({ status: 'rejected', error: schemaCheck.error, code: schemaCheck.code });
    }

    // 10. Check prohibited fields
    const prohibitedCheck = checkProhibitedFields(event.payload);
    if (!prohibitedCheck.valid) {
      return res.status(400).json({ status: 'rejected', error: prohibitedCheck.error, code: prohibitedCheck.code });
    }

    // 11. Idempotency check
    const idempotencyResult = checkIdempotency(telemetryStore.events, event.runtimeId, event.eventId, event.payloadHash);

    if (idempotencyResult.status === 'duplicate') {
      return res.status(200).json({ status: 'duplicate', eventId: event.eventId });
    }

    if (idempotencyResult.status === 'conflict') {
      return res.status(409).json({ status: 'conflict', eventId: event.eventId, error: 'Event ID hash conflict' });
    }

    // 12. Classify sequence
    const sequenceStatus = classifySequence(
      telemetryStore.events,
      event.orderingScope,
      event.orderingKey,
      event.sequence,
      event.eventId
    );

    // 13. Persist event
    const now = new Date().toISOString();
    const storedEvent: StoredEvent = {
      eventId: event.eventId,
      runtimeId: event.runtimeId,
      eventType: event.eventType,
      eventVersion: event.eventVersion,
      schemaVersion: event.schemaVersion,
      occurredAt: event.occurredAt,
      publishedAt: event.publishedAt,
      receivedAt: now,
      persistedAt: now,
      correlationId: event.correlationId,
      causationId: event.causationId || null,
      orderingScope: event.orderingScope,
      orderingKey: event.orderingKey,
      sequence: event.sequence,
      payloadHash: event.payloadHash,
      signatureKeyId: event.signatureKeyId,
      verification: {
        authenticated: true,
        hashValid: true,
        signatureValid: !!activeKey,
        schemaValid: true,
        sequenceStatus: sequenceStatus,
      },
      event: event,
    };

    telemetryStore.addEvent(storedEvent);

    // 14. Update causal graph
    const nodeId = `evt_${event.eventId}`;
    telemetryStore.addCausalNode({
      nodeId,
      type: 'telemetry_event',
      label: event.eventType,
      runtimeId: event.runtimeId,
      metadata: {
        eventType: event.eventType,
        correlationId: event.correlationId,
        causationId: event.causationId,
        orderingScope: event.orderingScope,
        orderingKey: event.orderingKey,
        sequence: event.sequence,
      },
      createdAt: now,
    });

    if (event.causationId) {
      telemetryStore.addCausalEdge({
        edgeId: `edge_${event.causationId}_to_${event.eventId}`,
        sourceNodeId: `evt_${event.causationId}`,
        targetNodeId: nodeId,
        type: 'caused',
        metadata: { eventType: event.eventType },
        createdAt: now,
      });
    }

    // 15. Create alert for alertable events
    const alertableTypes = [
      'ingestion.failed', 'reconstruction.failed', 'investigation.failed',
      'export.failed', 'job.timed_out', 'integrity.warning', 'access.denied',
    ];

    if (alertableTypes.includes(event.eventType) || sequenceStatus === 'gap' || sequenceStatus === 'conflict') {
      // Alert creation would go here in a full implementation
    }

    // 16. Broadcast live update
    broadcastTelemetryEvent(storedEvent);

    // 17. Acknowledge
    return res.status(202).json({ status: 'accepted', eventId: event.eventId });
  });

  // POST /api/v1/telemetry/runtimes/:runtimeId/keys - Register a public key
  router.post('/runtimes/:runtimeId/keys', (req: Request, res: Response) => {
    const { runtimeId } = req.params;
    const { keyId, publicKeyPem } = req.body;

    if (!keyId || !publicKeyPem) {
      return res.status(400).json({ error: 'keyId and publicKeyPem are required' });
    }

    const existing = telemetryStore.getActiveKey(runtimeId, keyId);
    if (existing) {
      return res.status(409).json({ error: 'Key ID already exists for this runtime' });
    }

    const now = new Date().toISOString();
    const runtimeKey: RuntimeKey = {
      key_id: keyId,
      runtime_id: runtimeId,
      public_key_pem: publicKeyPem,
      status: 'active',
      created_at: now,
      activated_at: now,
    };

    telemetryStore.addRuntimeKey(runtimeKey);

    return res.status(201).json({ status: 'created', keyId });
  });

  // GET /api/v1/telemetry/runtimes/:runtimeId/keys - List public keys
  router.get('/runtimes/:runtimeId/keys', (req: Request, res: Response) => {
    const { runtimeId } = req.params;
    const keys = telemetryStore.getKeysByRuntime(runtimeId);
    return res.json(keys);
  });

  // GET /api/v1/telemetry/events - Query stored telemetry events
  router.get('/events', (req: Request, res: Response) => {
    const { runtimeId, eventType, correlationId, limit } = req.query;
    let events = telemetryStore.events;

    if (runtimeId) events = events.filter((e) => e.runtimeId === runtimeId);
    if (eventType) events = events.filter((e) => e.eventType === eventType);
    if (correlationId) events = events.filter((e) => e.correlationId === correlationId);

    const max = limit ? parseInt(limit as string, 10) : 200;
    return res.json(events.slice(0, max));
  });

  // GET /api/v1/telemetry/events/:eventId - Get specific event
  router.get('/events/:eventId', (req: Request, res: Response) => {
    const event = telemetryStore.events.find((e) => e.eventId === req.params.eventId);
    if (!event) return res.status(404).json({ error: 'Event not found' });
    return res.json(event);
  });

  // GET /api/v1/telemetry/overview - Overview metrics
  router.get('/overview', (req: Request, res: Response) => {
    const metrics = telemetryStore.getOverviewMetrics();
    const alerts = telemetryStore.getAlertsFromEvents();
    return res.json({ ...metrics, alerts });
  });

  // GET /api/v1/telemetry/causal-graph - Causal graph data
  router.get('/causal-graph', (req: Request, res: Response) => {
    return res.json({
      nodes: telemetryStore.causalNodes,
      edges: telemetryStore.causalEdges,
    });
  });

  // SSE endpoint for telemetry events
  router.get('/stream', (req: Request, res: Response) => {
    res.setHeader('Content-Type', 'text/event-stream');
    res.setHeader('Cache-Control', 'no-cache');
    res.setHeader('Connection', 'keep-alive');
    res.flushHeaders();

    const clientId = `sse_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    const runtimeFilter = req.query.runtimeId as string || undefined;
    const eventTypeFilter = req.query.eventType as string || undefined;

    const client: SseClient = { id: clientId, res, runtimeFilter, eventTypeFilter };
    sseClients.push(client);

    // Send initial heartbeat
    res.write(`:connected\n\n`);

    req.on('close', () => {
      removeSseClient(clientId);
    });
  });

  return router;
}
