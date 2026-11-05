import { runApplication } from './application.js';

export async function main(): Promise<void> {
  try {
    await runApplication();
  } catch (err) {
    console.error('Fatal error:', err instanceof Error ? err.message : String(err));
    process.exit(1);
  }
}

if (require.main === module) {
  main();
}
