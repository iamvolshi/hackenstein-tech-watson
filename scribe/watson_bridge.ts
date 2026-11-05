/**
 * watson_bridge.ts — the Python<->TypeScript boundary for Scribe's Watson adapter.
 *
 * Run under Bun (it executes TypeScript natively, no build step):
 *
 *   bun watson_bridge.ts tell    < request.json  > response.json
 *   bun watson_bridge.ts health  < request.json  > response.json
 *
 * This file is GLUE ONLY. The investigation is run by the vendored
 * Watson SDK's own code (../watson/packages/watson-sdk) over the
 * Native SHERLOCK–Watson Protocol v1.1: create an investigation,
 * submit the evidence, run it, read the conclusion. Nothing here
 * re-implements analysis, claims, or confidence.
 *
 * Which analyzer runs: the SDK default — Watson's deterministic
 * EvidenceAnalyzer (one supported claim per evidence item, a prose
 * summary built from the claims, confidence from the claim count).
 * No model is involved. The model-backed LlmAnalyzer
 * (../watson/packages/watson-llm-analyzer) is a socket, not wired:
 * Scribe has no model provider and no API key, so nothing here
 * calls it — same standing as ELLE's CognitiveProvider socket.
 *
 * The vendored Watson packages need `npm install` + `npm run build`
 * inside ../watson first (the SDK's workspace imports resolve to
 * each package's dist/ entry point). node_modules/ and dist/ are
 * build artifacts, gitignored, not part of the vendored source.
 *
 * Protocol: one JSON object on stdin, one JSON object on stdout.
 * Exit code 0 on a well-formed request (even when the investigation
 * finds nothing — that is a result, reported in the JSON); non-zero
 * only when the bridge itself cannot run (bad input, missing Watson
 * modules, Bun unable to resolve the SDK).
 */

import { WatsonClient } from '../watson/packages/watson-sdk/src/index.ts';

interface EvidenceIn {
  source: string;
  content: string;
}

interface TellRequest {
  evidence: EvidenceIn[];
}

async function tell(req: TellRequest): Promise<Record<string, unknown>> {
  const evidence = Array.isArray(req.evidence) ? req.evidence : [];
  const client = new WatsonClient();
  const inv = await client.createInvestigation();
  for (const item of evidence) {
    await client.submitEvidence(inv.id, {
      source: item.source,
      content: item.content,
    });
  }
  const conclusion = await client.startInvestigation(inv.id);
  return {
    investigation_id: inv.id,
    summary: conclusion.summary,
    confidence: conclusion.confidence,
    claims: conclusion.claims,
    citations: conclusion.citations,
  };
}

async function health(): Promise<Record<string, unknown>> {
  // Constructing the client is the check: it wires the whole SDK
  // (event store, dispatcher, projection, deterministic analyzer).
  const client = new WatsonClient();
  const status = await client.health();
  return { ok: true, health: status };
}

async function main(): Promise<void> {
  const command = process.argv[2];
  const { readFileSync } = await import('node:fs');
  const raw = readFileSync(0, 'utf-8');
  const request = raw.trim() ? JSON.parse(raw) : {};
  let result: Record<string, unknown>;
  if (command === 'tell') {
    result = await tell(request as TellRequest);
  } else if (command === 'health') {
    result = await health();
  } else {
    throw new Error(`unknown watson_bridge command: ${command}`);
  }
  process.stdout.write(JSON.stringify(result) + '\n');
}

main().catch((err: unknown) => {
  console.error(err instanceof Error ? err.message : String(err));
  process.exit(1);
});
