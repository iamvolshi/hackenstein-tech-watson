import { McpServer } from '@modelcontextprotocol/server';
import { StdioServerTransport } from '@modelcontextprotocol/server/stdio';
import * as z from 'zod/v4';
import { WatsonClient } from '@archetron/watson-sdk';
import type {
  InvestigationDescriptor,
  ConclusionView,
  ProgressEvent,
  HealthResponse,
  WatsonAdvisorReport,
} from '@archetron/watson-protocol';

function formatStatus(inv: InvestigationDescriptor): string {
  return [
    `ID: ${inv.id}`,
    `Status: ${inv.status}`,
    `Created At: ${inv.createdAt}`,
    `Evidence: ${inv.evidenceCount}`,
    `Has Result: ${inv.hasResult}`,
  ].join('\n');
}

function formatConclusion(conclusion: ConclusionView, label: string): string {
  const lines: string[] = [
    `=== ${label} ===`,
    `Investigation: ${conclusion.investigationId}`,
    `Summary: ${conclusion.summary}`,
    `Confidence: ${conclusion.confidence.toFixed(2)}`,
    `Generated At: ${conclusion.generatedAt}`,
    `Replay Available: ${conclusion.replayAvailable}`,
    ``,
    `Claims (${conclusion.claims.length}):`,
  ];
  for (const claim of conclusion.claims) {
    lines.push(`  [${claim.status}] "${claim.text}" (confidence: ${claim.confidence.toFixed(2)})`);
    for (const ref of claim.supportingEvidence) {
      lines.push(`    → evidence ${ref.evidenceId} [offset ${ref.offsetStart}..${ref.offsetEnd}]`);
    }
  }
  lines.push(``);
  lines.push(`Citations (${conclusion.citations.length}):`);
  for (const citation of conclusion.citations) {
    lines.push(`  claim: ${citation.claimId} → evidence: ${citation.evidenceId}`);
  }
  return lines.join('\n');
}

function formatProgress(progress: readonly ProgressEvent[]): string {
  if (progress.length === 0) {
    return 'No progress events recorded.';
  }
  const lines: string[] = [`Progress Events (${progress.length}):`];
  for (const event of progress) {
    lines.push(`  [${event.timestamp}] ${event.type}`);
  }
  return lines.join('\n');
}

function formatAdvisorReport(report: WatsonAdvisorReport): string {
  return [
    `=== Watson Advisor Report ===`,
    `Consultation ID: ${report.consultationId}`,
    `Context ID: ${report.contextId}`,
    `Recommendation: ${report.recommendation}`,
    `Reasoning: ${report.reasoning}`,
    `Confidence: ${report.confidence.toFixed(2)}`,
    `Requested At: ${new Date(report.requestedAt).toISOString()}`,
    `Completed At: ${new Date(report.completedAt).toISOString()}`,
    `Replay Available: ${report.replayAvailable}`,
  ].join('\n');
}

function formatHealth(health: HealthResponse): string {
  return [
    `Available: ${health.available}`,
    `Protocol Version: ${health.protocolVersion}`,
    `Engine Version: ${health.engineVersion}`,
    `Replay Supported: ${health.replaySupported}`,
    `Ready: ${health.ready}`,
    `Status: ${health.status}`,
  ].join('\n');
}

function formatError(err: unknown): string {
  if (err instanceof Error) {
    return `${err.constructor.name}: ${err.message}`;
  }
  return String(err);
}

interface ToolContext {
  client: WatsonClient;
}

function createServer(): McpServer {
  const server = new McpServer(
    { name: 'watson-mcp', version: '1.0.0' },
    { capabilities: { tools: {} } },
  );

  const ctx: ToolContext = { client: new WatsonClient() };

  server.registerTool(
    'watson_create_investigation',
    {
      title: 'Create Investigation',
      description: 'Create a new Watson investigation. Returns an InvestigationDescriptor with a unique ID and initial "created" status.',
    },
    async () => {
      try {
        const inv = await ctx.client.createInvestigation();
        return {
          content: [{ type: 'text', text: formatStatus(inv) }],
          structuredContent: inv as unknown as Record<string, unknown>,
        };
      } catch (err) {
        return { content: [{ type: 'text', text: formatError(err) }], isError: true };
      }
    },
  );

  server.registerTool(
    'watson_submit_evidence',
    {
      title: 'Submit Evidence',
      description: 'Submit a piece of evidence to an investigation.',
      inputSchema: {
        investigationId: z.string().describe('The investigation ID'),
        source: z.string().describe('Source identifier (e.g., "cctv", "witness", "report")'),
        content: z.string().describe('The evidence text content'),
      },
    },
    async (args) => {
      try {
        const ev = await ctx.client.submitEvidence(
          args.investigationId,
          { source: args.source, content: args.content },
        );
        return {
          content: [{ type: 'text', text: [
            `Evidence ID: ${ev.id}`,
            `Investigation: ${ev.investigationId}`,
            `Source: ${ev.source}`,
            `Content: ${ev.content}`,
            `Timestamp: ${ev.timestamp}`,
          ].join('\n') }],
          structuredContent: ev as unknown as Record<string, unknown>,
        };
      } catch (err) {
        return { content: [{ type: 'text', text: formatError(err) }], isError: true };
      }
    },
  );

  server.registerTool(
    'watson_start_investigation',
    {
      title: 'Start Investigation',
      description: 'Run an investigation on all submitted evidence. Returns a conclusion with claims, citations, and a summary. Requires at least one piece of evidence.',
      inputSchema: {
        investigationId: z.string().describe('The investigation ID'),
      },
    },
    async (args) => {
      try {
        const conclusion = await ctx.client.startInvestigation(args.investigationId);
        return {
          content: [{ type: 'text', text: formatConclusion(conclusion, 'Conclusion') }],
          structuredContent: conclusion as unknown as Record<string, unknown>,
        };
      } catch (err) {
        return { content: [{ type: 'text', text: formatError(err) }], isError: true };
      }
    },
  );

  server.registerTool(
    'watson_get_status',
    {
      title: 'Get Status',
      description: 'Get the current status of an investigation. Returns investigation descriptor with status, evidence count, and result availability.',
      inputSchema: {
        investigationId: z.string().describe('The investigation ID'),
      },
    },
    async (args) => {
      try {
        const inv = await ctx.client.getStatus(args.investigationId);
        return {
          content: [{ type: 'text', text: formatStatus(inv) }],
          structuredContent: inv as unknown as Record<string, unknown>,
        };
      } catch (err) {
        return { content: [{ type: 'text', text: formatError(err) }], isError: true };
      }
    },
  );

  server.registerTool(
    'watson_get_progress',
    {
      title: 'Get Progress',
      description: 'Get chronological progress events for an investigation. Events have types like investigation.created, investigation.evidenceAccepted, investigation.completed, etc.',
      inputSchema: {
        investigationId: z.string().describe('The investigation ID'),
      },
    },
    async (args) => {
      try {
        const progress = await ctx.client.getProgress(args.investigationId);
        return {
          content: [{ type: 'text', text: formatProgress(progress) }],
          structuredContent: { events: progress as unknown as Record<string, unknown>[], count: progress.length },
        };
      } catch (err) {
        return { content: [{ type: 'text', text: formatError(err) }], isError: true };
      }
    },
  );

  server.registerTool(
    'watson_get_result',
    {
      title: 'Get Result',
      description: 'Retrieve the result of a completed investigation. Returns null if the investigation has not been run.',
      inputSchema: {
        investigationId: z.string().describe('The investigation ID'),
      },
    },
    async (args) => {
      try {
        const result = await ctx.client.getResult(args.investigationId);
        if (!result) {
          return {
            content: [{ type: 'text', text: 'Investigation has not been run yet. No result available.' }],
          };
        }
        return {
          content: [{ type: 'text', text: formatConclusion(result, 'Result') }],
          structuredContent: result as unknown as Record<string, unknown>,
        };
      } catch (err) {
        return { content: [{ type: 'text', text: formatError(err) }], isError: true };
      }
    },
  );

  server.registerTool(
    'watson_replay_investigation',
    {
      title: 'Replay Investigation',
      description: 'Deterministically replay an investigation from the event store. Verifies that re-running all events produces the same output.',
      inputSchema: {
        investigationId: z.string().describe('The investigation ID'),
      },
    },
    async (args) => {
      try {
        const replay = await ctx.client.replayInvestigation(args.investigationId);
        const lines: string[] = [
          `=== Replay Result ===`,
          `Investigation: ${replay.investigationId}`,
          `Replayed: ${replay.replayed}`,
          `Verified: ${replay.verified}`,
          `Total Events: ${replay.totalEvents}`,
          ``,
        ];
        if (replay.result) {
          lines.push(`Replay Summary: ${replay.result.summary}`);
          lines.push(`Replay Confidence: ${replay.result.confidence.toFixed(2)}`);
        }
        return {
          content: [{ type: 'text', text: lines.join('\n') }],
          structuredContent: replay as unknown as Record<string, unknown>,
        };
      } catch (err) {
        return { content: [{ type: 'text', text: formatError(err) }], isError: true };
      }
    },
  );

  server.registerTool(
    'watson_cancel_investigation',
    {
      title: 'Cancel Investigation',
      description: 'Cancel an investigation. Idempotent — safe to call multiple times or on nonexistent investigations.',
      inputSchema: {
        investigationId: z.string().describe('The investigation ID'),
      },
    },
    async (args) => {
      try {
        await ctx.client.cancelInvestigation(args.investigationId);
        return {
          content: [{ type: 'text', text: `Investigation ${args.investigationId} cancelled.` }],
        };
      } catch (err) {
        return { content: [{ type: 'text', text: formatError(err) }], isError: true };
      }
    },
  );

  server.registerTool(
    'watson_health',
    {
      title: 'Health',
      description: 'Check the health and capabilities of the Watson engine. Returns protocol version, engine version, availability, and replay support.',
    },
    async () => {
      try {
        const health = await ctx.client.health();
        return {
          content: [{ type: 'text', text: formatHealth(health) }],
          structuredContent: health as unknown as Record<string, unknown>,
        };
      } catch (err) {
        return { content: [{ type: 'text', text: formatError(err) }], isError: true };
      }
    },
  );

  server.registerTool(
    'watson_advise',
    {
      title: 'Advise',
      description: 'Consult Watson for advisory analysis when the Governor cannot resolve an ambiguity deterministically. Watson advises; the Governor decides.',
      inputSchema: {
        contextId: z.string().describe('The context ID being advised on (e.g., investigation ID, task ID)'),
        ambiguity: z.string().describe('Description of the ambiguity the Governor cannot resolve deterministically'),
        context: z.string().optional().describe('Optional additional context for the advisory analysis'),
      },
    },
    async (args) => {
      try {
        const report = await ctx.client.advise({
          contextId: args.contextId,
          ambiguity: args.ambiguity,
          context: args.context,
        });
        return {
          content: [{ type: 'text', text: formatAdvisorReport(report) }],
          structuredContent: report as unknown as Record<string, unknown>,
        };
      } catch (err) {
        return { content: [{ type: 'text', text: formatError(err) }], isError: true };
      }
    },
  );

  return server;
}

async function main(): Promise<void> {
  const server = createServer();
  const transport = new StdioServerTransport();
  await server.connect(transport);
}

main().catch((err) => {
  console.error('Watson MCP server failed:', err);
  process.exit(1);
});
