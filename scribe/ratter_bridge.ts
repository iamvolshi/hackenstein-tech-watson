/**
 * ratter_bridge.ts — the Python<->TypeScript boundary for Scribe's RATTER adapter.
 *
 * Run under Bun (it executes TypeScript natively, no build step):
 *
 *   bun ratter_bridge.ts seal    < request.json  > response.json
 *   bun ratter_bridge.ts verify  < request.json  > response.json
 *
 * This file is GLUE ONLY. Every cryptographic operation is imported from
 * the vendored RATTER source (../ratter/src/...) and executed as RATTER's
 * own code — nothing here re-implements a hash, a chain, or idempotency:
 *
 * - computePayloadHash / computeChainHash / generateSignature come from
 *   ratter/src/server/runtimeRegistry.ts (the v1.0.0 envelope chain:
 *   payload_hash = SHA-256 over canonical JSON of the payload;
 *   chain_hash = SHA-256 over "prev_chain_hash|payload_hash|sequence").
 * - checkIdempotency comes from ratter/src/server/telemetry/idempotency.ts.
 *
 * What this file DOES add (because RATTER has no file store — its stores
 * are in-memory): walking a JSONL file of envelopes in order and applying
 * the same checks RATTER's own server performs in
 * server.ts `/sessions/:id/integrity` (sequence continuity + previous
 * chain-hash linkage) and `/events/:id/verify` (recomputed payload hash).
 * The walk is orchestration; the hashes it compares are RATTER's.
 *
 * Protocol: one JSON object on stdin, one JSON object on stdout.
 * Exit code 0 on a well-formed request (even when verification FAILS —
 * that is a result, reported in the JSON); non-zero only when the bridge
 * itself cannot run (bad input, missing RATTER modules).
 */

import { readFileSync } from 'node:fs';
import {
  computePayloadHash,
  computeChainHash,
  generateSignature,
} from '../ratter/src/server/runtimeRegistry.ts';
import { checkIdempotency } from '../ratter/src/server/telemetry/idempotency.ts';

const GENESIS = 'sha256:' + '0'.repeat(64);
const RUNTIME_ID = 'scribe';

interface SealRequest {
  payload: Record<string, unknown>;
  previous_chain_hash: string;
  sequence_number: number;
  existing: Array<{ eventId: string; payloadHash: string }>;
}

interface VerifyRequest {
  events: Array<Record<string, any>>;
}

function seal(req: SealRequest): Record<string, unknown> {
  const payloadHash = computePayloadHash(req.payload as Record<string, any>);

  // RATTER's own idempotency: same event_id + same payload hash is a
  // duplicate (return the existing entry, append nothing); same event_id
  // with a different payload hash is a conflict.
  const stored = req.existing.map((e) => ({
    eventId: e.eventId,
    runtimeId: RUNTIME_ID,
    payloadHash: e.payloadHash,
  })) as any;
  const idem = checkIdempotency(
    stored,
    RUNTIME_ID,
    (req.payload as Record<string, any>).event_id as string,
    payloadHash
  );
  if (idem.status === 'duplicate') {
    return { status: 'duplicate', payload_hash: payloadHash };
  }
  if (idem.status === 'conflict') {
    return { status: 'conflict', payload_hash: payloadHash };
  }

  const chainHash = computeChainHash(
    req.previous_chain_hash,
    payloadHash,
    req.sequence_number
  );
  const signature = generateSignature(`${payloadHash}:${chainHash}`);
  return {
    status: 'new',
    payload_hash: payloadHash,
    chain_hash: chainHash,
    signature,
  };
}

function verify(req: VerifyRequest): Record<string, unknown> {
  const events = req.events;
  let prevChainHash = GENESIS;
  for (let i = 0; i < events.length; i++) {
    const evt = events[i];
    const line = i + 1;
    const seq = evt?.context?.sequence_number;
    if (seq !== line) {
      return { ok: false, detail: `seq break at line ${line}: got ${seq}` };
    }
    const integrity = evt?.integrity ?? {};
    if (integrity.previous_chain_hash !== prevChainHash) {
      return { ok: false, detail: `prev_hash break at seq ${seq}` };
    }
    const payloadHash = computePayloadHash(evt.payload ?? {});
    if (payloadHash !== integrity.payload_hash) {
      return {
        ok: false,
        detail: `hash mismatch at seq ${seq}: entry was changed`,
      };
    }
    const chainHash = computeChainHash(prevChainHash, payloadHash, seq);
    if (chainHash !== integrity.chain_hash) {
      return {
        ok: false,
        detail: `hash mismatch at seq ${seq}: chain hash does not match`,
      };
    }
    if (integrity.signature) {
      const expected = generateSignature(`${payloadHash}:${chainHash}`);
      if (expected !== integrity.signature) {
        return {
          ok: false,
          detail: `signature mismatch at seq ${seq}: entry was changed`,
        };
      }
    }
    prevChainHash = integrity.chain_hash;
  }
  return { ok: true, detail: `chain ok: ${events.length} entries` };
}

function main(): void {
  const command = process.argv[2];
  const raw = readFileSync(0, 'utf-8');
  const request = raw.trim() ? JSON.parse(raw) : {};
  let result: Record<string, unknown>;
  if (command === 'seal') {
    result = seal(request as SealRequest);
  } else if (command === 'verify') {
    result = verify(request as VerifyRequest);
  } else {
    throw new Error(`unknown ratter_bridge command: ${command}`);
  }
  process.stdout.write(JSON.stringify(result) + '\n');
}

main();
