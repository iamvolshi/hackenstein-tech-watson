import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { Client } from '@modelcontextprotocol/client';
import { StdioClientTransport } from '@modelcontextprotocol/client/stdio';

const SERVER_PATH = process.env.WATSON_MCP_SERVER
  || resolve(__dirname, '..', '..', '..', 'apps', 'watson-mcp', 'dist', 'index.js');

function serverParams() {
  return {
    command: process.execPath,
    args: [SERVER_PATH],
    stderr: 'inherit' as const,
  };
}

function createClient(): Client {
  return new Client(
    { name: 'mcp-certification-test', version: '1.0.0' },
    { capabilities: {} },
  );
}

async function connectClient(client: Client): Promise<StdioClientTransport> {
  const transport = new StdioClientTransport(serverParams());
  await client.connect(transport);
  return transport;
}

function extractText(result: { content: { type: string; text: string }[] }): string {
  const block = result.content[0];
  return block?.type === 'text' ? block.text : '';
}

let client: Client;

beforeAll(async () => {
  client = createClient();
  await connectClient(client);
});

afterAll(async () => {
  if (client) {
    await client.close();
  }
});

describe('MCP Consumer Certification', () => {
  describe('Tool Discovery', () => {
    it('discovers exactly ten Watson tools', async () => {
      const result = await client.listTools();
      const watsonTools = result.tools.filter((t) => t.name.startsWith('watson_'));
      expect(watsonTools).toHaveLength(10);
    });

    it('discovers all tools with correct names', async () => {
      const result = await client.listTools();
      const names = result.tools.map((t) => t.name).sort();
      expect(names).toEqual([
        'watson_advise',
        'watson_cancel_investigation',
        'watson_create_investigation',
        'watson_get_progress',
        'watson_get_result',
        'watson_get_status',
        'watson_health',
        'watson_replay_investigation',
        'watson_start_investigation',
        'watson_submit_evidence',
      ]);
    });

    it('tool discovery is deterministic', async () => {
      const r1 = await client.listTools();
      const r2 = await client.listTools();
      expect(r1.tools.map((t) => t.name)).toEqual(r2.tools.map((t) => t.name));
    });
  });

  describe('Health', () => {
    it('returns available status', async () => {
      const result = await client.callTool({ name: 'watson_health' });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain('Available: true');
      expect(text).toContain('Protocol Version:');
      expect(text).toContain('Engine Version:');
      expect(text).toContain('Replay Supported:');
    });
  });

  describe('Advisor', () => {
    it('returns an advisor report with valid input', async () => {
      const result = await client.callTool({
        name: 'watson_advise',
        arguments: {
          contextId: 'investigation-123',
          ambiguity: 'The evidence is ambiguous about the suspect location at the time of the incident.',
          context: 'This is a burglary case with partial CCTV coverage.',
        },
      });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain('Watson Advisor Report');
      expect(text).toContain('Consultation ID:');
      expect(text).toContain('Context ID: investigation-123');
      expect(text).toContain('Recommendation:');
      expect(text).toContain('Reasoning:');
      expect(text).toContain('Confidence:');
      expect(text).toContain('Replay Available: true');
    });

    it('returns error when contextId is empty', async () => {
      const result = await client.callTool({
        name: 'watson_advise',
        arguments: { contextId: '', ambiguity: 'Some ambiguity.' },
      });
      expect(result.isError).toBe(true);
    });

    it('returns error when ambiguity is empty', async () => {
      const result = await client.callTool({
        name: 'watson_advise',
        arguments: { contextId: 'ctx-1', ambiguity: '' },
      });
      expect(result.isError).toBe(true);
    });

    it('works without optional context', async () => {
      const result = await client.callTool({
        name: 'watson_advise',
        arguments: { contextId: 'ctx-1', ambiguity: 'Ambiguity without extra context.' },
      });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain('Watson Advisor Report');
      expect(text).toContain('Replay Available: true');
    });
  });

  describe('Investigation Lifecycle', () => {
    let investigationId: string;

    it('creates an investigation', async () => {
      const result = await client.callTool({ name: 'watson_create_investigation' });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      const idMatch = text.match(/ID: (\S+)/);
      expect(idMatch).not.toBeNull();
      investigationId = idMatch![1];
      expect(text).toContain('Status: created');
      expect(text).toContain('Evidence: 0');
      expect(text).toContain('Has Result: false');
    });

    it('submits evidence', async () => {
      const result = await client.callTool({
        name: 'watson_submit_evidence',
        arguments: { investigationId, source: 'witness', content: 'Testimony evidence.' },
      });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain(`Investigation: ${investigationId}`);
      expect(text).toContain('Source: witness');
      expect(text).toContain('Content: Testimony evidence.');
    });

    it('submits multiple evidence', async () => {
      const r2 = await client.callTool({
        name: 'watson_submit_evidence',
        arguments: { investigationId, source: 'cctv', content: 'Camera footage.' },
      });
      expect(r2.isError).toBeFalsy();
      const r3 = await client.callTool({
        name: 'watson_submit_evidence',
        arguments: { investigationId, source: 'report', content: 'Incident report #42.' },
      });
      expect(r3.isError).toBeFalsy();
      const text3 = extractText(r3);
      expect(text3).toContain('Source: report');
    });

    it('starts the investigation', async () => {
      const result = await client.callTool({
        name: 'watson_start_investigation',
        arguments: { investigationId },
      });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain('Summary:');
      expect(text).toContain('Confidence:');
      expect(text).toContain('Claims (3)');
      expect(text).toContain('Citations (3)');
    });

    it('retrieves status after completion', async () => {
      const result = await client.callTool({
        name: 'watson_get_status',
        arguments: { investigationId },
      });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain(`ID: ${investigationId}`);
      expect(text).toContain('Has Result: true');
    });

    it('retrieves progress events', async () => {
      const result = await client.callTool({
        name: 'watson_get_progress',
        arguments: { investigationId },
      });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toMatch(/Progress Events \(\d+\)/);
      expect(text).toContain('investigation.created');
      expect(text).toContain('investigation.evidenceAccepted');
    });

    it('retrieves the investigation result', async () => {
      const result = await client.callTool({
        name: 'watson_get_result',
        arguments: { investigationId },
      });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain('Claims (3)');
      expect(text).toContain('Citations (3)');
      expect(text).toContain('Summary:');
      expect(text).not.toContain('has not been run');
    });

    it('replays the investigation', async () => {
      const result = await client.callTool({
        name: 'watson_replay_investigation',
        arguments: { investigationId },
      });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain('Verified: true');
      expect(text).toContain('Replayed: true');
      expect(text).toContain('Total Events:');
    });
  });

  describe('Cancellation', () => {
    let cancelId: string;

    it('creates a separate investigation for cancellation testing', async () => {
      const result = await client.callTool({ name: 'watson_create_investigation' });
      const text = extractText(result);
      const idMatch = text.match(/ID: (\S+)/);
      cancelId = idMatch![1];
      expect(cancelId).toBeTruthy();
    });

    it('cancels an investigation', async () => {
      const result = await client.callTool({
        name: 'watson_cancel_investigation',
        arguments: { investigationId: cancelId },
      });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain('cancelled');
    });

    it('handles duplicate cancellation', async () => {
      const result = await client.callTool({
        name: 'watson_cancel_investigation',
        arguments: { investigationId: cancelId },
      });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain('cancelled');
    });

    it('handles cancellation for nonexistent investigation', async () => {
      const result = await client.callTool({
        name: 'watson_cancel_investigation',
        arguments: { investigationId: 'nonexistent-999' },
      });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain('cancelled');
    });
  });

  describe('Error Handling', () => {
    it('returns error for nonexistent investigation', async () => {
      const result = await client.callTool({
        name: 'watson_get_status',
        arguments: { investigationId: 'does-not-exist-zzz' },
      });
      expect(result.isError).toBe(true);
    });

    it('returns error for starting investigation without evidence', async () => {
      const createResult = await client.callTool({ name: 'watson_create_investigation' });
      const text = extractText(createResult);
      const idMatch = text.match(/ID: (\S+)/);
      const emptyId = idMatch![1];

      const result = await client.callTool({
        name: 'watson_start_investigation',
        arguments: { investigationId: emptyId },
      });
      expect(result.isError).toBe(true);
      const errText = extractText(result);
      expect(errText).toContain('InvalidStateError');
    });
  });

  describe('Restart Verification', () => {
    it('reconnects to server after the first session', async () => {
      const client2 = createClient();
      await connectClient(client2);

      const result = await client2.callTool({ name: 'watson_health' });
      expect(result.isError).toBeFalsy();
      const text = extractText(result);
      expect(text).toContain('Available: true');

      await client2.close();
    });
  });
});

describe('Boundary Verification', () => {
  it('consumer package.json contains no Watson dependencies', () => {
    const pkg = JSON.parse(readFileSync(resolve(__dirname, '..', 'package.json'), 'utf-8')) as Record<string, unknown>;
    const deps = Object.keys(pkg.dependencies as Record<string, string> ?? {});
    const watsonDeps = deps.filter((d) => d.startsWith('@archetron/watson') || d.startsWith('@watson-foundation'));
    expect(watsonDeps).toEqual([]);
  });

  it('consumer source files contain no Watson SDK imports', () => {
    const source = readFileSync(resolve(__dirname, '..', 'src', 'index.ts'), 'utf-8');
    const lines = source.split('\n').filter((l: string) => l.includes('from'));
    const watsonImports = lines.filter((l: string) =>
      l.includes('@archetron/watson-sdk') || l.includes('@watson-foundation/watson-sdk'),
    );
    expect(watsonImports).toEqual([]);
  });

  it('consumer source files contain no Watson Protocol imports', () => {
    const source = readFileSync(resolve(__dirname, '..', 'src', 'index.ts'), 'utf-8');
    const watsonImports = source.split('\n').filter((l: string) =>
      l.includes('@archetron/watson-protocol') || l.includes('@watson-foundation/protocol'),
    );
    expect(watsonImports).toEqual([]);
  });

  it('consumer source files contain no Watson MCP imports', () => {
    const source = readFileSync(resolve(__dirname, '..', 'src', 'index.ts'), 'utf-8');
    const watsonImports = source.split('\n').filter((l: string) =>
      l.includes('@archetron/watson-mcp') || l.includes('@watson-foundation/watson-mcp'),
    );
    expect(watsonImports).toEqual([]);
  });

  it('consumer only imports from @modelcontextprotocol/client', () => {
    const source = readFileSync(resolve(__dirname, '..', 'src', 'index.ts'), 'utf-8');
    const importLines = source.split('\n').filter((l: string) => l.includes('from'));
    const nonMcp = importLines.filter((l: string) =>
      l.includes('from') && !l.includes('@modelcontextprotocol/client') && !l.includes('node:'),
    );
    expect(nonMcp).toEqual([]);
  });

  it('MCP is the only integration boundary', () => {
    const source = readFileSync(resolve(__dirname, '..', 'src', 'index.ts'), 'utf-8');
    expect(source).not.toContain('@archetron');
    expect(source).not.toContain('@watson-foundation');
    expect(source).toContain('@modelcontextprotocol/client');
  });
});
