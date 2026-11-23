/**
 * Watson Bridge — HTTP layer.
 *
 * Node built-in http only, no framework. Two routes:
 *   GET  /health  — liveness, no Watson involved.
 *   POST /report  — {question, answer?, citations[]} in, Watson conclusion out.
 */
import { createServer as createHttpServer } from 'node:http';
import type { IncomingMessage, Server, ServerResponse } from 'node:http';
import { runReport, ReportValidationError } from './report.js';
import type { ReportInput } from './report.js';

const MAX_BODY_BYTES = 1024 * 1024;

function sendJson(response: ServerResponse, status: number, body: unknown): void {
  const payload = JSON.stringify(body);
  response.writeHead(status, {
    'content-type': 'application/json',
    'content-length': Buffer.byteLength(payload),
  });
  response.end(payload);
}

async function readBody(request: IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  let total = 0;
  for await (const chunk of request) {
    const buffer = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
    total += buffer.length;
    if (total > MAX_BODY_BYTES) {
      throw new ReportValidationError('request body exceeds 1 MB');
    }
    chunks.push(buffer);
  }
  const text = Buffer.concat(chunks).toString('utf-8');
  if (!text.trim()) {
    throw new ReportValidationError('request body must not be empty');
  }
  try {
    return JSON.parse(text) as unknown;
  } catch {
    throw new ReportValidationError('request body must be valid JSON');
  }
}

export function createServer(): Server {
  return createHttpServer((request, response) => {
    void (async () => {
      try {
        const url = new URL(request.url ?? '/', 'http://localhost');
        if (request.method === 'GET' && url.pathname === '/health') {
          sendJson(response, 200, {
            ok: true,
            service: 'watson-bridge',
            protocolVersion: '1.1',
            mode: 'deterministic',
          });
          return;
        }

        if (request.method === 'POST' && url.pathname === '/report') {
          const body = await readBody(request);
          const result = await runReport(body as ReportInput);
          sendJson(response, 200, result);
          return;
        }

        sendJson(response, 404, { error: 'not found' });
      } catch (err) {
        if (err instanceof ReportValidationError) {
          sendJson(response, 400, { error: err.message });
          return;
        }
        sendJson(response, 500, {
          error: err instanceof Error ? err.message : 'investigation failed',
        });
      }
    })();
  });
}
