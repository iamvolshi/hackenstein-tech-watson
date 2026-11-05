import { WatsonClient } from '../packages/watson-sdk/src/index.js';

async function main() {
  const client = new WatsonClient();

  // Create an investigation
  const inv = await client.createInvestigation();
  console.log(`Created investigation: ${inv.id} (${inv.status})`);

  // Submit evidence
  await client.submitEvidence(inv.id, {
    source: 'cctv',
    content: 'Camera 7 shows suspect entering at 22:14.',
  });
  await client.submitEvidence(inv.id, {
    source: 'witness',
    content: 'I saw a person matching the description near the entrance.',
  });
  console.log('Evidence submitted');

  // Check status
  const status = await client.getStatus(inv.id);
  console.log(`Status: ${status.status}, evidence: ${status.evidenceCount}`);

  // Run the investigation
  const conclusion = await client.startInvestigation(inv.id);
  console.log(`\nConclusion:`);
  console.log(`  Summary: ${conclusion.summary}`);
  console.log(`  Confidence: ${conclusion.confidence}`);
  console.log(`  Claims: ${conclusion.claims.length}`);
  console.log(`  Citations: ${conclusion.citations.length}`);

  // Get result
  const result = await client.getResult(inv.id);
  if (result) {
    console.log(`\nResult claims:`);
    for (const claim of result.claims) {
      console.log(`  - ${claim.text} (confidence: ${claim.confidence})`);
    }
  }

  // Replay
  const replay = await client.replayInvestigation(inv.id);
  console.log(`\nReplay: verified=${replay.verified}, events=${replay.totalEvents}`);

  // Health
  const health = await client.health();
  console.log(`\nHealth: available=${health.available}, ready=${health.ready}, protocol=${health.protocolVersion}`);
}

main().catch(console.error);
