import * as readline from 'node:readline/promises';
import { stdin as input, stdout as output } from 'node:process';
import type {
  InvestigationId,
  Investigation,
} from '@archetron/watson-investigations';
import { InvestigationNotFound } from '@archetron/watson-investigations';
import type { Services } from './services.js';
import { displayInvestigation, displayHealth } from './output.js';
import { runReplayDemo } from './replay-demo.js';

export async function runCommandLoop(services: Services): Promise<void> {
  const rl = readline.createInterface({ input, output });
  const { logger, projection, commandDispatcher, healthEvaluator, eventStore, replayEngine } = services;

  let currentId: InvestigationId | undefined;

  try {
    while (true) {
      console.log(`\nWatson MVP`);
      console.log();
      console.log('1. Create Investigation');
      console.log('2. Add Evidence');
      console.log('3. Run Investigation');
      console.log('4. Show Investigation');
      console.log('5. Replay Investigation');
      console.log('6. Health');
      console.log('7. Exit');

      const choice = await rl.question('\n> ');

      switch (choice.trim()) {
        case '1': {
          logger.info('Creating investigation');
          try {
            const result = await commandDispatcher.dispatch(
              { type: 'investigation.create', payload: {} },
            );
            currentId = result.value as InvestigationId;
            console.log(`\nInvestigation created.`);
            logger.info(`Investigation created: ${currentId}`);
          } catch (err) {
            handleDispatchError(err);
          }
          break;
        }

        case '2': {
          if (!currentId) {
            console.log('\nNo investigation selected. Create one first (option 1).');
            break;
          }

          const source = await rl.question('\nEvidence source: ');
          const content = await rl.question('\nEvidence text: ');

          logger.info(`Adding evidence to ${currentId}`);
          try {
            await commandDispatcher.dispatch(
              { type: 'investigation.addEvidence', payload: { investigationId: currentId, source, content } },
            );
            console.log(`\nEvidence added.`);
            logger.info(`Evidence added to ${currentId}`);
          } catch (err) {
            handleDispatchError(err);
          }
          break;
        }

        case '3': {
          if (!currentId) {
            console.log('\nNo investigation selected. Create one first (option 1).');
            break;
          }

          logger.info(`Running investigation ${currentId}`);
          try {
            await commandDispatcher.dispatch(
              { type: 'investigation.run', payload: { investigationId: currentId } },
            );
            console.log(`\nAnalysis complete.`);
            logger.info(`Investigation ${currentId} completed`);
          } catch (err) {
            handleDispatchError(err);
          }
          break;
        }

        case '4': {
          const id = currentId
            ? await resolveInvestigationId(rl, projection, currentId)
            : undefined;

          if (id) {
            const inv = projection.getById(id);
            if (inv) {
              displayInvestigation(inv);
            } else {
              console.log('\nInvestigation not found.');
            }
          } else {
            console.log('\nNo investigations exist. Create one first (option 1).');
          }
          break;
        }

        case '5': {
          const allInvestigations = projection.getAll();
          if (allInvestigations.length === 0) {
            console.log('\nNo investigations to replay. Create one first (option 1).');
            break;
          }

          logger.info('Starting replay');
          await runReplayDemo(eventStore, projection, replayEngine, logger);

          const rebuiltId = currentId;
          if (rebuiltId) {
            const rebuilt = projection.getById(rebuiltId);
            if (rebuilt) {
              console.log(`\nRebuilt investigation:`);
              displayInvestigation(rebuilt);
            }
          }
          break;
        }

        case '6': {
          logger.info('Running health check');
          const snapshot = await healthEvaluator.evaluateLiveness();
          displayHealth(snapshot.status, snapshot.checks.length);
          break;
        }

        case '7': {
          logger.info('Exiting application');
          console.log();
          return;
        }

        default: {
          console.log('\nInvalid option. Please choose 1-7.');
          break;
        }
      }
    }
  } finally {
    rl.close();
  }
}

async function resolveInvestigationId(
  rl: readline.Interface,
  proj: { getAll: () => readonly Investigation[] },
  current: InvestigationId,
): Promise<InvestigationId | undefined> {
  const all = proj.getAll();
  if (all.length === 0) return undefined;
  if (all.length === 1) return (all[0] as Investigation).id;

  console.log('\nSelect investigation:');
  for (let i = 0; i < all.length; i++) {
    const inv = all[i] as Investigation;
    const marker = inv.id === current ? ' (current)' : '';
    console.log(`  ${i + 1}. ${inv.id}${marker}`);
  }

  const idx = await rl.question('\n> ');
  const parsed = parseInt(idx, 10);
  if (parsed >= 1 && parsed <= all.length) {
    return (all[parsed - 1] as Investigation).id;
  }
  return current;
}

function handleDispatchError(err: unknown): void {
  if (err instanceof InvestigationNotFound) {
    console.log('\nInvestigation not found.');
  } else if (err instanceof Error) {
    console.log(`\n${err.message}`);
  } else {
    console.log('\nAn error occurred.');
  }
}
