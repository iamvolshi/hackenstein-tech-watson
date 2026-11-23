import { createServer } from './server.js';

const port = Number(process.env.PORT ?? 3000);

const server = createServer();
server.listen(port, () => {
  // eslint-disable-next-line no-console
  console.log(`watson-bridge listening on http://localhost:${port} (mode: deterministic, no LLM key needed)`);
});
