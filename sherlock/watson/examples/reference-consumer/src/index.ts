import {
  WatsonClient,
} from '@archetron/watson-sdk';
import {
  PROTOCOL_VERSION,
  InvestigationStatus,
  ProgressEventType,
  ProtocolError,
  InvestigationNotFoundError,
  InvalidStateError,
} from '@archetron/watson-protocol';

async function main(): Promise<void> {
  console.log('=== Watson Reference Consumer ===');
  console.log(`Protocol Version: ${PROTOCOL_VERSION}`);
  console.log('');

  // 1. Create Client
  const client = new WatsonClient();
  console.log('[1] Client created');

  // 2. Create Investigation
  const investigation = await client.createInvestigation();
  console.log(`[2] Investigation created: ${investigation.id} (status: ${investigation.status})`);

  // 3. Submit Evidence
  await client.submitEvidence(investigation.id, {
    source: 'witness',
    content: 'The suspect was seen carrying a black backpack near the entrance.',
  });
  console.log('[3] Evidence submitted (witness)');

  await client.submitEvidence(investigation.id, {
    source: 'cctv',
    content: 'Camera footage shows a person matching the description entering at 22:14.',
  });
  console.log('[3] Evidence submitted (cctv)');

  await client.submitEvidence(investigation.id, {
    source: 'report',
    content: 'Incident report #4421 filed at 22:30. Suspect described as wearing dark clothing.',
  });
  console.log('[3] Evidence submitted (report)');

  // 4. Start Investigation
  const conclusion = await client.startInvestigation(investigation.id);
  console.log(`[4] Investigation started`);
  console.log(`    Summary: ${conclusion.summary}`);
  console.log(`    Confidence: ${conclusion.confidence}`);
  console.log(`    Claims: ${conclusion.claims.length}`);
  console.log(`    Citations: ${conclusion.citations.length}`);
  console.log(`    Replay available: ${conclusion.replayAvailable}`);

  // 5. Read Progress
  const progress = await client.getProgress(investigation.id);
  console.log(`[5] Progress events (${progress.length} total):`);
  for (const event of progress) {
    console.log(`    [${event.timestamp}] ${event.type}`);
  }

  // 6. Retrieve Result
  const result = await client.getResult(investigation.id);
  if (result) {
    console.log(`[6] Result retrieved`);
    console.log(`    Summary: ${result.summary}`);
    console.log(`    Confidence: ${result.confidence}`);
    console.log(`    Generated at: ${result.generatedAt}`);
    console.log(`    Claims:`);
    for (const claim of result.claims) {
      console.log(`      - "${claim.text}" (status: ${claim.status}, confidence: ${claim.confidence})`);
      for (const ref of claim.supportingEvidence) {
        console.log(`        → evidence: ${ref.evidenceId} [${ref.offsetStart}..${ref.offsetEnd}]`);
      }
    }
    console.log(`    Citations:`);
    for (const citation of result.citations) {
      console.log(`      - claim: ${citation.claimId} → evidence: ${citation.evidenceId}`);
    }
  }

  // 7. Replay
  const replay = await client.replayInvestigation(investigation.id);
  console.log(`[7] Replay completed`);
  console.log(`    Replayed: ${replay.replayed}`);
  console.log(`    Verified: ${replay.verified}`);
  console.log(`    Total events: ${replay.totalEvents}`);
  console.log(`    Replay summary: ${replay.result.summary}`);

  // 8. Health
  const health = await client.health();
  console.log(`[8] Health check`);
  console.log(`    Available: ${health.available}`);
  console.log(`    Protocol version: ${health.protocolVersion}`);
  console.log(`    Engine version: ${health.engineVersion}`);
  console.log(`    Replay supported: ${health.replaySupported}`);
  console.log(`    Ready: ${health.ready}`);
  console.log(`    Status: ${health.status}`);

  // Demonstrate error handling
  console.log('');
  console.log('=== Error Handling Demo ===');
  try {
    await client.startInvestigation('nonexistent-id');
  } catch (err) {
    if (err instanceof InvestigationNotFoundError) {
      console.log(`InvestigationNotFoundError: ${err.investigationId} (code: ${err.code})`);
    }
  }

  try {
    const freshClient = new WatsonClient();
    const freshInv = await freshClient.createInvestigation();
    await freshClient.startInvestigation(freshInv.id);
  } catch (err) {
    if (err instanceof InvalidStateError) {
      console.log(`InvalidStateError: ${err.message} (code: ${err.code})`);
    }
  }

  // Verify protocol version matches
  if (PROTOCOL_VERSION !== '1.1') {
    throw new Error(`Unexpected protocol version: ${PROTOCOL_VERSION}`);
  }

  // Verify status enum values
  if (investigation.status !== InvestigationStatus.Created) {
    throw new Error(`Unexpected initial status: ${investigation.status}`);
  }

  // Verify progress event types
  const eventTypes = new Set(progress.map((e) => e.type));
  if (!eventTypes.has(ProgressEventType.InvestigationCreated)) {
    throw new Error('Missing InvestigationCreated progress event');
  }

  // Verify all protocol errors are subclasses of ProtocolError
  if (!(new InvestigationNotFoundError('x') instanceof ProtocolError)) {
    throw new Error('InvestigationNotFoundError should extend ProtocolError');
  }
  if (!(new InvalidStateError('x') instanceof ProtocolError)) {
    throw new Error('InvalidStateError should extend ProtocolError');
  }

  console.log('');
  console.log('=== All checks passed ===');
}

main().catch((err) => {
  console.error('Consumer failed:', err);
  process.exit(1);
});
