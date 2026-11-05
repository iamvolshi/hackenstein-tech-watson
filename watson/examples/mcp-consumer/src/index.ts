import { resolve } from 'node:path';
import { Client } from '@modelcontextprotocol/client';
import { StdioClientTransport } from '@modelcontextprotocol/client/stdio';
import type { CallToolResult } from '@modelcontextprotocol/client';

const SERVER_PATH = process.env.WATSON_MCP_SERVER
  || resolve(__dirname, '..', '..', '..', 'apps', 'watson-mcp', 'dist', 'index.js');

function getServerParams() {
  return {
    command: process.execPath,
    args: [SERVER_PATH],
    stderr: 'inherit' as const,
  };
}

interface CertificationResult {
  name: string;
  passed: boolean;
  detail: string;
}

class CertificationRunner {
  private client: Client | null = null;
  private transport: StdioClientTransport | null = null;
  private results: CertificationResult[] = [];

  async start(): Promise<void> {
    this.client = new Client(
      { name: 'mcp-consumer-certification', version: '1.0.0' },
      { capabilities: {} },
    );
    this.transport = new StdioClientTransport(getServerParams());
    await this.client.connect(this.transport);
  }

  async stop(): Promise<void> {
    if (this.client) {
      await this.client.close();
      this.client = null;
    }
    this.transport = null;
  }

  private pass(name: string, detail: string): void {
    this.results.push({ name, passed: true, detail });
  }

  private fail(name: string, detail: string): void {
    this.results.push({ name, passed: false, detail });
  }

  private async call(
    name: string,
    params: { name: string; arguments?: Record<string, unknown> },
    validate: (result: CallToolResult) => { ok: boolean; detail: string },
  ): Promise<void> {
    if (!this.client) {
      this.fail(name, 'Client not started');
      return;
    }
    try {
      const result = await this.client.callTool(params);
      const { ok, detail } = validate(result);
      if (ok) {
        this.pass(name, detail);
      } else {
        this.fail(name, detail);
      }
    } catch (err) {
      this.fail(name, `Exception: ${err instanceof Error ? err.message : String(err)}`);
    }
  }

  async runCertification(): Promise<void> {
    // 1. Tool Discovery
    await this.call(
      'Tool Discovery',
      { name: 'watson_health' },
      () => ({ ok: true, detail: 'discovery tested separately' }),
    );

    // eslint-disable-next-line @typescript-eslint/no-non-null-assertion
    const toolsResult = await this.client!.listTools();
    const names = toolsResult.tools.map((t) => t.name).sort();
    const expected = [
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
    ].sort();
    const match = JSON.stringify(names) === JSON.stringify(expected);
    if (match) {
      this.pass('Tool Discovery', `Found ${names.length} tools: ${names.join(', ')}`);
    } else {
      this.fail('Tool Discovery', `Expected 10 tools but got ${names.join(', ')}`);
    }

    // 2. Health
    await this.call('Health Check', { name: 'watson_health' }, (r) => {
      const text = extractText(r);
      const ok = text.includes('Available: true') && text.includes('Protocol Version:');
      return { ok, detail: ok ? text : `Unexpected health response: ${text}` };
    });

    // 3. Advise
    await this.call('Advisor Report', {
      name: 'watson_advise',
      arguments: {
        contextId: 'test-context-1',
        ambiguity: 'The evidence is inconclusive about the timeline.',
        context: 'Case with partial witness coverage.',
      },
    }, (r) => {
      const text = extractText(r);
      const ok = text.includes('Watson Advisor Report')
        && text.includes('Consultation ID:')
        && text.includes('Recommendation:')
        && text.includes('Reasoning:')
        && text.includes('Replay Available: true');
      return { ok, detail: ok ? 'Advisor report generated' : `Unexpected: ${text.substring(0, 200)}` };
    });

    await this.call('Advisor Report (minimal)', {
      name: 'watson_advise',
      arguments: {
        contextId: 'test-context-2',
        ambiguity: 'Ambiguity without extra context.',
      },
    }, (r) => {
      const text = extractText(r);
      const ok = text.includes('Watson Advisor Report') && text.includes('Replay Available: true');
      return { ok, detail: ok ? 'Minimal advisor report generated' : `Unexpected: ${text.substring(0, 200)}` };
    });

    await this.call('Advisor Error: Empty Context ID', {
      name: 'watson_advise',
      arguments: { contextId: '', ambiguity: 'Some ambiguity.' },
    }, (r) => {
      return { ok: r.isError === true, detail: r.isError ? 'Correctly rejected empty contextId' : 'Should have returned error' };
    });

    await this.call('Advisor Error: Empty Ambiguity', {
      name: 'watson_advise',
      arguments: { contextId: 'ctx-1', ambiguity: '' },
    }, (r) => {
      return { ok: r.isError === true, detail: r.isError ? 'Correctly rejected empty ambiguity' : 'Should have returned error' };
    });

    // 4. Create Investigation
    let invId = '';
    await this.call('Create Investigation', { name: 'watson_create_investigation' }, (r) => {
      const text = extractText(r);
      const idMatch = text.match(/ID: (\S+)/);
      const statusMatch = text.match(/Status: (\S+)/);
      const hasId = idMatch !== null;
      const hasStatus = statusMatch !== null && statusMatch[1] === 'created';
      if (hasId && idMatch?.[1]) { invId = idMatch[1]; }
      return {
        ok: hasId && hasStatus,
        detail: hasId && hasStatus
          ? `Investigation ${invId} created`
          : `Unexpected create response: ${text}`,
      };
    });

    if (!invId) { return; }

    // 4. Submit Evidence
    await this.call('Submit Evidence', {
      name: 'watson_submit_evidence',
      arguments: { investigationId: invId, source: 'witness', content: 'Testimony.' },
    }, (r) => {
      const text = extractText(r);
      const ok = text.includes('Evidence ID:') && text.includes(`Investigation: ${invId}`);
      return { ok, detail: ok ? 'Evidence submitted' : `Unexpected: ${text}` };
    });

    await this.call('Submit Second Evidence', {
      name: 'watson_submit_evidence',
      arguments: { investigationId: invId, source: 'cctv', content: 'Camera footage.' },
    }, (r) => {
      const text = extractText(r);
      return { ok: text.includes('Evidence ID:'), detail: text.includes('Evidence ID:') ? 'Second evidence accepted' : `Unexpected: ${text}` };
    });

    await this.call('Submit Third Evidence', {
      name: 'watson_submit_evidence',
      arguments: { investigationId: invId, source: 'report', content: 'Report #42.' },
    }, (r) => {
      const text = extractText(r);
      return { ok: text.includes('Evidence ID:'), detail: text.includes('Evidence ID:') ? 'Third evidence accepted' : `Unexpected: ${text}` };
    });

    // 5. Start Investigation
    await this.call('Start Investigation', {
      name: 'watson_start_investigation',
      arguments: { investigationId: invId },
    }, (r) => {
      const text = extractText(r);
      const ok = text.includes('Summary:') && text.includes('Confidence:') && text.includes('Claims') && text.includes('Citations');
      return { ok, detail: ok ? 'Investigation completed' : `Unexpected: ${text.substring(0, 200)}` };
    });

    // 6. Get Status
    await this.call('Get Status', {
      name: 'watson_get_status',
      arguments: { investigationId: invId },
    }, (r) => {
      const text = extractText(r);
      const ok = text.includes(`ID: ${invId}`) && text.includes('Status:');
      return { ok, detail: ok ? 'Status retrieved' : `Unexpected: ${text}` };
    });

    // 7. Get Progress
    await this.call('Get Progress', {
      name: 'watson_get_progress',
      arguments: { investigationId: invId },
    }, (r) => {
      const text = extractText(r);
      const eventMatch = text.match(/Progress Events \((\d+)\)/);
      const count = eventMatch ? parseInt(eventMatch[1] ?? '0', 10) : 0;
      return { ok: count > 0, detail: count > 0 ? `${count} events` : `No events: ${text}` };
    });

    // 8. Get Result
    await this.call('Get Result', {
      name: 'watson_get_result',
      arguments: { investigationId: invId },
    }, (r) => {
      const text = extractText(r);
      const ok = text.includes('Claims') && text.includes('Citations') && text.includes('Summary:');
      return { ok, detail: ok ? 'Result retrieved' : `Unexpected: ${text.substring(0, 200)}` };
    });

    // 9. Replay
    await this.call('Replay Investigation', {
      name: 'watson_replay_investigation',
      arguments: { investigationId: invId },
    }, (r) => {
      const text = extractText(r);
      const ok = text.includes('Verified: true') && text.includes('Replayed: true');
      return { ok, detail: ok ? 'Replay verified' : `Failed: ${text.substring(0, 200)}` };
    });

    // 10. Cancel
    // eslint-disable-next-line @typescript-eslint/no-non-null-assertion
    const cancelResult = await this.client!.callTool({ name: 'watson_create_investigation' });
    const cancelText = extractText(cancelResult);
    const cancelIdMatch = cancelText.match(/ID: (\S+)/);
    const cancelId = cancelIdMatch ? cancelIdMatch[1] : '';

    await this.call('Cancel Investigation', {
      name: 'watson_cancel_investigation',
      arguments: { investigationId: cancelId },
    }, (r) => {
      const text = extractText(r);
      return { ok: text.includes('cancelled'), detail: text.includes('cancelled') ? 'Cancelled' : `Failed: ${text}` };
    });

    await this.call('Cancel (Duplicate)', {
      name: 'watson_cancel_investigation',
      arguments: { investigationId: cancelId },
    }, (r) => {
      const text = extractText(r);
      return { ok: text.includes('cancelled'), detail: text.includes('cancelled') ? 'Duplicate handled' : `Failed: ${text}` };
    });

    await this.call('Cancel (Nonexistent)', {
      name: 'watson_cancel_investigation',
      arguments: { investigationId: 'nonexistent-test-id' },
    }, (r) => {
      const text = extractText(r);
      return { ok: text.includes('cancelled'), detail: text.includes('cancelled') ? 'Nonexistent handled' : `Failed: ${text}` };
    });

    // 11. Error: Invalid investigation
    await this.call('Error: Invalid Investigation', {
      name: 'watson_get_status',
      arguments: { investigationId: 'does-not-exist-99999' },
    }, (r) => {
      return { ok: r.isError === true, detail: r.isError ? 'Correctly returned error' : 'Should have returned error' };
    });

    // 12. Error: Start without evidence
    // eslint-disable-next-line @typescript-eslint/no-non-null-assertion
    const emptyResult = await this.client!.callTool({ name: 'watson_create_investigation' });
    const emptyText = extractText(emptyResult);
    const emptyIdMatch = emptyText.match(/ID: (\S+)/);
    const emptyId = emptyIdMatch ? emptyIdMatch[1] : '';

    await this.call('Error: No Evidence', {
      name: 'watson_start_investigation',
      arguments: { investigationId: emptyId },
    }, (r) => {
      return { ok: r.isError === true, detail: r.isError ? 'Correctly rejected' : 'Should have returned error' };
    });

    // Print results
    this.printResults();
  }

  private printResults(): void {
    const passed = this.results.filter((r) => r.passed).length;
    const failed = this.results.filter((r) => !r.passed).length;
    const total = this.results.length;

    console.log('\n========================================');
    console.log('  MCP Consumer Certification Results');
    console.log('========================================\n');

    for (const result of this.results) {
      const icon = result.passed ? '\u2713' : '\u2717';
      console.log(`  ${icon} ${result.name}`);
      if (result.detail) {
        console.log(`     ${result.detail}`);
      }
    }

    console.log(`\n  ${passed}/${total} passed, ${failed} failed\n`);

    if (failed > 0) {
      process.exit(1);
    }
  }
}

function extractText(result: CallToolResult): string {
  const parts: string[] = [];
  for (const block of result.content) {
    if (block.type === 'text') {
      parts.push(block.text);
    }
  }
  return parts.join('\n');
}

async function main(): Promise<void> {
  console.log('Watson MCP Consumer Certification');
  console.log(`Server: ${SERVER_PATH}\n`);

  const runner = new CertificationRunner();

  try {
    await runner.start();
    await runner.runCertification();
  } finally {
    await runner.stop();
  }
}

main().catch((err) => {
  console.error('Certification failed:', err);
  process.exit(1);
});
