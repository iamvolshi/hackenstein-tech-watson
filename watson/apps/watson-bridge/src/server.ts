/**
 * Watson Bridge — HTTP layer.
 *
 * Node built-in http only, no framework. Two routes:
 *   GET  /health  — liveness, no Watson involved.
 *   POST /report  — {question, answer?, citations[]} in, Watson conclusion out.
 *
 * CORS: Hackenstein's page calls the bridge from the browser, from another
 * origin. Allowed origins come from WATSON_CORS_ORIGINS (comma-separated);
 * unset means any origin. Safe because the bridge holds no key and serves
 * no credentials: it answers the same deterministic report to anyone.
 */
import { createServer as createHttpServer } from 'node:http';
import type { IncomingMessage, Server, ServerResponse } from 'node:http';
import { runReport, ReportValidationError } from './report.js';
import type { ReportInput } from './report.js';

const MAX_BODY_BYTES = 1024 * 1024;

function allowedOrigin(origin: string | undefined): string | null {
  const list = (process.env['WATSON_CORS_ORIGINS'] ?? '').split(',').map((s) => s.trim()).filter(Boolean);
  if (list.length === 0) return '*';
  return origin !== undefined && list.includes(origin) ? origin : null;
}

function cors(request: IncomingMessage, response: ServerResponse): void {
  const allow = allowedOrigin(request.headers.origin);
  if (allow === null) return;
  response.setHeader('access-control-allow-origin', allow);
  if (allow !== '*') response.setHeader('vary', 'origin');
  response.setHeader('access-control-allow-methods', 'GET, POST, OPTIONS');
  response.setHeader('access-control-allow-headers', 'content-type');
  response.setHeader('access-control-max-age', '600');
}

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
        cors(request, response);
        if (request.method === 'OPTIONS') {
          response.writeHead(204);
          response.end();
          return;
        }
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
