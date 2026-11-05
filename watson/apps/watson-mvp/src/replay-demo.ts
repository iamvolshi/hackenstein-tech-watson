import { InvestigationProjection } from '@archetron/watson-investigations';
import type { Logger } from '@archetron/watson-logging';
import { ReplayEngine, EventStoreReplaySource } from '@archetron/watson-replay';
import type { EventStore } from '@archetron/watson-events';

export async function runReplayDemo(
  eventStore: EventStore,
  originalProjection: InvestigationProjection,
  replayEngine: ReplayEngine,
  logger: Logger,
): Promise<void> {
  const originalInvestigations = originalProjection.getAll();

  const freshProjection = new InvestigationProjection();
  const replaySource = new EventStoreReplaySource(eventStore);

  const result = await replayEngine.replay(
    {
      reducerId: 'investigation-projection',
      reducerVersion: 1,
      initial: () => freshProjection,
      reduce: (state, event) => {
        state.apply(event);
        return state;
      },
    },
    replaySource,
  );

  logger.info(`Replay completed: ${result.totalProcessed} events processed`);

  console.log(`\nReplay successful.`);
  console.log(`Projection reconstructed.`);

  let allMatch = true;
  for (const original of originalInvestigations) {
    const rebuilt = freshProjection.getById(original.id);
    if (!rebuilt) {
      console.log(`\nInvestigation ${original.id} not found in rebuilt projection.`);
      allMatch = false;
      continue;
    }

    const statusMatch = rebuilt.status === original.status;
    const claimsMatch = deepEqual(rebuilt.claims, original.claims);
    const citationsMatch = deepEqual(rebuilt.citations, original.citations);
    const summaryMatch = rebuilt.result?.summary === original.result?.summary;
    const confidenceMatch = rebuilt.result?.confidence === original.result?.confidence;

    if (!statusMatch || !claimsMatch || !citationsMatch || !summaryMatch || !confidenceMatch) {
      console.log(`\nMismatch for ${original.id}:`);
      if (!statusMatch) console.log(`  status: ${rebuilt.status} !== ${original.status}`);
      if (!claimsMatch) console.log(`  claims differ`);
      if (!citationsMatch) console.log(`  citations differ`);
      if (!summaryMatch) console.log(`  summary: "${rebuilt.result?.summary}" !== "${original.result?.summary}"`);
      if (!confidenceMatch) console.log(`  confidence: ${rebuilt.result?.confidence} !== ${original.result?.confidence}`);
      allMatch = false;
    }
  }

  if (allMatch) {
    console.log(`\nReplay verified.`);
  } else {
    console.log(`\nReplay verification FAILED.`);
  }
}

function deepEqual(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (a == null || b == null) return false;
  if (Array.isArray(a) && Array.isArray(b)) {
    if (a.length !== b.length) return false;
    return a.every((val, idx) => deepEqual(val, b[idx]));
  }
  if (typeof a === 'object' && typeof b === 'object') {
    const aKeys = Object.keys(a as Record<string, unknown>);
    const bKeys = Object.keys(b as Record<string, unknown>);
    if (aKeys.length !== bKeys.length) return false;
    return aKeys.every((key) => deepEqual(
      (a as Record<string, unknown>)[key],
      (b as Record<string, unknown>)[key],
    ));
  }
  return false;
}
